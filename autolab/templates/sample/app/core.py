"""What the product does: interest owed on a late invoice, and a reminder that asks for it."""

FORM = [
    {"name": "amount", "label": "Invoice amount (USD)", "type": "number", "placeholder": "12000"},
    {"name": "days_late", "label": "Days past the due date", "type": "number", "placeholder": "45"},
    {"name": "rate", "label": "Yearly interest rate the law allows (%)", "type": "number", "placeholder": "12"},
    {"name": "payer", "label": "Who owes it", "type": "text", "placeholder": "Riverside School District"},
]


def interest(amount, days_late, rate):
    """Simple interest for the days past due."""
    if amount < 0 or days_late < 0 or not 0 <= rate <= 100:
        raise ValueError("amount and days must not be negative, and the rate is between 0 and 100")
    return round(amount * rate / 100 * days_late / 365, 2)


def run(values):
    amount, days, rate = float(values["amount"]), float(values["days_late"]), float(values["rate"])
    owed = interest(amount, days, rate)
    payer = values.get("payer") or "your office"
    return {"title": f"{payer} owes ${amount + owed:,.2f}",
            "headers": ["", "USD"], "rows": [["Invoice", f"{amount:,.2f}"], ["Interest", f"{owed:,.2f}"],
                                              ["Total due", f"{amount + owed:,.2f}"]],
            "text": f"Reminder to {payer}: the invoice of ${amount:,.2f} is {days:.0f} days past due. With interest at "
                    f"{rate:g}% a year, ${amount + owed:,.2f} is now due. Please arrange payment this week."}
