/-!
# Frontier Autolab: the simulation's deterministic rules, proved

This file models, in exact integers, the deterministic rules of Frontier Autolab's business simulation
(`autolab/sim.py`) and the harness's spend gate (`Engine._spend_gate` and `Engine._ask` in `autolab/engine.py`), and
proves what they promise. Core Lean 4 only: no Mathlib, no `sorry`, no axioms beyond Lean's own.

The same file is the checker that `tests/test_formal.py` runs (`main`, at the end): the Python is compared with the
very functions proved here.

* Check the proofs: `lean formal/Autolab.lean`
* Run the checker: `lean --run formal/Autolab.lean < cases.txt`

Units:
* money: whole cents (`Int`), as `sim.cents` keeps cash;
* customers, prospects and decisions: thousandths of a customer (`Int`);
* rates and shares (win, churn, legacy churn, gross margin, the share of the pipeline that decides this month):
  per-mille, 0 to 1000, and a quantity times a rate is rounded down;
* months: `Nat`;
* a run's score: per-mille of the target, 0 to 1000, rounded down;
* the lab's spend (the gate): any one fixed unit; the checker uses cents.

Python keeps customers, rates and revenue as floats. The model keeps only what is exact; see `formal/README.md` for
what that leaves out.
-/

namespace Autolab

/-! ## Constants, named as in `sim.py` -/

/-- `sim.MONTHS`: a run lasts 24 months. -/
def MONTHS : Nat := 24

/-- `sim.RUNWAY_FLOOR`: three months of cash or less at the end counts as running out. -/
def RUNWAY_FLOOR : Int := 3

/-- `sim.PIVOT_BUILD`: after a pivot, the new idea's product takes three months to build. -/
def PIVOT_BUILD : Nat := 3

/-- `sim.ONBOARD`: a function hires at most two people a month. -/
def ONBOARD : Int := 2

/-- The `1` in `max(target_mrr, 1)` of `sim.score`: one dollar, 100 cents. -/
def TARGET_FLOOR : Int := 100

/-! ## The company -/

/-- What a pivot replaces (`sim.OFFER`, the parts the model uses). -/
structure Offer where
  /-- cents a month per customer -/
  price : Int
  /-- buyer accounts in the market, in thousandths of a customer -/
  accounts : Int
  /-- cents a month the whole market spends; 0 means no cap -/
  tam : Int
  /-- per-mille -/
  grossMargin : Int

/-- A company's state between months (`sim.new_company`). -/
structure Co where
  month : Nat
  /-- cents -/
  cash : Int
  alive : Bool
  idea : Nat
  offer : Offer
  eng : Int
  sales : Int
  /-- thousandths of a customer -/
  customers : Int
  /-- thousandths of a prospect still deciding -/
  pipeline : Int
  /-- cents a month from the current idea -/
  mrr : Int
  /-- cents a month still paid by customers of earlier ideas -/
  legacy : Int
  /-- per-mille a month -/
  legacyChurn : Int
  /-- months until the new idea's product exists -/
  building : Nat
  /-- cents -/
  raised : Int

/-- `sim.revenue`: the current idea's revenue plus what earlier ideas' customers still pay. -/
def revenue (s : Co) : Int := s.mrr + s.legacy

/-- `x` times a per-mille rate `p`, rounded down. -/
def pm (x p : Int) : Int := x * p / 1000

/-- A non-negative quantity times a rate between 0 and 1 stays between 0 and the quantity. -/
theorem pm_bounds (x p : Int) (hx : 0 ≤ x) (hp0 : 0 ≤ p) (hp1 : p ≤ 1000) : 0 ≤ pm x p ∧ pm x p ≤ x := by
  have h1 : x * p ≤ x * 1000 := Int.mul_le_mul_of_nonneg_left hp1 hx
  have h0 : 0 ≤ x * p := Int.mul_nonneg hx hp0
  unfold pm
  omega

/-! ## One month (`sim.step`) -/

/-- One month's judged rates and the quarter's plan, already bounded the way `sim.clamp_rate` and
`Engine._sim_plan` bound them. -/
structure MonthIn where
  /-- new prospects this month (lead and referral inflow after saturation), thousandths -/
  leads : Int
  /-- per-mille of the pipeline that decides this month: `min(1, 1 / max(1, sales_cycle))` -/
  cyclePm : Int
  /-- decisions the sellers can handle; `none` is self-serve, with no limit -/
  capacity : Option Int
  winPm : Int
  churnPm : Int
  expansionPm : Int
  engTarget : Int
  salesTarget : Int
  /-- the plan's price, cents -/
  price : Int
  /-- cents a month per person -/
  salary : Int
  marketing : Int
  product : Int

/-- The bounds `sim.step` relies on: no negative inflow, every share and rate between 0 and 1, capacity not
negative. -/
def MonthIn.WF (m : MonthIn) : Prop :=
  0 ≤ m.leads ∧ 0 ≤ m.cyclePm ∧ m.cyclePm ≤ 1000 ∧ (∀ c, m.capacity = some c → 0 ≤ c) ∧
  0 ≤ m.winPm ∧ m.winPm ≤ 1000 ∧ 0 ≤ m.churnPm ∧ m.churnPm ≤ 1000

/-- Hiring takes time: at most `ONBOARD` a month toward the target, layoffs at once. -/
def hire (now target : Int) : Int :=
  if now < max 0 target then min (max 0 target) (now + ONBOARD) else max 0 target

/-- A function never grows by more than `ONBOARD` people in a month, and its head count is never negative. -/
theorem hire_bounds (now target : Int) (h : 0 ≤ now) : 0 ≤ hire now target ∧ hire now target - now ≤ ONBOARD := by
  unfold hire ONBOARD
  split <;> omega

/-- The state after hiring and the plan's price, before the funnel runs (`s` in `sim.step`). -/
def staffed (s : Co) (m : MonthIn) : Co :=
  { s with eng := hire s.eng m.engTarget, sales := hire s.sales m.salesTarget,
           offer := { s.offer with price := max 0 m.price } }

/-- Prospects who decide this month; none while the product is being built. -/
def decidedOf (s : Co) (m : MonthIn) : Int :=
  if 0 < s.building then 0
  else
    match m.capacity with
    | none => pm (s.pipeline + m.leads) m.cyclePm
    | some c => min (pm (s.pipeline + m.leads) m.cyclePm) c

/-- Buyer accounts not yet customers. -/
def room (s : Co) : Int := max 0 (s.offer.accounts - s.customers)

/-- New customers: the deciding prospects who buy, never beyond the market. -/
def newOf (s : Co) (m : MonthIn) : Int := min (pm (decidedOf s m) m.winPm) (room s)

/-- Customers lost this month. -/
def churnedOf (s : Co) (m : MonthIn) : Int := pm s.customers m.churnPm

/-- Revenue lost with the churned customers. -/
def lostMrr (s : Co) (m : MonthIn) : Int :=
  if 0 < s.customers then s.mrr * churnedOf s m / s.customers else 0

/-- What the remaining customers pay after expansion, never below zero. -/
def keptMrr (s : Co) (m : MonthIn) : Int := max 0 (pm (s.mrr - lostMrr s m) (1000 + m.expansionPm))

/-- Kept revenue plus the new customers at the plan's price. -/
def grownMrr (s : Co) (m : MonthIn) : Int := keptMrr s m + newOf s m * s.offer.price / 1000

/-- The month's revenue from the current idea: growth stays within what the market spends, and what customers
already pay is never cut. -/
def mrrOf (s : Co) (m : MonthIn) : Int :=
  if 0 < s.offer.tam then min (grownMrr s m) (max s.offer.tam s.mrr) else grownMrr s m

/-- Earlier ideas' customers keep paying, fewer each month. -/
def legacyOf (s : Co) : Int := pm s.legacy (1000 - s.legacyChurn)

/-- The month's income: `cents(mrr + legacy)`. -/
def incomeOf (s : Co) (m : MonthIn) : Int := mrrOf s m + legacyOf s

/-- The month's costs: salaries, marketing, product, and the cost of serving the revenue. -/
def costsOf (s : Co) (m : MonthIn) : Int :=
  m.salary * (s.eng + s.sales) + m.marketing + m.product + pm (incomeOf s m) (1000 - s.offer.grossMargin)

/-- The month's flows (`flows` in `sim.step`). -/
structure Flows where
  leads : Int
  decided : Int
  new : Int
  churned : Int
  income : Int
  costs : Int

def flows (s : Co) (m : MonthIn) : Flows :=
  { leads := m.leads, decided := decidedOf (staffed s m) m, new := newOf (staffed s m) m,
    churned := churnedOf (staffed s m) m, income := incomeOf (staffed s m) m, costs := costsOf (staffed s m) m }

/-- The books: last month's cash plus income minus costs. The checker runs this function. -/
def book (cash income costs : Int) : Int := cash + income - costs

/-- Months of building left after one more month. The checker runs this function. -/
def countdown (b : Nat) : Nat := b - 1

/-- `sim.step`: one month. -/
def step (s : Co) (m : MonthIn) : Co :=
  { staffed s m with
    month := s.month + 1,
    cash := book s.cash (flows s m).income (flows s m).costs,
    alive := decide (0 ≤ book s.cash (flows s m).income (flows s m).costs),
    customers := s.customers + (flows s m).new - (flows s m).churned,
    pipeline := s.pipeline + (flows s m).leads - (flows s m).decided,
    mrr := mrrOf (staffed s m) m,
    legacy := legacyOf (staffed s m),
    building := countdown s.building }

/-! ## 1. The cash identity -/

/-- After a month, cash is last month's cash plus the month's income minus its costs. -/
theorem step_cash (s : Co) (m : MonthIn) :
    (step s m).cash = s.cash + (flows s m).income - (flows s m).costs := rfl

/-- The month's income is exactly the revenue the company ends the month with. -/
theorem step_income_is_revenue (s : Co) (m : MonthIn) : (flows s m).income = revenue (step s m) := rfl

theorem step_month (s : Co) (m : MonthIn) : (step s m).month = s.month + 1 := rfl
theorem step_building (s : Co) (m : MonthIn) : (step s m).building = s.building - 1 := rfl
theorem step_customers (s : Co) (m : MonthIn) :
    (step s m).customers = s.customers + (flows s m).new - (flows s m).churned := rfl
theorem step_pipeline (s : Co) (m : MonthIn) :
    (step s m).pipeline = s.pipeline + (flows s m).leads - (flows s m).decided := rfl
theorem step_accounts (s : Co) (m : MonthIn) : (step s m).offer.accounts = s.offer.accounts := rfl

/-- Months run one after another, with no stopping. -/
def steps : Co → List MonthIn → Co
  | s, [] => s
  | s, m :: ms => steps (step s m) ms

/-- Each month's (income, costs), in order. -/
def stepsLedger : Co → List MonthIn → List (Int × Int)
  | _, [] => []
  | s, m :: ms => ((flows s m).income, (flows s m).costs) :: stepsLedger (step s m) ms

def sumIn : List (Int × Int) → Int
  | [] => 0
  | p :: l => p.1 + sumIn l

def sumOut : List (Int × Int) → Int
  | [] => 0
  | p :: l => p.2 + sumOut l

theorem sumIn_append (a b : List (Int × Int)) : sumIn (a ++ b) = sumIn a + sumIn b := by
  induction a with
  | nil => simp [sumIn]
  | cons p l ih => simp only [List.cons_append, sumIn, ih]; omega

theorem sumOut_append (a b : List (Int × Int)) : sumOut (a ++ b) = sumOut a + sumOut b := by
  induction a with
  | nil => simp [sumOut]
  | cons p l ih => simp only [List.cons_append, sumOut, ih]; omega

/-- Over any number of months, final cash is the starting cash plus all income minus all costs. -/
theorem steps_cash : ∀ (s : Co) (ms : List MonthIn),
    (steps s ms).cash = s.cash + sumIn (stepsLedger s ms) - sumOut (stepsLedger s ms)
  | s, [] => by simp [steps, stepsLedger, sumIn, sumOut]
  | s, m :: ms => by
    have ih := steps_cash (step s m) ms
    simp only [steps, stepsLedger, sumIn, sumOut]
    rw [ih, step_cash]
    omega

/-! ## 3. Pivot (`sim.pivot`) -/

/-- `sim.clamp_rate` for a churn rate, in per-mille: anything outside 0..1000 is clamped. -/
def clampPm (x : Int) : Int := min 1000 (max 0 x)

/-- `sim.pivot`: the team moves to a new idea with its people, cash and month; what its customers pay carries on as
legacy revenue; the new idea starts with no customers, no prospects and no revenue, and its product takes
`PIVOT_BUILD` months. -/
def pivot (s : Co) (o : Offer) (idea : Nat) (churnPm : Int) : Co :=
  { s with idea := idea, offer := o, legacy := revenue s, legacyChurn := clampPm churnPm,
           customers := 0, pipeline := 0, mrr := 0, building := PIVOT_BUILD }

/-- A pivot keeps cash, month, staff, life and money raised. -/
theorem pivot_keeps (s : Co) (o : Offer) (i : Nat) (c : Int) :
    (pivot s o i c).cash = s.cash ∧ (pivot s o i c).month = s.month ∧ (pivot s o i c).eng = s.eng ∧
    (pivot s o i c).sales = s.sales ∧ (pivot s o i c).alive = s.alive ∧ (pivot s o i c).raised = s.raised :=
  ⟨rfl, rfl, rfl, rfl, rfl, rfl⟩

/-- After a pivot, legacy revenue is all the revenue before it. -/
theorem pivot_legacy (s : Co) (o : Offer) (i : Nat) (c : Int) : (pivot s o i c).legacy = s.mrr + s.legacy := rfl

/-- After a pivot: no customers, no prospects, no current revenue, and the product takes `PIVOT_BUILD` months. -/
theorem pivot_fresh (s : Co) (o : Offer) (i : Nat) (c : Int) :
    (pivot s o i c).customers = 0 ∧ (pivot s o i c).pipeline = 0 ∧ (pivot s o i c).mrr = 0 ∧
    (pivot s o i c).building = PIVOT_BUILD :=
  ⟨rfl, rfl, rfl, rfl⟩

/-- A pivot neither adds nor loses revenue on the day it happens. -/
theorem pivot_revenue (s : Co) (o : Offer) (i : Nat) (c : Int) : revenue (pivot s o i c) = revenue s := by
  show 0 + (s.mrr + s.legacy) = s.mrr + s.legacy
  omega

/-- The legacy churn a pivot sets is a rate between 0 and 1, whatever was passed in. -/
theorem pivot_legacy_churn (s : Co) (o : Offer) (i : Nat) (c : Int) :
    0 ≤ (pivot s o i c).legacyChurn ∧ (pivot s o i c).legacyChurn ≤ 1000 := by
  show 0 ≤ min 1000 (max 0 c) ∧ min 1000 (max 0 c) ≤ 1000
  omega

/-! ## 4. The pivot's build months -/

/-- While the product is being built, nobody decides and nobody buys. -/
theorem building_no_sales (s : Co) (m : MonthIn) (h : 0 < s.building) :
    (flows s m).decided = 0 ∧ (flows s m).new = 0 := by
  have hd : decidedOf (staffed s m) m = 0 := by
    unfold decidedOf
    exact ite_eq_left (show 0 < (staffed s m).building from h)
  refine ⟨hd, ?_⟩
  show newOf (staffed s m) m = 0
  unfold newOf
  rw [hd]
  unfold pm room
  omega

/-- Each month takes one month off the build, and the count stops at zero. -/
theorem steps_building : ∀ (s : Co) (ms : List MonthIn), (steps s ms).building = s.building - ms.length
  | s, [] => by simp [steps]
  | s, m :: ms => by
    simp only [steps, List.length_cons]
    rw [steps_building (step s m) ms, step_building]
    omega

/-- In each of the first `PIVOT_BUILD` months after a pivot, nobody decides and nobody buys. -/
theorem pivot_quiet (s : Co) (o : Offer) (i : Nat) (c : Int) (ms : List MonthIn) (m : MonthIn)
    (h : ms.length < PIVOT_BUILD) :
    (flows (steps (pivot s o i c) ms) m).decided = 0 ∧ (flows (steps (pivot s o i c) ms) m).new = 0 := by
  apply building_no_sales
  rw [steps_building]
  show 0 < PIVOT_BUILD - ms.length
  unfold PIVOT_BUILD at *
  omega

/-- After `PIVOT_BUILD` months, the new product is built. -/
theorem pivot_built (s : Co) (o : Offer) (i : Nat) (c : Int) (ms : List MonthIn) (h : PIVOT_BUILD ≤ ms.length) :
    (steps (pivot s o i c) ms).building = 0 := by
  rw [steps_building]
  show PIVOT_BUILD - ms.length = 0
  omega

/-! ## 6. Customer flow -/

/-- Customers are never negative nor more than the market's buyer accounts, and the pipeline is never negative. -/
def CustInv (s : Co) : Prop := 0 ≤ s.customers ∧ s.customers ≤ s.offer.accounts ∧ 0 ≤ s.pipeline

theorem decided_bounds (s : Co) (m : MonthIn) (hp : 0 ≤ s.pipeline) (hm : m.WF) :
    0 ≤ decidedOf s m ∧ decidedOf s m ≤ s.pipeline + m.leads := by
  unfold MonthIn.WF at hm
  obtain ⟨hl, hc0, hc1, hcap, -⟩ := hm
  have hb := pm_bounds (s.pipeline + m.leads) m.cyclePm (by omega) hc0 hc1
  unfold decidedOf
  split
  · omega
  · split
    · omega
    · next c hc =>
      have := hcap c hc
      omega

theorem newOf_bounds (s : Co) (m : MonthIn) (hc1 : s.customers ≤ s.offer.accounts) (hp : 0 ≤ s.pipeline)
    (hm : m.WF) :
    0 ≤ newOf s m ∧ newOf s m ≤ decidedOf s m ∧ newOf s m ≤ s.offer.accounts - s.customers := by
  obtain ⟨hd0, -⟩ := decided_bounds s m hp hm
  unfold MonthIn.WF at hm
  obtain ⟨-, -, -, -, hw0, hw1, -⟩ := hm
  have hpw := pm_bounds (decidedOf s m) m.winPm hd0 hw0 hw1
  unfold newOf room
  omega

theorem churned_bounds (s : Co) (m : MonthIn) (hc0 : 0 ≤ s.customers) (hm : m.WF) :
    0 ≤ churnedOf s m ∧ churnedOf s m ≤ s.customers := by
  unfold MonthIn.WF at hm
  obtain ⟨-, -, -, -, -, -, h0, h1⟩ := hm
  exact pm_bounds s.customers m.churnPm hc0 h0 h1

/-- In a month: decisions are between 0 and the prospects there were; new customers are between 0 and the decisions
and fit in the market; churned customers are between 0 and the customers there were. -/
theorem flows_bounds (s : Co) (m : MonthIn) (hs : CustInv s) (hm : m.WF) :
    0 ≤ (flows s m).decided ∧ (flows s m).decided ≤ s.pipeline + (flows s m).leads ∧
    0 ≤ (flows s m).new ∧ (flows s m).new ≤ (flows s m).decided ∧
    (flows s m).new ≤ s.offer.accounts - s.customers ∧
    0 ≤ (flows s m).churned ∧ (flows s m).churned ≤ s.customers := by
  obtain ⟨hc0, hc1, hp⟩ := hs
  have hd := decided_bounds (staffed s m) m hp hm
  have hn := newOf_bounds (staffed s m) m hc1 hp hm
  have hch := churned_bounds (staffed s m) m hc0 hm
  exact ⟨hd.1, hd.2, hn.1, hn.2.1, hn.2.2, hch.1, hch.2⟩

/-- customers' = customers + new - churned keeps customers between 0 and the buyer accounts, and the pipeline
non-negative. -/
theorem step_custInv (s : Co) (m : MonthIn) (hs : CustInv s) (hm : m.WF) : CustInv (step s m) := by
  have hf := flows_bounds s m hs hm
  unfold CustInv at *
  obtain ⟨hc0, hc1, hp⟩ := hs
  refine ⟨?_, ?_, ?_⟩
  · rw [step_customers]; omega
  · rw [step_customers, step_accounts]; omega
  · rw [step_pipeline]; omega

/-- Revenue and legacy revenue are never negative, and the legacy churn is a rate between 0 and 1. -/
def RevInv (s : Co) : Prop := 0 ≤ s.mrr ∧ 0 ≤ s.legacy ∧ 0 ≤ s.legacyChurn ∧ s.legacyChurn ≤ 1000

theorem revenue_nonneg (s : Co) (h : RevInv s) : 0 ≤ revenue s := by
  unfold RevInv at h
  unfold revenue
  omega

theorem mrr_nonneg (s : Co) (m : MonthIn) (hs : CustInv s) (hm : m.WF) : 0 ≤ mrrOf (staffed s m) m := by
  have hn : 0 ≤ newOf (staffed s m) m := (flows_bounds s m hs hm).2.2.1
  have hp : 0 ≤ (staffed s m).offer.price := by
    show 0 ≤ max 0 m.price
    omega
  have hnp := Int.mul_nonneg hn hp
  have hk : 0 ≤ keptMrr (staffed s m) m := by
    unfold keptMrr
    omega
  have hg : 0 ≤ grownMrr (staffed s m) m := by
    unfold grownMrr
    omega
  unfold mrrOf
  split <;> omega

theorem step_revInv (s : Co) (m : MonthIn) (hs : CustInv s) (hr : RevInv s) (hm : m.WF) : RevInv (step s m) := by
  unfold RevInv at *
  obtain ⟨-, hl, hc0, hc1⟩ := hr
  have hleg := pm_bounds s.legacy (1000 - s.legacyChurn) hl (by omega) (by omega)
  exact ⟨mrr_nonneg s m hs hm, hleg.1, hc0, hc1⟩

/-! ## 5. Funding (`sim.fund`) -/

/-- `sim.fund`: a round adds its amount when the company is alive, before the horizon `H`, and the amount is positive;
otherwise nothing changes. -/
def fund (H : Nat) (s : Co) : Option Int → Co
  | none => s
  | some a =>
    if s.alive = true ∧ s.month < H ∧ 0 < a then { s with cash := s.cash + a, raised := s.raised + a } else s

/-- A round that may close adds exactly its amount to cash and to money raised. -/
theorem fund_adds (H : Nat) (s : Co) (a : Int) (h : s.alive = true ∧ s.month < H ∧ 0 < a) :
    fund H s (some a) = { s with cash := s.cash + a, raised := s.raised + a } := by
  simp only [fund, ite_eq_left h]

/-- A round for a dead company, at or after the horizon, or of no positive amount changes nothing. -/
theorem fund_refused (H : Nat) (s : Co) (a : Int) (h : ¬ (s.alive = true ∧ s.month < H ∧ 0 < a)) :
    fund H s (some a) = s := by
  simp only [fund, ite_eq_right h]

/-- No round, no change. -/
theorem fund_none (H : Nat) (s : Co) : fund H s none = s := rfl

/-- Funding never lowers cash. -/
theorem fund_never_lowers (H : Nat) (s : Co) (o : Option Int) : s.cash ≤ (fund H s o).cash := by
  cases o with
  | none => exact Int.le_refl _
  | some a =>
    by_cases h : s.alive = true ∧ s.month < H ∧ 0 < a
    · rw [fund_adds H s a h]
      obtain ⟨-, -, ha⟩ := h
      show s.cash ≤ s.cash + a
      omega
    · rw [fund_refused H s a h]
      exact Int.le_refl _

/-- Funding either changes nothing, or (for a live company) adds a positive amount to cash and money raised and
nothing else. -/
theorem fund_shape (H : Nat) (s : Co) (o : Option Int) :
    fund H s o = s ∨
    (s.alive = true ∧ ∃ a, 0 < a ∧ fund H s o = { s with cash := s.cash + a, raised := s.raised + a }) := by
  cases o with
  | none => exact Or.inl rfl
  | some a =>
    by_cases h : s.alive = true ∧ s.month < H ∧ 0 < a
    · exact Or.inr ⟨h.1, a, h.2.2, fund_adds H s a h⟩
    · exact Or.inl (fund_refused H s a h)

/-! ## 2. A whole run, and death is final (`sim.path`) -/

/-- What can happen to a company in a run: a month, a pivot at a quarter's start, a round at a quarter's end. -/
inductive Ev where
  | month (m : MonthIn)
  | pivot (o : Offer) (idea : Nat) (churnPm : Int)
  | fund (amount : Option Int)

/-- An event is well formed when its month has bounded rates and its new idea a non-negative market. -/
def Ev.WF : Ev → Prop
  | .month m => m.WF
  | .pivot o _ _ => 0 ≤ o.accounts
  | .fund _ => True

/-- One event of `sim.path` with horizon `H`: a month runs only while alive and before the horizon, a pivot only while
alive, a round as `sim.fund`. Returns the new state and the money that moved (in, out), if any. -/
def apply (H : Nat) (s : Co) : Ev → Co × Option (Int × Int)
  | .month m =>
    if s.alive = true ∧ s.month < H then (step s m, some ((flows s m).income, (flows s m).costs)) else (s, none)
  | .pivot o i c => if s.alive = true then (pivot s o i c, none) else (s, none)
  | .fund none => (s, none)
  | .fund (some a) => if s.alive = true ∧ s.month < H ∧ 0 < a then (fund H s (some a), some (a, 0)) else (s, none)

/-- A round in a run is exactly `fund`. -/
theorem apply_fund (H : Nat) (s : Co) (o : Option Int) : (apply H s (.fund o)).1 = fund H s o := by
  cases o with
  | none => rfl
  | some a =>
    by_cases h : s.alive = true ∧ s.month < H ∧ 0 < a
    · simp only [apply, ite_eq_left h]
    · simp only [apply, ite_eq_right h, fund_refused H s a h]

/-- A run: the final state and every movement of money, in order. -/
def run (H : Nat) : Co → List Ev → Co × List (Int × Int)
  | s, [] => (s, [])
  | s, e :: es => ((run H (apply H s e).1 es).1, (apply H s e).2.toList ++ (run H (apply H s e).1 es).2)

theorem apply_cash (H : Nat) (s : Co) (e : Ev) :
    (apply H s e).1.cash = s.cash + sumIn (apply H s e).2.toList - sumOut (apply H s e).2.toList := by
  cases e with
  | month m =>
    by_cases h : s.alive = true ∧ s.month < H
    · simp only [apply, ite_eq_left h, Option.toList_some, sumIn, sumOut]
      rw [step_cash]
      omega
    · simp only [apply, ite_eq_right h, Option.toList_none, sumIn, sumOut]
      omega
  | pivot o i c =>
    by_cases h : s.alive = true
    · simp only [apply, ite_eq_left h, Option.toList_none, sumIn, sumOut]
      show s.cash = s.cash + 0 - 0
      omega
    · simp only [apply, ite_eq_right h, Option.toList_none, sumIn, sumOut]
      omega
  | fund o =>
    cases o with
    | none =>
      simp only [apply, Option.toList_none, sumIn, sumOut]
      omega
    | some a =>
      by_cases h : s.alive = true ∧ s.month < H ∧ 0 < a
      · simp only [apply, ite_eq_left h, Option.toList_some, sumIn, sumOut]
        rw [fund_adds H s a h]
        show s.cash + a = s.cash + (a + 0) - (0 + 0)
        omega
      · simp only [apply, ite_eq_right h, Option.toList_none, sumIn, sumOut]
        omega

/-- Over a whole run (months, pivots and rounds), final cash is the starting cash plus everything that came in minus
everything that went out. -/
theorem run_cash (H : Nat) : ∀ (s : Co) (es : List Ev),
    (run H s es).1.cash = s.cash + sumIn (run H s es).2 - sumOut (run H s es).2
  | s, [] => by simp [run, sumIn, sumOut]
  | s, e :: es => by
    have h1 := apply_cash H s e
    have h2 := run_cash H (apply H s e).1 es
    simp only [run, sumIn_append, sumOut_append]
    omega

/-- A month that ends with cash below zero ends the company. -/
theorem step_dies (s : Co) (m : MonthIn) (h : (step s m).cash < 0) : (step s m).alive = false := by
  show decide (0 ≤ (step s m).cash) = false
  exact decide_eq_false (by omega)

theorem apply_dead (H : Nat) (s : Co) (e : Ev) (h : s.alive = false) : apply H s e = (s, none) := by
  cases e with
  | month m => simp [apply, h]
  | pivot o i c => simp [apply, h]
  | fund o =>
    cases o with
    | none => rfl
    | some a => simp [apply, h]

/-- Death is final: a dead company never changes again, never earns and never spends. -/
theorem run_dead (H : Nat) : ∀ (s : Co) (es : List Ev), s.alive = false → run H s es = (s, [])
  | s, [], _ => rfl
  | s, e :: es, h => by simp [run, apply_dead H s e h, run_dead H s es h]

/-- Alive means cash is not negative. -/
def Inv (s : Co) : Prop := (s.alive = true ↔ 0 ≤ s.cash)

theorem step_inv (s : Co) (m : MonthIn) : Inv (step s m) := by
  show decide (0 ≤ book s.cash (flows s m).income (flows s m).costs) = true ↔
    0 ≤ book s.cash (flows s m).income (flows s m).costs
  exact decide_eq_true_iff

theorem apply_inv (H : Nat) (s : Co) (e : Ev) (h : Inv s) : Inv (apply H s e).1 := by
  cases e with
  | month m =>
    by_cases hc : s.alive = true ∧ s.month < H
    · simp only [apply, ite_eq_left hc]
      exact step_inv s m
    · simp only [apply, ite_eq_right hc]
      exact h
  | pivot o i c =>
    by_cases hc : s.alive = true
    · simp only [apply, ite_eq_left hc]
      exact h
    · simp only [apply, ite_eq_right hc]
      exact h
  | fund o =>
    cases o with
    | none => exact h
    | some a =>
      by_cases hc : s.alive = true ∧ s.month < H ∧ 0 < a
      · simp only [apply, ite_eq_left hc, fund_adds H s a hc]
        have h0 := h.mp hc.1
        have ha := hc.2.2
        show s.alive = true ↔ 0 ≤ s.cash + a
        exact ⟨fun _ => by omega, fun _ => hc.1⟩
      · simp only [apply, ite_eq_right hc]
        exact h

/-- Throughout a run, a company is alive exactly when its cash is not negative. -/
theorem run_inv (H : Nat) : ∀ (s : Co) (es : List Ev), Inv s → Inv (run H s es).1
  | _, [], h => h
  | s, e :: es, h => run_inv H (apply H s e).1 es (apply_inv H s e h)

theorem apply_horizon (H : Nat) (s : Co) (e : Ev) (h : s.month ≤ H) : (apply H s e).1.month ≤ H := by
  cases e with
  | month m =>
    by_cases hc : s.alive = true ∧ s.month < H
    · simp only [apply, ite_eq_left hc, step_month]
      omega
    · simp only [apply, ite_eq_right hc]
      exact h
  | pivot o i c =>
    by_cases hc : s.alive = true
    · simp only [apply, ite_eq_left hc]
      exact h
    · simp only [apply, ite_eq_right hc]
      exact h
  | fund o =>
    rcases fund_shape H s o with hf | ⟨-, a, -, hf⟩
    · rw [apply_fund, hf]
      exact h
    · rw [apply_fund, hf]
      exact h

/-- A run never steps past its horizon. -/
theorem run_horizon (H : Nat) : ∀ (s : Co) (es : List Ev), s.month ≤ H → (run H s es).1.month ≤ H
  | _, [], h => h
  | s, e :: es, h => run_horizon H (apply H s e).1 es (apply_horizon H s e h)

/-- The bookkeeping invariants: customers within the market and revenue not negative. -/
def Good (s : Co) : Prop := CustInv s ∧ RevInv s

theorem pivot_good (s : Co) (o : Offer) (i : Nat) (c : Int) (hr : RevInv s) (ho : 0 ≤ o.accounts) :
    Good (pivot s o i c) := by
  unfold RevInv at hr
  obtain ⟨hm, hl, -, -⟩ := hr
  have hc := pivot_legacy_churn s o i c
  refine ⟨⟨Int.le_refl 0, ho, Int.le_refl 0⟩, Int.le_refl 0, ?_, hc.1, hc.2⟩
  show 0 ≤ s.mrr + s.legacy
  omega

theorem apply_good (H : Nat) (s : Co) (e : Ev) (hs : Good s) (he : e.WF) : Good (apply H s e).1 := by
  obtain ⟨hc, hr⟩ := hs
  cases e with
  | month m =>
    by_cases h : s.alive = true ∧ s.month < H
    · simp only [apply, ite_eq_left h]
      exact ⟨step_custInv s m hc he, step_revInv s m hc hr he⟩
    · simp only [apply, ite_eq_right h]
      exact ⟨hc, hr⟩
  | pivot o i c =>
    by_cases h : s.alive = true
    · simp only [apply, ite_eq_left h]
      exact pivot_good s o i c hr he
    · simp only [apply, ite_eq_right h]
      exact ⟨hc, hr⟩
  | fund o =>
    rw [apply_fund]
    rcases fund_shape H s o with hf | ⟨-, a, -, hf⟩
    · rw [hf]
      exact ⟨hc, hr⟩
    · rw [hf]
      exact ⟨hc, hr⟩

/-- Throughout a run of well-formed events, customers stay within the market and revenue is never negative. -/
theorem run_good (H : Nat) : ∀ (s : Co) (es : List Ev), Good s → (∀ e ∈ es, e.WF) → Good (run H s es).1
  | _, [], h, _ => h
  | s, e :: es, h, he =>
    run_good H (apply H s e).1 es (apply_good H s e h (he e (by simp))) (fun x hx => he x (by simp [hx]))

/-! ## 7. The score (`sim.runway`, `sim.keeps_going`, `sim.score`) -/

/-- Cash at the end of the trace. -/
def lastCash (start : Int) (trace : List Int) : Int := trace.getLastD start

/-- Months the runway's burn is averaged over: the last three, or fewer in a shorter trace. -/
def spanOf (trace : List Int) : Int := min 3 (trace.length : Int)

/-- Cash `spanOf` months before the end (the starting cash when the trace is that short). -/
def beforeCash (start : Int) (trace : List Int) : Int :=
  if 3 < trace.length then trace.getD (trace.length - 4) 0 else start

/-- Cash burned over the last `spanOf` months. -/
def burnOf (start : Int) (trace : List Int) : Int := beforeCash start trace - lastCash start trace

/-- `runway is None or runway > RUNWAY_FLOOR`, without division: either the company is not burning cash, or its cash
covers more than `RUNWAY_FLOOR` months of its mean burn. -/
def runwayOk (start : Int) (trace : List Int) : Bool :=
  trace.isEmpty || decide (burnOf start trace ≤ 0) ||
    decide (RUNWAY_FLOOR * burnOf start trace < max 0 (lastCash start trace) * spanOf trace)

/-- `sim.keeps_going`: alive at the horizon with more than `RUNWAY_FLOOR` months of cash. -/
def keeps (H : Nat) (alive : Bool) (months : Nat) (ok : Bool) : Bool := alive && decide (H ≤ months) && ok

/-- `sim.score` in per-mille: 0 unless the run keeps going, else revenue over the target, capped at 1000. Revenue
and target in cents; `max(target, 1)` dollars is `max target 100` cents. -/
def scorePm (k : Bool) (rev tgt : Int) : Int := if k then min 1000 (rev * 1000 / max tgt TARGET_FLOOR) else 0

/-- The exact score as a fraction (numerator, denominator). The checker prints it. -/
def scoreQ (k : Bool) (rev tgt : Int) : Int × Int :=
  if k then (if max tgt TARGET_FLOOR ≤ rev then (1, 1) else (rev, max tgt TARGET_FLOOR)) else (0, 1)

theorem target_pos (tgt : Int) : 0 < max tgt TARGET_FLOOR := by
  unfold TARGET_FLOOR
  omega

/-- A run that does not keep going scores 0. -/
theorem score_zero (rev tgt : Int) : scorePm false rev tgt = 0 := rfl

/-- A dead company scores 0. -/
theorem score_dead (H months : Nat) (ok : Bool) (rev tgt : Int) : scorePm (keeps H false months ok) rev tgt = 0 :=
  rfl

/-- A company whose last cash covers `RUNWAY_FLOOR` months of its burn or less scores 0. -/
theorem score_short_runway (H : Nat) (alive : Bool) (months : Nat) (start : Int) (trace : List Int) (rev tgt : Int)
    (hne : trace ≠ []) (hb : 0 < burnOf start trace)
    (hs : max 0 (lastCash start trace) * spanOf trace ≤ RUNWAY_FLOOR * burnOf start trace) :
    scorePm (keeps H alive months (runwayOk start trace)) rev tgt = 0 := by
  have hok : runwayOk start trace = false := by
    have he : trace.isEmpty = false := by
      cases trace with
      | nil => exact absurd rfl hne
      | cons _ _ => rfl
    unfold runwayOk
    rw [he, Bool.false_or, Bool.or_eq_false_iff, decide_eq_false_iff_not, decide_eq_false_iff_not]
    omega
  rw [hok]
  simp [keeps, scorePm]

/-- With revenue not negative, the score is between 0 and 1000 per-mille. -/
theorem score_bounds (k : Bool) (rev tgt : Int) (hr : 0 ≤ rev) : 0 ≤ scorePm k rev tgt ∧ scorePm k rev tgt ≤ 1000 := by
  unfold scorePm
  split
  · have := Int.ediv_nonneg (show 0 ≤ rev * 1000 by omega) (Int.le_of_lt (target_pos tgt))
    omega
  · omega

/-- When the run keeps going, more revenue never scores less. -/
theorem score_mono (rev rev' tgt : Int) (h : rev ≤ rev') : scorePm true rev tgt ≤ scorePm true rev' tgt := by
  show min 1000 (rev * 1000 / max tgt TARGET_FLOOR) ≤ min 1000 (rev' * 1000 / max tgt TARGET_FLOOR)
  have := Int.ediv_le_ediv (target_pos tgt) (show rev * 1000 ≤ rev' * 1000 by omega)
  omega

/-- When the run keeps going, the score is full (1000) exactly when revenue reaches the target. -/
theorem score_full (rev tgt : Int) : scorePm true rev tgt = 1000 ↔ max tgt TARGET_FLOOR ≤ rev := by
  show min 1000 (rev * 1000 / max tgt TARGET_FLOOR) = 1000 ↔ max tgt TARGET_FLOOR ≤ rev
  have hT := target_pos tgt
  constructor
  · intro h
    by_cases hr : max tgt TARGET_FLOOR ≤ rev
    · exact hr
    · have := (Int.ediv_lt_iff_lt_mul hT).mpr (show rev * 1000 < 1000 * max tgt TARGET_FLOOR by omega)
      omega
  · intro h
    have := Int.le_ediv_of_mul_le hT (show 1000 * max tgt TARGET_FLOOR ≤ rev * 1000 by omega)
    omega

/-- The per-mille score is the exact score (`scoreQ`) times 1000, rounded down. -/
theorem score_is_exact_floor (k : Bool) (rev tgt : Int) :
    scorePm k rev tgt = (scoreQ k rev tgt).1 * 1000 / (scoreQ k rev tgt).2 := by
  cases k with
  | false => rfl
  | true =>
    by_cases h : max tgt TARGET_FLOOR ≤ rev
    · rw [(score_full rev tgt).mpr h]
      simp [scoreQ, h]
    · have hT := target_pos tgt
      have hlt := (Int.ediv_lt_iff_lt_mul hT).mpr (show rev * 1000 < 1000 * max tgt TARGET_FLOOR by omega)
      have hq : scoreQ true rev tgt = (rev, max tgt TARGET_FLOOR) := by simp [scoreQ, h]
      rw [hq]
      show min 1000 (rev * 1000 / max tgt TARGET_FLOOR) = rev * 1000 / max tgt TARGET_FLOOR
      omega

/-- On every run of well-formed events from a good start, the final score is between 0 and 1000 per-mille. -/
theorem run_score_bounds (H : Nat) (s : Co) (es : List Ev) (hs : Good s) (he : ∀ e ∈ es, e.WF) (k : Bool)
    (tgt : Int) :
    0 ≤ scorePm k (revenue (run H s es).1) tgt ∧ scorePm k (revenue (run H s es).1) tgt ≤ 1000 :=
  score_bounds k _ tgt (revenue_nonneg _ (run_good H s es hs he).2)

/-! ## 8. The grade (`Engine._operate`) -/

/-- The grade is given only when the search found a best team that beat the scripted plan. -/
def gradeDefined (hasBest : Bool) (ub up : Int) : Bool := hasBest && decide (ub < up)

/-- `(ua - ub) / (up - ub)` in per-mille, rounded down; scores in units of 1/10000 (`round(score, 4)`). -/
def gradePm (ua ub up : Int) : Int := (ua - ub) * 1000 / (up - ub)

/-- The exact grade as a fraction: it equals 1 when the CEO's team matches the best team, 0 when it matches the
scripted plan, and grows with the CEO's team's score (cross-multiplied, no division). -/
theorem grade_exact (ua ua' ub up : Int) (h : ub < up) :
    (ua = up → (ua - ub) = (up - ub)) ∧ (ua = ub → ua - ub = 0) ∧
    (ua ≤ ua' → (ua - ub) * (up - ub) ≤ (ua' - ub) * (up - ub)) := by
  refine ⟨fun e => by omega, fun e => by omega, fun e => ?_⟩
  exact Int.mul_le_mul_of_nonneg_right (by omega) (by omega)

/-- Matching the best team grades 1000 per-mille. -/
theorem grade_at_best (ub up : Int) (h : ub < up) : gradePm up ub up = 1000 := by
  unfold gradePm
  exact Int.mul_ediv_cancel_left 1000 (by omega)

/-- Matching the scripted plan grades 0. -/
theorem grade_at_scripted (ub up : Int) : gradePm ub ub up = 0 := by
  unfold gradePm
  simp

/-- A better score for the CEO's team never grades lower. -/
theorem grade_mono (ua ua' ub up : Int) (h : ub < up) (hu : ua ≤ ua') : gradePm ua ub up ≤ gradePm ua' ub up :=
  Int.ediv_le_ediv (by omega) (by omega)

/-- The per-mille grade without division: `grade * (up - ub) <= (ua - ub) * 1000 < (grade + 1) * (up - ub)`. -/
theorem grade_floor (ua ub up : Int) (h : ub < up) :
    gradePm ua ub up * (up - ub) ≤ (ua - ub) * 1000 ∧ (ua - ub) * 1000 < (gradePm ua ub up + 1) * (up - ub) :=
  ⟨Int.ediv_mul_le _ (by omega), Int.lt_ediv_add_one_mul_self _ (by omega)⟩

/-! ## 9. The spend gate (`Engine._spend_gate`, `Engine._ask`) -/

/-- The person's answer when the gate asks: raise the cap, or stop the lab. -/
inductive Answer where
  | raise
  | stop

/-- The lab's spend: what it has spent, its cap, whether it was stopped, and how many raises were approved. -/
structure Gate where
  spent : Int
  cap : Int
  stopped : Bool
  raises : Nat

/-- One model call: what the provider charges for a given budget, and the person's answer if the gate asks. -/
structure Call where
  charge : Int → Int
  answer : Answer

/-- A provider that keeps to its budget: never charges below zero or above the budget it was given. -/
def Honest (c : Call) : Prop := ∀ b, 0 ≤ b → 0 ≤ c.charge b ∧ c.charge b ≤ b

/-- The gate asks once no more than the reserve `R` is left: `not (spent < spend_cap - CALL_RESERVE)`. -/
def gateAsks (R : Int) (g : Gate) : Bool := !decide (g.spent < g.cap - R)

/-- `_spend_gate`: pass; or ask, then raise the cap by `inc` or stop. -/
def gate (R inc : Int) (g : Gate) (a : Answer) : Gate :=
  if gateAsks R g then
    match a with
    | .raise => { g with cap := g.cap + inc, raises := g.raises + 1 }
    | .stop => { g with stopped := true }
  else g

/-- The budget a call holds (`Engine._hold` with no other call in flight): what is left under the cap, at most `M`
(`CALL_HOLD`, 200 cents). -/
def budget (M : Int) (g : Gate) : Int := min (g.cap - g.spent) M

/-- One call as the gate is meant to run it: a stopped lab calls nothing; otherwise the gate, then one provider call
with the budget computed after the gate. -/
def call (R inc M : Int) (g : Gate) (c : Call) : Gate :=
  if g.stopped then g
  else if (gate R inc g c.answer).stopped then gate R inc g c.answer
  else
    { gate R inc g c.answer with
      spent := (gate R inc g c.answer).spent + c.charge (budget M (gate R inc g c.answer)) }

def calls (R inc M : Int) : Gate → List Call → Gate
  | g, [] => g
  | g, c :: cs => calls R inc M (call R inc M g c) cs

theorem gate_spent (R inc : Int) (g : Gate) (a : Answer) : (gate R inc g a).spent = g.spent := by
  unfold gate
  split
  · cases a <;> rfl
  · rfl

theorem gate_raises (R inc : Int) (g : Gate) (a : Answer) :
    ((gate R inc g a).raises = g.raises ∧ (gate R inc g a).cap = g.cap) ∨
    ((gate R inc g a).raises = g.raises + 1 ∧ (gate R inc g a).cap = g.cap + inc) := by
  unfold gate
  split
  · cases a with
    | raise => exact Or.inr ⟨rfl, rfl⟩
    | stop => exact Or.inl ⟨rfl, rfl⟩
  · exact Or.inl ⟨rfl, rfl⟩

/-- After the gate lets a call through, more than the reserve is left (when the reserve is at most a raise). -/
theorem gate_room (R inc : Int) (g : Gate) (a : Answer) (hRi : R ≤ inc) (hg : g.spent ≤ g.cap)
    (hs : (gate R inc g a).stopped = false) : R ≤ (gate R inc g a).cap - (gate R inc g a).spent := by
  by_cases hc : g.spent < g.cap - R
  · have ha : gateAsks R g = false := by simp [gateAsks, hc]
    have hg' : gate R inc g a = g := by simp [gate, ha]
    rw [hg']
    omega
  · have ha : gateAsks R g = true := by simp [gateAsks, hc]
    cases a with
    | raise =>
      have hg' : gate R inc g .raise = { g with cap := g.cap + inc, raises := g.raises + 1 } := by simp [gate, ha]
      rw [hg']
      show R ≤ g.cap + inc - g.spent
      omega
    | stop =>
      have hg' : gate R inc g .stop = { g with stopped := true } := by simp [gate, ha]
      rw [hg'] at hs
      simp at hs

/-- After the gate, the budget a call holds is not negative and fits in what is left under the cap. -/
theorem budget_after_gate (R inc M : Int) (g : Gate) (a : Answer) (hR : 0 ≤ R) (hRi : R ≤ inc) (hM : 0 ≤ M)
    (hg : g.spent ≤ g.cap) (hs : (gate R inc g a).stopped = false) :
    0 ≤ budget M (gate R inc g a) ∧ budget M (gate R inc g a) ≤ (gate R inc g a).cap - (gate R inc g a).spent := by
  have := gate_room R inc g a hRi hg hs
  unfold budget
  omega

/-- One call through the gate keeps spent within the cap. -/
theorem call_inv (R inc M : Int) (g : Gate) (c : Call) (hR : 0 ≤ R) (hRi : R ≤ inc) (hM : 0 ≤ M) (hc : Honest c)
    (hg : g.spent ≤ g.cap) : (call R inc M g c).spent ≤ (call R inc M g c).cap := by
  unfold call
  split
  · exact hg
  · split
    · have h1 := gate_spent R inc g c.answer
      rcases gate_raises R inc g c.answer with ⟨-, h2⟩ | ⟨-, h2⟩ <;> omega
    · next _ h2 =>
      have hs : (gate R inc g c.answer).stopped = false := by simpa using h2
      have hb := budget_after_gate R inc M g c.answer hR hRi hM hg hs
      have hch := hc (budget M (gate R inc g c.answer)) hb.1
      show (gate R inc g c.answer).spent + c.charge (budget M (gate R inc g c.answer)) ≤ (gate R inc g c.answer).cap
      omega

/-- Over any sequence of calls and approvals, spent never exceeds the cap (`R` the reserve, `inc` a raise, `M` the
most a call holds, `0 <= R <= inc` and `0 <= M`; in the engine 5, 500 and 200 cents). -/
theorem calls_inv (R inc M : Int) (hR : 0 ≤ R) (hRi : R ≤ inc) (hM : 0 ≤ M) :
    ∀ (g : Gate) (cs : List Call), (∀ c ∈ cs, Honest c) → g.spent ≤ g.cap →
      (calls R inc M g cs).spent ≤ (calls R inc M g cs).cap
  | _, [], _, hg => hg
  | g, c :: cs, hcs, hg =>
    calls_inv R inc M hR hRi hM (call R inc M g c) cs (fun x hx => hcs x (by simp [hx]))
      (call_inv R inc M g c hR hRi hM (hcs c (by simp)) hg)

theorem call_raises (R inc M : Int) (g : Gate) (c : Call) :
    ((call R inc M g c).raises = g.raises ∧ (call R inc M g c).cap = g.cap) ∨
    ((call R inc M g c).raises = g.raises + 1 ∧ (call R inc M g c).cap = g.cap + inc) := by
  unfold call
  split
  · exact Or.inl ⟨rfl, rfl⟩
  · split
    · exact gate_raises R inc g c.answer
    · exact gate_raises R inc g c.answer

/-- The cap only ever moves by approvals: after any calls it is the starting cap plus `inc` per approved raise. -/
theorem calls_raises (R inc M : Int) : ∀ (g : Gate) (cs : List Call),
    ∃ k : Int, 0 ≤ k ∧ ((calls R inc M g cs).raises : Int) = g.raises + k ∧
      (calls R inc M g cs).cap = g.cap + inc * k
  | g, [] => ⟨0, Int.le_refl 0, by simp [calls], by simp [calls]⟩
  | g, c :: cs => by
    obtain ⟨k, hk0, hk1, hk2⟩ := calls_raises R inc M (call R inc M g c) cs
    rcases call_raises R inc M g c with ⟨h1, h2⟩ | ⟨h1, h2⟩
    · refine ⟨k, hk0, ?_, ?_⟩
      · show ((calls R inc M (call R inc M g c) cs).raises : Int) = g.raises + k
        omega
      · show (calls R inc M (call R inc M g c) cs).cap = g.cap + inc * k
        rw [hk2, h2]
    · refine ⟨k + 1, by omega, ?_, ?_⟩
      · show ((calls R inc M (call R inc M g c) cs).raises : Int) = g.raises + (k + 1)
        omega
      · show (calls R inc M (call R inc M g c) cs).cap = g.cap + inc * (k + 1)
        rw [hk2, h2, Int.mul_add, Int.mul_one]
        omega

/-- Spent never exceeds the starting cap plus a raise per approval the person gave. -/
theorem spent_within_approved (R inc M : Int) (hR : 0 ≤ R) (hRi : R ≤ inc) (hM : 0 ≤ M) (g : Gate)
    (cs : List Call) (hcs : ∀ c ∈ cs, Honest c) (hg : g.spent ≤ g.cap) :
    ∃ k : Int, 0 ≤ k ∧ ((calls R inc M g cs).raises : Int) = g.raises + k ∧
      (calls R inc M g cs).spent ≤ g.cap + inc * k := by
  obtain ⟨k, hk0, hk1, hk2⟩ := calls_raises R inc M g cs
  exact ⟨k, hk0, hk1, hk2 ▸ calls_inv R inc M hR hRi hM g cs hcs hg⟩

/-- A stopped lab spends nothing more. -/
theorem calls_stopped (R inc M : Int) : ∀ (g : Gate) (cs : List Call), g.stopped = true → calls R inc M g cs = g
  | _, [], _ => rfl
  | g, c :: cs, h => by
    have hc : call R inc M g c = g := by simp [call, h]
    show calls R inc M (call R inc M g c) cs = g
    rw [hc]
    exact calls_stopped R inc M g cs h

/-! ### `Engine._ask` as written: the gate once, then up to two attempts on one budget -/

/-- The budget `_ask` as first written gave a call: `max(spend_cap - spent, CALL_RESERVE)`. -/
def budgetAsWritten (R : Int) (g : Gate) : Int := max (g.cap - g.spent) R

/-- `_ask` as first written: the gate once, the budget computed once, then the first attempt and, when its reply was
not usable JSON, a second attempt given the same budget. -/
def askAsWritten (R inc : Int) (g : Gate) (a : Answer) (first second : Int → Int) (retried : Bool) : Gate :=
  if g.stopped then g
  else if (gate R inc g a).stopped then gate R inc g a
  else if retried then
    { gate R inc g a with
      spent := (gate R inc g a).spent + first (budgetAsWritten R (gate R inc g a)) +
        second (budgetAsWritten R (gate R inc g a)) }
  else
    { gate R inc g a with spent := (gate R inc g a).spent + first (budgetAsWritten R (gate R inc g a)) }

/-- With a retry, `_ask` as first written broke the cap with no approval: cap 100 cents, nothing spent, two attempts
that each keep to the 100-cent budget they were given, 200 cents spent. -/
theorem askAsWritten_breaks_cap :
    ∃ (g : Gate) (a : Answer) (first second : Int → Int),
      g.spent ≤ g.cap ∧ Honest ⟨first, a⟩ ∧ Honest ⟨second, a⟩ ∧
      (askAsWritten 5 500 g a first second true).raises = g.raises ∧
      (askAsWritten 5 500 g a first second true).cap < (askAsWritten 5 500 g a first second true).spent :=
  ⟨⟨0, 100, false, 0⟩, .raise, fun b => b, fun b => b, by decide, fun b hb => ⟨hb, Int.le_refl b⟩,
    fun b hb => ⟨hb, Int.le_refl b⟩, by decide, by decide⟩

/-! ### `Engine._ask` as fixed: a retry goes through the gate again, on what is left -/

/-- `_ask` as the code now runs it: the first attempt is a gated call, and a retry after an unusable reply is a
second gated call with its own budget and, if the gate asks, the person's own answer. -/
def ask (R inc M : Int) (g : Gate) (first : Call) : Option Call → Gate
  | none => call R inc M g first
  | some second => call R inc M (call R inc M g first) second

/-- So `_ask`, retried or not, keeps spent within the cap. -/
theorem ask_inv (R inc M : Int) (g : Gate) (first : Call) (second : Option Call) (hR : 0 ≤ R) (hRi : R ≤ inc)
    (hM : 0 ≤ M) (h1 : Honest first) (h2 : ∀ c, second = some c → Honest c) (hg : g.spent ≤ g.cap) :
    (ask R inc M g first second).spent ≤ (ask R inc M g first second).cap := by
  cases second with
  | none => exact call_inv R inc M g first hR hRi hM h1 hg
  | some c =>
    exact call_inv R inc M (call R inc M g first) c hR hRi hM (h2 c rfl) (call_inv R inc M g first hR hRi hM h1 hg)

/-- On the case that broke the cap as written: cap 100 cents, nothing spent, both attempts charging their whole
budget. Now the retry finds nothing left, asks, and spends within the raised cap. -/
theorem ask_fixes_the_counterexample :
    (ask 5 500 200 ⟨0, 100, false, 0⟩ ⟨fun b => b, .raise⟩ (some ⟨fun b => b, .raise⟩)).raises = 1 ∧
    (ask 5 500 200 ⟨0, 100, false, 0⟩ ⟨fun b => b, .raise⟩ (some ⟨fun b => b, .raise⟩)).spent ≤
      (ask 5 500 200 ⟨0, 100, false, 0⟩ ⟨fun b => b, .raise⟩ (some ⟨fun b => b, .raise⟩)).cap := by
  decide

/-! ### Calls at the same time (`Engine._hold`, `Engine._settle`)

Each call holds its budget out of the room left until it settles, so what calls in flight may still spend is counted
before the next call starts. Starts, settles and the person's answers can come in any order. -/

/-- The sum of a list. -/
def total : List Int → Int
  | [] => 0
  | x :: xs => x + total xs

/-- The `i`-th element, if there is one. -/
def nth : List Int → Nat → Option Int
  | [], _ => none
  | x :: _, 0 => some x
  | _ :: xs, n + 1 => nth xs n

/-- The list without its `i`-th element. -/
def without : List Int → Nat → List Int
  | [], _ => []
  | _ :: xs, 0 => xs
  | x :: xs, n + 1 => x :: without xs n

def AllNonneg : List Int → Prop
  | [] => True
  | x :: xs => 0 ≤ x ∧ AllNonneg xs

/-- The lab's spend with calls in flight: `holds` are the budgets of calls that have not settled, newest first. -/
structure Book where
  spent : Int
  cap : Int
  holds : List Int
  stopped : Bool
  raises : Nat

/-- What is left under the cap once what calls in flight hold is counted. -/
def Book.left (b : Book) : Int := b.cap - b.spent - total b.holds

/-- What can happen next. `start most`: a call holds up to `most` of the room left, when more than the reserve is
left (otherwise it waits, or asks); `settle i charge`: the `i`-th call in flight ends, charging `charge` of what it
held; `answer a`: with no call in flight and no room left, the person answers. -/
inductive Event where
  | start (most : Int)
  | settle (i : Nat) (charge : Int → Int)
  | answer (a : Answer)

/-- A settle keeps to the budget its call held. -/
def HonestEvent : Event → Prop
  | .settle _ c => ∀ b, 0 ≤ b → 0 ≤ c b ∧ c b ≤ b
  | _ => True

def happen (R inc : Int) (b : Book) : Event → Book
  | .start most =>
    if !b.stopped && decide (R < b.left) && decide (0 ≤ most) then { b with holds := min b.left most :: b.holds }
    else b
  | .settle i c =>
    match nth b.holds i with
    | some h => { b with holds := without b.holds i, spent := b.spent + c h }
    | none => b
  | .answer a =>
    if !b.stopped && b.holds.isEmpty && decide (b.left ≤ R) then
      match a with
      | .raise => { b with cap := b.cap + inc, raises := b.raises + 1 }
      | .stop => { b with stopped := true }
    else b

def play (R inc : Int) : Book → List Event → Book
  | b, [] => b
  | b, e :: es => play R inc (happen R inc b e) es

/-- Spent plus everything calls in flight hold is within the cap, and no hold is negative. -/
abbrev Within (b : Book) : Prop := b.spent + total b.holds ≤ b.cap ∧ AllNonneg b.holds

theorem total_nonneg : ∀ (l : List Int), AllNonneg l → 0 ≤ total l
  | [], _ => by simp [total]
  | x :: xs, h => by
    have := total_nonneg xs h.2
    have := h.1
    simp only [total]
    omega

theorem total_without : ∀ (l : List Int) (i : Nat) (h : Int), nth l i = some h → total (without l i) = total l - h
  | [], _, _, hn => by simp [nth] at hn
  | x :: xs, 0, h, hn => by
    simp only [nth, Option.some.injEq] at hn
    subst hn
    simp only [without, total]
    omega
  | x :: xs, n + 1, h, hn => by
    simp only [nth] at hn
    have := total_without xs n h hn
    simp only [without, total]
    omega

theorem nth_nonneg : ∀ (l : List Int) (i : Nat) (h : Int), AllNonneg l → nth l i = some h → 0 ≤ h
  | [], _, _, _, hn => by simp [nth] at hn
  | x :: xs, 0, h, hl, hn => by
    simp only [nth, Option.some.injEq] at hn
    subst hn
    exact hl.1
  | _ :: xs, n + 1, h, hl, hn => nth_nonneg xs n h hl.2 hn

theorem without_nonneg : ∀ (l : List Int) (i : Nat), AllNonneg l → AllNonneg (without l i)
  | [], i, _ => by cases i <;> simp [without, AllNonneg]
  | _ :: _, 0, hl => hl.2
  | _ :: xs, n + 1, hl => ⟨hl.1, without_nonneg xs n hl.2⟩

/-- Every start, settle and answer keeps spent plus what is held within the cap. -/
theorem happen_within (R inc : Int) (hinc : 0 ≤ inc) (b : Book) (e : Event) (he : HonestEvent e)
    (hb : Within b) : Within (happen R inc b e) := by
  obtain ⟨h1, h2⟩ := hb
  cases e with
  | start most =>
    simp only [happen]
    split
    · next hc =>
      simp only [Bool.and_eq_true, Bool.not_eq_true', decide_eq_true_eq] at hc
      obtain ⟨⟨_, hl⟩, hm⟩ := hc
      unfold Book.left at hl
      refine And.intro ?_ (And.intro ?_ h2)
      · show b.spent + (min (b.cap - b.spent - total b.holds) most + total b.holds) ≤ b.cap
        omega
      · show 0 ≤ min (b.cap - b.spent - total b.holds) most
        omega
    · exact And.intro h1 h2
  | settle i c =>
    simp only [happen]
    split
    · next h hn =>
      have ht := total_without b.holds i h hn
      have hh := nth_nonneg b.holds i h h2 hn
      have hc : 0 ≤ c h ∧ c h ≤ h := he h hh
      refine And.intro ?_ (without_nonneg b.holds i h2)
      show b.spent + c h + total (without b.holds i) ≤ b.cap
      omega
    · exact And.intro h1 h2
  | answer a =>
    simp only [happen]
    split
    · cases a with
      | raise => exact And.intro (by show b.spent + total b.holds ≤ b.cap + inc; omega) h2
      | stop => exact And.intro h1 h2
    · exact And.intro h1 h2

/-- Over any interleaving of calls, settles and answers, spent plus what is held stays within the cap. -/
theorem play_within (R inc : Int) (hinc : 0 ≤ inc) :
    ∀ (b : Book) (es : List Event), (∀ e ∈ es, HonestEvent e) → Within b → Within (play R inc b es)
  | _, [], _, hb => hb
  | b, e :: es, hes, hb =>
    play_within R inc hinc (happen R inc b e) es (fun x hx => hes x (by simp [hx]))
      (happen_within R inc hinc b e (hes e (by simp)) hb)

/-- So, with calls running at the same time, spent never exceeds the cap. -/
theorem play_spent_within_cap (R inc : Int) (hinc : 0 ≤ inc) (b : Book) (es : List Event)
    (hes : ∀ e ∈ es, HonestEvent e) (hb : Within b) : (play R inc b es).spent ≤ (play R inc b es).cap := by
  obtain ⟨h1, h2⟩ := play_within R inc hinc b es hes hb
  have := total_nonneg _ h2
  omega

/-- A stopped lab starts no call; calls already in flight still settle and are charged. -/
theorem start_when_stopped (R inc most : Int) (b : Book) (h : b.stopped = true) :
    happen R inc b (.start most) = b := by
  simp [happen, h]

/-- The person is asked only when no call is in flight: with one in flight, an answer changes nothing. -/
theorem answer_waits_for_calls (R inc : Int) (a : Answer) (b : Book) (h : b.holds ≠ []) :
    happen R inc b (.answer a) = b := by
  cases hb : b.holds with
  | nil => exact absurd hb h
  | cons x xs => simp [happen, hb]

/-! ## 10. Resume after a crash (`Engine._ask` with the record, `Engine._resume`)

A run asks for replies by key. A key already in the record comes back from it at no cost; any other is paid for and
recorded in one transaction (`Engine._settle` with `then`). A crash keeps the record, and the app, started again,
asks from the beginning of the run. -/

/-- One start of the app asking keys in order: returns the record after, and the keys it paid for. -/
def replay : List Nat → List Nat → List Nat × List Nat
  | rec, [] => (rec, [])
  | rec, k :: ks =>
    if k ∈ rec then replay rec ks
    else ((replay (k :: rec) ks).1, k :: (replay (k :: rec) ks).2)

/-- Any number of starts of the app, each asking some keys (up to its crash, or all of them), each from the record
the last one left. -/
def resumes : List Nat → List (List Nat) → List Nat × List Nat
  | rec, [] => (rec, [])
  | rec, r :: rs => ((resumes (replay rec r).1 rs).1, (replay rec r).2 ++ (resumes (replay rec r).1 rs).2)

/-- No key twice. -/
def Distinct : List Nat → Prop
  | [] => True
  | k :: ks => k ∉ ks ∧ Distinct ks

theorem distinct_append : ∀ (a b : List Nat), Distinct a → Distinct b → (∀ x ∈ a, x ∉ b) → Distinct (a ++ b)
  | [], _, _, hb, _ => hb
  | x :: xs, b, ha, hb, h => by
    refine ⟨fun hm => ?_, distinct_append xs b ha.2 hb (fun y hy => h y (by simp [hy]))⟩
    rcases List.mem_append.mp hm with hm | hm
    · exact ha.1 hm
    · exact h x (by simp) hm

/-- The record only grows. -/
theorem replay_keeps : ∀ (rec ks : List Nat) (k : Nat), k ∈ rec → k ∈ (replay rec ks).1
  | _, [], _, h => h
  | rec, j :: js, k, h => by
    by_cases hj : j ∈ rec
    · simp only [replay, hj, ite_true]
      exact replay_keeps rec js k h
    · simp only [replay, hj, ite_false]
      exact replay_keeps (j :: rec) js k (by simp [h])

/-- A key paid for is recorded. -/
theorem replay_paid_kept : ∀ (rec ks : List Nat) (k : Nat), k ∈ (replay rec ks).2 → k ∈ (replay rec ks).1
  | _, [], _, h => by simp [replay] at h
  | rec, j :: js, k, h => by
    by_cases hj : j ∈ rec
    · simp only [replay, hj, ite_true] at h ⊢
      exact replay_paid_kept rec js k h
    · simp only [replay, hj, ite_false, List.mem_cons] at h ⊢
      rcases h with rfl | h
      · exact replay_keeps (k :: rec) js k (by simp)
      · exact replay_paid_kept (k := k) (j :: rec) js h

/-- A key is paid for only if the record did not have it. -/
theorem replay_paid_new : ∀ (rec ks : List Nat) (k : Nat), k ∈ (replay rec ks).2 → k ∉ rec
  | _, [], _, h => by simp [replay] at h
  | rec, j :: js, k, h => by
    by_cases hj : j ∈ rec
    · simp only [replay, hj, ite_true] at h
      exact replay_paid_new rec js k h
    · simp only [replay, hj, ite_false, List.mem_cons] at h
      rcases h with rfl | h
      · exact hj
      · exact fun hk => replay_paid_new (j :: rec) js k h (by simp [hk])

/-- Within one start of the app, each key is paid for at most once. -/
theorem replay_pays_once : ∀ (rec ks : List Nat), Distinct (replay rec ks).2
  | _, [] => trivial
  | rec, j :: js => by
    by_cases hj : j ∈ rec
    · simp only [replay, hj, ite_true]
      exact replay_pays_once rec js
    · simp only [replay, hj, ite_false]
      exact ⟨fun hm => replay_paid_new (j :: rec) js j hm (by simp), replay_pays_once (j :: rec) js⟩

theorem resumes_paid_new : ∀ (rec : List Nat) (runs : List (List Nat)) (k : Nat), k ∈ (resumes rec runs).2 → k ∉ rec
  | _, [], _, h => by simp [resumes] at h
  | rec, r :: rs, k, h => by
    simp only [resumes, List.mem_append] at h
    rcases h with h | h
    · exact replay_paid_new rec r k h
    · exact fun hk => resumes_paid_new _ rs k h (replay_keeps rec r k hk)

/-- Over any number of crashes and restarts, each key is paid for at most once. -/
theorem resumes_pay_once : ∀ (rec : List Nat) (runs : List (List Nat)), Distinct (resumes rec runs).2
  | _, [] => trivial
  | rec, r :: rs => distinct_append _ _ (replay_pays_once rec r) (resumes_pay_once _ rs)
      (fun x hx hb => resumes_paid_new _ rs x hb (replay_paid_kept rec r x hx))

/-- And every key a run asked is in the record after it, so the next start pays for none of them again. -/
theorem replay_records_all : ∀ (rec ks : List Nat) (k : Nat), k ∈ ks → k ∈ (replay rec ks).1
  | _, [], _, h => by simp at h
  | rec, j :: js, k, h => by
    by_cases hj : j ∈ rec
    · simp only [replay, hj, ite_true]
      rcases List.mem_cons.mp h with rfl | h
      · exact replay_keeps rec js k hj
      · exact replay_records_all rec js k h
    · simp only [replay, hj, ite_false]
      rcases List.mem_cons.mp h with rfl | h
      · exact replay_keeps (k :: rec) js k (by simp)
      · exact replay_records_all (j :: rec) js k h

end Autolab

/-! ## The checker

`tests/test_formal.py` sends one case a line and reads one result line (`= ...`) back. Each case runs the functions
proved above. -/

open Autolab

def b2i (b : Bool) : Int := if b then 1 else 0

def blankOffer : Offer := { price := 0, accounts := 0, tam := 0, grossMargin := 0 }

def emit (xs : List Int) : String := "= " ++ " ".intercalate (xs.map toString)

/-- The gate machine over a list of (answer, per-mille of the budget charged) calls; for each call: asked, stopped,
cap, spent, budget. -/
def gateTrace (R inc M : Int) : Gate → List (Int × Int) → List Int
  | _, [] => []
  | g, (a, k) :: rest =>
    let c : Call := { charge := fun b => b * k / 1000, answer := if a == 0 then .raise else .stop }
    let g' := call R inc M g c
    [b2i (!g.stopped && gateAsks R g), b2i g'.stopped, g'.cap, g'.spent, budget M (gate R inc g c.answer)] ++
      gateTrace R inc M g' rest

def pairs : List Int → List (Int × Int)
  | a :: k :: rest => (a, k) :: pairs rest
  | _ => []

def triples : List Int → List (Int × Int × Int)
  | a :: b :: c :: rest => (a, b, c) :: triples rest
  | _ => []

/-- (0, most, _) starts a call; (1, i, k) settles the `i`-th call in flight charging `k` per mille of its hold;
(2, a, _) is the person's answer, 0 to raise and 1 to stop. -/
def toEvent (t : Int × Int × Int) : Event :=
  if t.1 == 0 then .start t.2.1
  else if t.1 == 1 then .settle t.2.1.toNat (fun h => h * t.2.2 / 1000)
  else .answer (if t.2.1 == 0 then .raise else .stop)

/-- The book over a list of events; for each: spent, cap, total held, stopped, and the budget a start was given
(-1 when it was not). -/
def holdTrace (R inc : Int) : Book → List (Int × Int × Int) → List Int
  | _, [] => []
  | b, t :: rest =>
    let b' := happen R inc b (toEvent t)
    let given := if b'.holds.length > b.holds.length then b'.holds.headD 0 else -1
    [b'.spent, b'.cap, total b'.holds, b2i b'.stopped, given] ++ holdTrace R inc b' rest

def answer (ws : List String) : String :=
  match ws with
  | [] => "= error empty"
  | op :: args =>
    let ns := args.filterMap String.toInt?
    if ns.length != args.length then "= error parse" else
    match op, ns with
    | "fund", [alive, month, h, cash, raised, has, amount] =>
      let s : Co := { month := month.toNat, cash := cash, alive := alive == 1, idea := 0, offer := blankOffer,
                      eng := 0, sales := 0, customers := 0, pipeline := 0, mrr := 0, legacy := 0, legacyChurn := 0,
                      building := 0, raised := raised }
      let t := fund h.toNat s (if has == 1 then some amount else none)
      emit [t.cash, t.raised]
    | "pivot", [month, cash, alive, eng, sales, cust, pipe, mrr, legacy, lc, building, raised,
                price, accounts, tam, gm, idea, churn] =>
      let s : Co := { month := month.toNat, cash := cash, alive := alive == 1, idea := 0, offer := blankOffer,
                      eng := eng, sales := sales, customers := cust, pipeline := pipe, mrr := mrr, legacy := legacy,
                      legacyChurn := lc, building := building.toNat, raised := raised }
      let o : Offer := { price := price, accounts := accounts, tam := tam, grossMargin := gm }
      let t := pivot s o idea.toNat churn
      emit [t.month, t.cash, b2i t.alive, t.eng, t.sales, t.customers, t.pipeline, t.mrr, t.legacy, t.legacyChurn,
            t.building, t.raised, t.offer.price, t.offer.accounts, t.offer.tam, t.offer.grossMargin, t.idea]
    | "score", alive :: months :: h :: start :: tgt :: rev :: trace =>
      let k := keeps h.toNat (alive == 1) months.toNat (runwayOk start trace)
      let q := scoreQ k rev tgt
      emit [b2i k, scorePm k rev tgt, q.1, q.2]
    | "grade", [ua, ub, up, hasBest] =>
      let d := gradeDefined (hasBest == 1) ub up
      emit [b2i d, if d then gradePm ua ub up else 0, ua - ub, up - ub]
    | "book", [cash, income, costs, building] =>
      let c := book cash income costs
      emit [c, b2i (decide (0 ≤ c)), (countdown building.toNat : Int), b2i (decide (0 < building))]
    | "gate", r :: inc :: m :: spent :: cap :: cs =>
      emit (gateTrace r inc m { spent := spent, cap := cap, stopped := false, raises := 0 } (pairs cs))
    | "hold", r :: inc :: spent :: cap :: es =>
      emit (holdTrace r inc { spent := spent, cap := cap, holds := [], stopped := false, raises := 0 } (triples es))
    | _, _ => "= error unknown case"

def main : IO Unit := do
  let stdin ← IO.getStdin
  repeat
    let line ← stdin.getLine
    if line.isEmpty then break
    let ws := (line.trimAscii.toString.splitOn " ").filter (· ≠ "")
    if !ws.isEmpty then IO.println (answer ws)
