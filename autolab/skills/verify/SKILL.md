---
name: verify
description: Check big jumps twice before the lab builds on them
---

- When a bet scores more than 20% above the best so far, re-run its check: re-read every quote against its saved
  source, or re-run the market test with fresh noise.
- A gain that does not hold is recorded as not holding, and the lower score stands.
