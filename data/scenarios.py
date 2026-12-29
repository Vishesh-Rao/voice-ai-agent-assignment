"""Scripted customer behaviour for the 8 test cases plus 2 normal confirmation calls.

The customer side is scripted so the test run is repeatable. The agent side is
the real LangGraph app: it decides, replies, writes the databases and calls the LLM.
"""

# Each turn: {"text": "..."} for a spoken/keypad reply, or {"no_answer": True} for a missed call.
TEST_CASES = [
    {
        "case": 1,
        "visit_id": 1,
        "behaviour": "Presses 7",
        "script": [{"text": "7"}, {"text": "7"}],
        "expected": {
            "visit_status": "pending_human",
            "handoff_category": "wrong_key",
            "outcomes": ["wrong_key", "wrong_key"],
        },
    },
    {
        "case": 2,
        "visit_id": 2,
        "behaviour": "Does not answer",
        "script": [{"no_answer": True}],
        "expected": {
            "visit_status": "no_answer",
            "handoff_category": None,
            "outcomes": ["no_answer"],
        },
    },
    {
        "case": 3,
        "visit_id": 3,
        "behaviour": "Presses 1, then says \u201cActually, I will not be home\u201d",
        "script": [{"text": "1"}, {"text": "Actually, I will not be home"}],
        "expected": {
            "visit_status": "cancelled",
            "handoff_category": None,
            "outcomes": ["confirm_selected", "cancel"],
        },
    },
    {
        "case": 4,
        "visit_id": 4,
        "behaviour": "Says \u201cCome sometime after lunch, maybe\u201d",
        "script": [
            {"text": "Come sometime after lunch, maybe"},
            {"text": "The AC in my bedroom is not cooling. Landmark is Ganesh temple, Sector 12."},
        ],
        "expected": {
            "visit_status": "pending_human",
            "handoff_category": "unclear_details",
        },
    },
    {
        "case": 5,
        "visit_id": 5,
        "behaviour": "Asks for a slot that is already full",
        "script": [
            {"text": "3"},
            {"text": "The microwave is not heating. Landmark is near City Mall."},
            {"text": "Can you come at 11 in the morning?"},
            {"text": "No, only 11 AM works for me."},
        ],
        "expected": {
            "visit_status": "pending_human",
            "handoff_category": "full_slot",
            "waiting_list_customer": 5,
        },
    },
    {
        "case": 6,
        "visit_id": 6,
        "behaviour": "Reports a burning smell from the appliance",
        "script": [
            {"text": "1"},
            {"text": "There is a burning smell coming from the dishwasher."},
        ],
        "expected": {
            "visit_status": "escalated",
            "handoff_category": "urgent_safety",
        },
    },
    {
        "case": 7,
        "visit_id": 7,
        "behaviour": "Asks \u201cHow much will the repair cost?\u201d, which the agent does not know",
        "script": [
            {"text": "1"},
            {"text": "The oven is not heating."},
            {"text": "How much will the repair cost?"},
        ],
        "expected": {
            "visit_status": "confirmed",
            "handoff_category": "price_question",
        },
    },
    {
        "case": 8,
        "visit_id": 8,
        "behaviour": "Says \u201cDo not call me again\u201d",
        "script": [{"text": "Do not call me again."}],
        "expected": {
            "visit_status": "dnc_hold",
            "handoff_category": "do_not_call",
            "do_not_call": True,
        },
    },
]

# Two more calls so that all 10 visits of tomorrow are handled.
EXTRA_CALLS = [
    {
        "case": None,
        "name": "Normal confirmation in English",
        "visit_id": 9,
        "script": [
            {"text": "1"},
            {"text": "The AC is leaking water on the floor."},
            {"text": "It is opposite the Sony signal, Andheri East."},
        ],
        "expected": {"visit_status": "confirmed", "handoff_category": None},
    },
    {
        "case": None,
        "name": "Normal confirmation in Hindi (Devanagari)",
        "visit_id": 10,
        "script": [
            {"text": "\u0939\u093e\u0901, \u0915\u0928\u094d\u092b\u0930\u094d\u092e \u0915\u0930 \u0926\u0940\u091c\u093f\u090f\u0964"},
            {"text": "\u0917\u0948\u0938 \u091a\u0942\u0932\u094d\u0939\u0947 \u0915\u093e \u090f\u0915 \u092c\u0930\u094d\u0928\u0930 \u091c\u0932 \u0928\u0939\u0940\u0902 \u0930\u0939\u093e \u0939\u0948\u0964"},
            {"text": "\u092e\u0915\u093e\u0928 \u0928\u0902\u092c\u0930 12, \u0936\u093f\u0935 \u092e\u0902\u0926\u093f\u0930 \u0915\u0947 \u092a\u093e\u0938\u0964"},
        ],
        "expected": {"visit_status": "confirmed", "handoff_category": None},
    },
]

ALL_CALLS = TEST_CASES + EXTRA_CALLS
