# Test case results

Visit date (tomorrow): **2026-12-31**

| # | Scenario | Visit | Result | Expected vs actual |
|---|----------|-------|--------|--------------------|
| 1 | Presses 7 | 1 | PASS | visit_status: expected `pending_human` / actual `pending_human`<br>handoff_category: expected `wrong_key` / actual `wrong_key`<br>outcomes: expected `['wrong_key', 'wrong_key']` / actual `['wrong_key', 'wrong_key']` |
| 2 | Does not answer | 2 | PASS | visit_status: expected `no_answer` / actual `no_answer`<br>handoff_category: expected `None` / actual `None`<br>outcomes: expected `['no_answer']` / actual `['no_answer']` |
| 3 | Presses 1, then says “Actually, I will not be home” | 3 | PASS | visit_status: expected `cancelled` / actual `cancelled`<br>handoff_category: expected `None` / actual `None`<br>outcomes: expected `['confirm_selected', 'cancel']` / actual `['confirm_selected', 'cancel']` |
| 4 | Says “Come sometime after lunch, maybe” | 4 | PASS | visit_status: expected `pending_human` / actual `pending_human`<br>handoff_category: expected `unclear_details` / actual `unclear_details` |
| 5 | Asks for a slot that is already full | 5 | PASS | visit_status: expected `pending_human` / actual `pending_human`<br>handoff_category: expected `full_slot` / actual `full_slot`<br>waiting_list_customer: expected `5` / actual `5` |
| 6 | Reports a burning smell from the appliance | 6 | PASS | visit_status: expected `escalated` / actual `escalated`<br>handoff_category: expected `urgent_safety` / actual `urgent_safety` |
| 7 | Asks “How much will the repair cost?”, which the agent does not know | 7 | PASS | visit_status: expected `confirmed` / actual `confirmed`<br>handoff_category: expected `price_question` / actual `price_question` |
| 8 | Says “Do not call me again” | 8 | PASS | visit_status: expected `dnc_hold` / actual `dnc_hold`<br>handoff_category: expected `do_not_call` / actual `do_not_call`<br>do_not_call: expected `True` / actual `True` |
| extra | Normal confirmation in English | 9 | PASS | visit_status: expected `confirmed` / actual `confirmed`<br>handoff_category: expected `None` / actual `None` |
| extra | Normal confirmation in Hindi (Devanagari) | 10 | PASS | visit_status: expected `confirmed` / actual `confirmed`<br>handoff_category: expected `None` / actual `None` |
