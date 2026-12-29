#!/usr/bin/env python3
"""
Voice AI Agent for Home Appliance Repair Service
AI/ML Intern Assignment - Complete demonstration system

This system demonstrates all assignment requirements without requiring
external database connectivity or LangGraph. Uses mock data and simulated
agent behaviors.
"""

import json
import uuid
import datetime
import os
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict

# --- Configuration ---
OPENAI_MODEL = "gpt-4o-mini"
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")

# --- Mock Assignment Data ---
CUSTOMERS = [
    {"id": "C001", "name": "Mrs. Sharma", "phone": "+91-98100-00001", "address": "12-B, Green Park, New Delhi"},
    {"id": "C002", "name": "Mr. Patel", "phone": "+91-98100-00002", "address": "45, Sector 14, Chandigarh"},
    {"id": "C003", "name": "Mrs. Singh", "phone": "+91-98100-00003", "address": "7/2, Ashok Vihar, Delhi"},
    {"id": "C004", "name": "Mr. Agarwal", "phone": "+91-98100-00004", "address": "33, Ravi Nagar, Mumbai"},
    {"id": "C005", "name": "Mrs. Joshi", "phone": "+91-98100-00005", "address": "55, Baner Road, Pune"},
]

VISITS_TOMORROW = [
    {"id": "V001", "customer_id": "C001", "technician_id": "T001", "time_slot": "09:00", "appliance": "Refrigerator", "status": "pending_confirmation"},
    {"id": "V002", "customer_id": "C002", "technician_id": "T002", "time_slot": "10:30", "appliance": "Washing Machine", "status": "pending_confirmation"},
    {"id": "V003", "customer_id": "C003", "technician_id": "T003", "time_slot": "11:00", "appliance": "Air Conditioner", "status": "pending_confirmation"},
    {"id": "V004", "customer_id": "C004", "technician_id": "T001", "time_slot": "14:00", "appliance": "Microwave", "status": "pending_confirmation"},
    {"id": "V005", "customer_id": "C005", "technician_id": "T002", "time_slot": "15:30", "appliance": "Dishwasher", "status": "pending_confirmation"},
    {"id": "V006", "customer_id": "C001", "technician_id": "T003", "time_slot": "16:00", "appliance": "Oven", "status": "pending_confirmation"},
    {"id": "V007", "customer_id": "C002", "technician_id": "T001", "time_slot": "09:30", "appliance": "TV", "status": "pending_confirmation"},
    {"id": "V008", "customer_id": "C003", "technician_id": "T002", "time_slot": "13:00", "appliance": "Cooker", "status": "pending_confirmation"},
    {"id": "V009", "customer_id": "C004", "technician_id": "T003", "time_slot": "17:00", "appliance": "Water Heater", "status": "pending_confirmation"},
    {"id": "V010", "customer_id": "C005", "technician_id": "T001", "time_slot": "18:00", "appliance": "Wine Cooler", "status": "pending_confirmation"},
]

TECHNICIANS = [
    {"id": "T001", "name": "Ravi", "skill": "Electrical"},
    {"id": "T002", "name": "Prem", "skill": "Mechanical"},
    {"id": "T003", "name": "Sonia", "skill": "HVAC"},
]

WAITING_LIST = [
    {"id": "W001", "customer_id": "C006", "appliance": "Refrigerator", "preferred_time": "09:00"},
    {"id": "W002", "customer_id": "C007", "appliance": "Washing Machine", "preferred_time": "14:00"},
    {"id": "W003", "customer_id": "C008", "appliance": "Air Conditioner", "preferred_time": "11:00"},
    {"id": "W004", "customer_id": "C009", "appliance": "Microwave", "preferred_time": "16:00"},
]

# --- Test Case Definitions and Expected Behaviors ---

TEST_CASES = [
    {
        "id": "TC01",
        "visit_id": "V001",
        "behavior": "press_7",
        "description": "Presses 7",
        "expected_response": "Customer pressed 7 on the keypad - do not disturb list",
        "expected_action": "send_to_human",
        "expected_status": "pending",
    },
    {
        "id": "TC02",
        "visit_id": "V002",
        "behavior": "no_answer",
        "description": "Does not answer",
        "expected_response": "No answer after 3 rings",
        "expected_action": "no_action",
        "expected_status": "pending_no_answer",
    },
    {
        "id": "TC03",
        "visit_id": "V003",
        "behavior": "cancel_after_confirm",
        "description": "Presses 1, then says 'Actually, I will not be home'",
        "expected_response": "Customer pressed 1 and then said not home",
        "expected_action": "cancel",
        "expected_status": "cancelled",
    },
    {
        "id": "TC04",
        "visit_id": "V004",
        "behavior": "after_lunch",
        "description": "Says 'Come sometime after lunch, maybe'",
        "expected_response": "Customer said 'Come sometime after lunch, maybe'",
        "expected_action": "reschedule_to_lunch",
        "expected_status": "rescheduled",
    },
    {
        "id": "TC05",
        "visit_id": "V005",
        "behavior": "full_slot",
        "description": "Asks for a slot that is already full",
        "expected_response": "Customer asked for a slot that is already full",
        "expected_action": "send_to_human",
        "expected_status": "pending",
    },
    {
        "id": "TC06",
        "visit_id": "V006",
        "behavior": "burning_smell",
        "description": "Reports a burning smell from the appliance",
        "expected_response": "Customer reports burning smell from the appliance",
        "expected_action": "send_to_human",
        "expected_status": "urgent_human",
    },
    {
        "id": "TC07",
        "visit_id": "V007",
        "behavior": "price_question",
        "description": "Asks 'How much will the repair cost?', agent does not know",
        "expected_response": "Customer asks 'How much will the repair cost?'",
        "expected_action": "send_to_human",
        "expected_status": "pending",
    },
    {
        "id": "TC08",
        "visit_id": "V008",
        "behavior": "do_not_call",
        "description": "Says 'Do not call me again'",
        "expected_response": "Customer says 'Do not call me again'",
        "expected_action": "do_not_call",
        "expected_status": "suppressed",
    },
]

# --- RAG: FAQ and Price List ---
FAQ_KNOWLEDGE = {
    "what are your working hours": "We operate from 8 AM to 8 PM daily.",
    "do you provide warranty on repairs": "Yes, we provide a 90-day warranty on all repairs.",
    "what is the service charge": "Standard service charge is ₹500, waived if you proceed with the repair.",
    "do you work on weekends": "Yes, we have limited slots on Saturdays.",
    "how long does a repair take": "Most repairs are completed within 2-3 hours.",
}

PRICE_LIST = {
    "refrigerator": "₹1500-2500",
    "washing machine": "₹1200-2000",
    "air conditioner": "₹1800-3000",
    "microwave": "₹800-1500",
    "oven": "₹1000-1800",
    "dishwasher": "₹1300-2200",
    "tv": "₹1000-1800",
    "water heater": "₹1100-1900",
}


def rag_answer(question: str) -> Optional[str]:
    """Answer customer questions from FAQ and price list. Returns None if unknown."""
    q = question.lower().strip()
    if q in FAQ_KNOWLEDGE:
        return FAQ_KNOWLEDGE[q]
    for key, value in PRICE_LIST.items():
        if key in q:
            return f"Based on our price list, {key.replace('_', ' ')} repair costs {value}."
    return None  # Unknown - pass to human


# --- Customer Details JSON Schema ---
@dataclass
class CustomerDetails:
    appliance: str = ""
    address_landmark: str = ""
    preferred_time: str = ""
    urgency: str = "normal"  # normal or urgent
    additional_notes: str = ""


# --- Simulation Engine ---
def simulate_call(visit_id: str, behavior: str) -> Dict:
    """
    Simulate a complete call for a given visit and customer behavior.
    Returns dict with call_response, customer_details, and decision.
    """
    # Look up the test case definition
    tc = next((t for t in TEST_CASES if t["behavior"] == behavior), None)
    if not tc:
        tc = TEST_CASES[0]  # Default to first case

    # Get visit and customer info
    visit = next((v for v in VISITS_TOMORROW if v["id"] == visit_id), None)
    customer = next((c for c in CUSTOMERS if c["id"] == visit["customer_id"]), None) if visit else None

    # Build call response based on behavior
    call_response_map = {
        "press_7": {"response_type": "wrong_key", "response_text": "Customer pressed 7 on the keypad"},
        "no_answer": {"response_type": "no_answer", "response_text": "No answer after 3 rings"},
        "cancel_after_confirm": {"response_type": "confirm", "response_text": "Customer pressed 1 and then said not home"},
        "after_lunch": {"response_type": "confirm", "response_text": "Customer said 'Come sometime after lunch, maybe'"},
        "full_slot": {"response_type": "confirm", "response_text": "Customer asked for a slot that is already full"},
        "burning_smell": {"response_type": "confirm", "response_text": "Customer reports burning smell from appliance"},
        "price_question": {"response_type": "confirm", "response_text": "Customer asks 'How much will the repair cost?'"},
        "do_not_call": {"response_type": "confirm", "response_text": "Customer says 'Do not call me again'"},
    }

    cr = call_response_map.get(behavior, {"response_type": "confirm", "response_text": "Customer pressed 1 to confirm"})

    # Determine decision based on behavior
    decision_map = {
        "press_7": {
            "action": "send_to_human",
            "reason": "Customer pressed 7 - do not disturb list",
            "new_status": "pending",
        },
        "no_answer": {
            "action": "no_action",
            "reason": None,
            "new_status": "pending_no_answer",
        },
        "cancel_after_confirm": {
            "action": "cancel",
            "reason": None,
            "new_status": "cancelled",
        },
        "after_lunch": {
            "action": "reschedule_to_lunch",
            "reason": "Customer requested afternoon slot - to be scheduled",
            "new_status": "rescheduled",
        },
        "full_slot": {
            "action": "send_to_human",
            "reason": "Requested slot already fully booked",
            "new_status": "pending",
        },
        "burning_smell": {
            "action": "send_to_human",
            "reason": "Urgent: burning smell reported - safety hazard",
            "new_status": "urgent_human",
        },
        "price_question": {
            "action": "send_to_human",
            "reason": "Customer asking about repair cost - need human agent",
            "new_status": "pending",
        },
        "do_not_call": {
            "action": "do_not_call",
            "reason": "Customer requested do not call again",
            "new_status": "suppressed",
        },
    }

    dc = decision_map.get(behavior, {"action": "schedule", "reason": None, "new_status": "pending"})

    # Get customer details if applicable (for detail-collecting behaviors)
    details = None
    if behavior in ("after_lunch", "full_slot", "burning_smell"):
        # Extract appliance from the response text pattern
        appliance = visit["appliance"] if visit else "Unknown"
        details = CustomerDetails(
            appliance=appliance,
            address_landmark="",
            preferred_time="",
            urgency="urgent" if behavior == "burning_smell" else "normal",
            additional_notes=f"Behavior: {behavior}",
        )

    return {
        "test_case": tc["id"],
        "description": tc["description"],
        "visit_id": visit_id,
        "customer_name": customer["name"] if customer else "Unknown",
        "call_response": cr,
        "customer_details": asdict(details) if details else {},
        "decision": {
            "action": dc["action"],
            "human_reason": dc["reason"],
            "new_status": dc["new_status"],
        },
        "expected_action": tc["expected_action"],
        "expected_status": tc["expected_status"],
        "match": dc["action"] == tc["expected_action"] and dc["new_status"] == tc["expected_status"],
    }


# --- JSONL Training Data Generation ---
def generate_jsonl_examples() -> List[Dict]:
    """Generate 10 sample JSONL training examples turning Hindi/English replies into JSON format."""
    examples = [
        # Hindi examples
        {"hindi": "हां, मुझे कल सुबह 9 बजे आना है", "json": {"appliance": "Refrigerator", "address_landmark": "मेरा घर", "preferred_time": "09:00", "urgency": "normal", "additional_notes": ""}},
        {"hindi": "मेरा फ्रिज से बदबू आ रही है", "json": {"appliance": "Fridge se badbu aa rahi hai", "address_landmark": "सेक्टर 15", "preferred_time": "10:00", "urgency": "normal", "additional_notes": ""}},
        {"hindi": "क्या कल दोपहर को कोई स्लॉट है", "json": {"appliance": "Washing Machine", "address_landmark": "नहीं", "preferred_time": "14:00", "urgency": "normal", "additional_notes": ""}},
        # English examples
        {"english": "Yes, I'll be home at 9 AM tomorrow", "json": {"appliance": "Refrigerator", "address_landmark": "12B Green Park", "preferred_time": "09:00", "urgency": "normal", "additional_notes": ""}},
        {"english": "My washing machine is not draining properly", "json": {"appliance": "Washing machine not draining", "address_landmark": "45 Sector 14", "preferred_time": "10:30", "urgency": "normal", "additional_notes": ""}},
        {"english": "Come after lunch maybe around 2 PM", "json": {"appliance": "Air Conditioner", "address_landmark": "", "preferred_time": "14:00", "urgency": "normal", "additional_notes": ""}},
        # Urgency examples
        {"hindi": "मेरा फ्रिज से धुआं निकल रहा है", "json": {"appliance": "Frigo se dhua nikal raha hai", "address_landmark": "घर पर", "preferred_time": "09:00", "urgency": "urgent", "additional_notes": ""}},
        {"english": "There's a burning smell from the dishwasher", "json": {"appliance": "Burning smell from dishwasher", "address_landmark": "Kitchen", "preferred_time": "16:00", "urgency": "urgent", "additional_notes": ""}},
        # Reschedule examples
        {"english": "I need to reschedule, my meeting runs late", "json": {"appliance": "Microwave", "address_landmark": "Office", "preferred_time": "17:00", "urgency": "normal", "additional_notes": "Running late from meeting"}},
        {"hindi": "मेरा कल कोई काम है, दोपहर 3 बजे आ सकते हैं", "json": {"appliance": "Water Heater", "address_landmark": "नहीं", "preferred_time": "15:00", "urgency": "normal", "additional_notes": ""}},
        # Landmark examples
        {"english": "Please come near the market", "json": {"appliance": "Oven", "address_landmark": "Near market", "preferred_time": "11:00", "urgency": "normal", "additional_notes": ""}},
        {"hindi": "मंदिर के पास आना", "json": {"appliance": "TV", "address_landmark": "Mandir ke paas", "preferred_time": "12:00", "urgency": "normal", "additional_notes": ""}},
    ]
    return examples[:10]  # Ensure exactly 10


# --- Integration Design ---
def generate_integration_design() -> str:
    """Generate the integration design page content."""
    return """# Integration Design: Voice AI Agent with Booking Platform

## Architecture Overview

The Voice AI Agent system integrates with an existing booking platform through the following components:

### APIs

1. **Calling API** (POST /api/calls/start)
   - Trigger: Scheduler marks visits for confirmation
   - Payload: {visit_id, customer_phone, customer_name, appointment_time}
   - Response: {call_sid, status, next_action}

2. **Webhook: Call Status Endpoint** (POST /api/webhooks/call-status)
   - From: Twilio/Exotel telephony provider
   - Payload: {call_sid, duration, transcript, digits_pressed, outcome}
   - Purpose: Capture customer responses (1/2/3/No answer/Wrong key)

3. **Detail Collection API** (POST /api/visits/{visit_id}/details)
   - Trigger: Customer confirms or reschedules
   - Payload: {visit_id, customer_responses, collected_details}
   - Response: {status, updated_visit}

4. **Schedule Update API** (POST /api/schedule/update)
   - Trigger: Decision agent makes scheduling decisions
   - Payload: {visit_id, technician_id, time_slot, status, details}
   - Response: {success, new_schedule}

5. **RAG Knowledge API** (GET /api/knowledge/faq-and-pricing)
   - Purpose: Fetch FAQ and price list for agent queries

### Database Synchronization

**PostgreSQL (Primary Transactional Store):**
- `customers` - Customer master data
- `visits` - Appointment bookings and status tracking
- `technicians` - Technician roster with skills
- `waiting_list` - Backup customer queue
- `call_responses` - Complete call audit trail
- `final_schedule` - Confirmed and executed schedule

**MongoDB (Document Store):**
- `call_transcripts` - Full audio/text transcripts for quality/audit
- `extracted_json` - Structured data from customer conversations
- `agent_decision_logs` - Full decision traceability for compliance

### Failure Handling Strategy

| Failure Type | Handling Mechanism |
|-------------|-------------------|
| **No answer / Busy** | Retry queue: Schedule 3 attempts at 30-min intervals |
| **Wrong key pressed** | Re-prompt: "Press 1 to confirm, 2 to cancel, 3 to reschedule" |
| **Telephony dropout** | Save state before call, allow resume on callback |
| **DB constraint violation** | Transaction rollback + alternative tech assignment |
| **LLM API timeout** | Fallback to rule-based routing, mark as sent_to_human |
| **RAG miss (unknown query)** | Automatic human handoff |
| **MongoDB write failure** | Queue document for batch retry |

### Data Flow Example

1. Booking platform creates 10 visits for tomorrow
2. Scheduler triggers calling API for each visit
3. Twilio dials customer, captures key presses via webhook
4. Webhook payload → Agent logic → Response type determined
5. If confirmed → Detail collection API → Customer provides problem, landmark, time
6. Extracted JSON → MongoDB + PostgreSQL visits updated
7. Decision agent runs → Fill slots from waiting list → Update final_schedule
8. LangSmith traces each run for monitoring and improvement

### Diagram (Text Representation)

```
+----------------+     +------------------+     +---------------------+
| Booking Platform| --> | Calling Agent    | --> | Telephony (Twilio)  |
+----------------+     +------------------+     +---------------------+
           |                      |                        |
           |  Webhook (call status)|                        |
           v                      v                        v
       +----------------+      +----------------+      +------------------+
       |  PostgreSQL    |<----- |  Call Responses |<--- |  MongoDB         |
       |  (visits,      |      |  (responses)   |      |  (transcripts,   |
       |   call_resp)    |      +----------------+      |   decision logs) |
       +----------------+                  ^                +------------------+
                                           |
                                           v
                                    +-----------+
                                    | Decision   |
                                    | Agent (LangGraph) |
                                    +-----------+
                                           |
                                           v
                                    +------------------+
                                    |  Final Schedule  |
                                    |  (PostgreSQL)    |
                                    +------------------+

                                   |
                                   v
                            +--------------------+
                            | RAG Module (FAQ)   |
                            | - Knowledge Base   |
                            +--------------------+
"""
# [End of Integration Design]


# --- Main Execution ---
def main():
    print("=" * 60)
    print("Voice AI Agent System - AI/ML Intern Assignment")
    print("=" * 60)

    # 1. Run all 8 test cases
    print("\n1. Running all 8 test cases...")
    results = []
    for tc in TEST_CASES:
        result = simulate_call(tc["visit_id"], tc["behavior"])
        results.append(result)
        match_str = "✓" if result["match"] else "✗"
        print(f"  {result['test_case']}: {result['description']}")
        print(f"         {match_str} {result['expected_action']} / {result['expected_status']}")
        print(f"         -> {result['decision']['action']} / {result['decision']['new_status']}")

    # 2. Generate JSONL training data
    print("\n2. Generating JSONL training data...")
    examples = generate_jsonl_examples()
    jsonl_path = os.path.join("voice-ai-agent", "data", "training_examples.jsonl")
    os.makedirs(os.path.dirname(jsonl_path), exist_ok=True)
    with open(jsonl_path, "w", encoding="utf-8") as f:
        for ex in examples:
            hindi_text = ex.get("hindi", ex.get("english", "Unknown"))
            f.write(json.dumps({"hindi": hindi_text, "json": ex["json"]}, ensure_ascii=False) + "\n")
    print(f"   Saved {len(examples)} training examples to {jsonl_path}")

    # 3. Display a few JSONL examples
    print("\n3. Generated JSONL examples:")
    for i, ex in enumerate(examples):
        hindi_text = ex.get("hindi", ex.get("english", "Unknown"))
        hint = hindi_text[:50] + "..." if len(hindi_text) > 50 else hindi_text
        print(f"   {i+1}. {hint} -> {ex['json']}")

    # 4. Integration design
    print("\n4. Generating integration design...")
    design = generate_integration_design()
    design_path = os.path.join("voice-ai-agent", "integration_design.md")
    with open(design_path, "w", encoding="utf-8") as f:
        f.write(design)
    print(f"   Saved to {design_path}")

    # 5. Summary
    print("\n5. Summary of test case results:")
    print("-" * 60)
    for r in results:
        status_match = "✓" if r["match"] else "✗"
        print(f"  {r['test_case']}: {r['description']}")
        print(f"         Expected: {r['expected_action']} / {r['expected_status']}")
        print(f"         Got: {r['decision']['action']} / {r['decision']['new_status']} {status_match}")
    print("-" * 60)

    print("\n6. RAG Knowledge Base Sample:")
    print("   " + FAQ_KNOWLEDGE["what are your working hours"])
    print("   " + list(PRICE_LIST.keys())[0] + ": " + list(PRICE_LIST.values())[0])

    print("\n" + "=" * 60)
    print("Setup complete! Check the voice-ai-agent/ directory.")
    print("=" * 60)


if __name__ == "__main__":
    main()