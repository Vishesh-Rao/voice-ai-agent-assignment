"""Mock data for tomorrow's 10 booked visits, 3 technicians and 4 waiting-list customers."""
from datetime import date, timedelta


def tomorrow_iso() -> str:
    return (date.today() + timedelta(days=1)).isoformat()


TECHNICIANS = [
    {"technician_id": 1, "name": "Ravi Kumar", "skills": ["cooling", "laundry"]},
    {"technician_id": 2, "name": "Anita Sharma", "skills": ["laundry", "cooking"]},
    {"technician_id": 3, "name": "Imran Qureshi", "skills": ["heating", "cooking", "laundry"]},
]

# Customers 1-10 have a visit tomorrow. Customers 11-14 are on the waiting list.
CUSTOMERS = [
    {"customer_id": 1, "name": "Sunita Verma", "phone": "+91-98100-10001", "address": "12/B, Green Park, New Delhi", "preferred_language": "en"},
    {"customer_id": 2, "name": "Rajesh Iyer", "phone": "+91-98100-10002", "address": "Flat 402, Sunrise Residency, Powai, Mumbai", "preferred_language": "en"},
    {"customer_id": 3, "name": "Meena Kulkarni", "phone": "+91-98100-10003", "address": "7, Shivaji Nagar, Pune", "preferred_language": "en"},
    {"customer_id": 4, "name": "Arjun Nair", "phone": "+91-98100-10004", "address": "22, Sector 12, Dwarka, New Delhi", "preferred_language": "en"},
    {"customer_id": 5, "name": "Farida Khan", "phone": "+91-98100-10005", "address": "5-A, Bandra West, Mumbai", "preferred_language": "en"},
    {"customer_id": 6, "name": "Sanjay Gupta", "phone": "+91-98100-10006", "address": "18, Rajendra Nagar, Delhi", "preferred_language": "en"},
    {"customer_id": 7, "name": "Vikram Desai", "phone": "+91-98100-10007", "address": "9, Satellite Road, Ahmedabad", "preferred_language": "en"},
    {"customer_id": 8, "name": "Priya Menon", "phone": "+91-98100-10008", "address": "301, Indiranagar, Bengaluru", "preferred_language": "en"},
    {"customer_id": 9, "name": "Kavita Rao", "phone": "+91-98100-10009", "address": "44, Banjara Hills, Hyderabad", "preferred_language": "en"},
    {"customer_id": 10, "name": "Mohan Das", "phone": "+91-98100-10010", "address": "16, Salt Lake, Kolkata", "preferred_language": "hi"},
    {"customer_id": 11, "name": "Deepak Joshi", "phone": "+91-98100-20001", "address": "3, Lajpat Nagar, New Delhi", "preferred_language": "en"},
    {"customer_id": 12, "name": "Neha Kapoor", "phone": "+91-98100-20002", "address": "8, Koregaon Park, Pune", "preferred_language": "en"},
    {"customer_id": 13, "name": "Ramesh Pillai", "phone": "+91-98100-20003", "address": "27, T Nagar, Chennai", "preferred_language": "en"},
    {"customer_id": 14, "name": "Aarti Singh", "phone": "+91-98100-20004", "address": "11, Gomti Nagar, Lucknow", "preferred_language": "en"},
]

# 10 visits tomorrow, 3 technicians x 4 slots = 12 slots, so 2 slots stay open.
# Every 11:00-13:00 slot is booked -> "11 AM" is a full slot for the test cases.
VISITS = [
    {"visit_id": 1, "customer_id": 1, "technician_id": 1, "slot": "09:00", "appliance": "Refrigerator", "problem": "Not cooling, freezer works"},
    {"visit_id": 2, "customer_id": 2, "technician_id": 2, "slot": "09:00", "appliance": "Washing machine", "problem": "Water leaking from the bottom"},
    {"visit_id": 3, "customer_id": 3, "technician_id": 3, "slot": "09:00", "appliance": "Water heater", "problem": "No hot water"},
    {"visit_id": 4, "customer_id": 4, "technician_id": 1, "slot": "11:00", "appliance": "Air conditioner", "problem": "Not cooling"},
    {"visit_id": 5, "customer_id": 5, "technician_id": 2, "slot": "16:00", "appliance": "Microwave oven", "problem": "Not heating food"},
    {"visit_id": 6, "customer_id": 6, "technician_id": 3, "slot": "11:00", "appliance": "Dishwasher", "problem": "Not draining"},
    {"visit_id": 7, "customer_id": 7, "technician_id": 2, "slot": "11:00", "appliance": "Oven", "problem": "Not heating"},
    {"visit_id": 8, "customer_id": 8, "technician_id": 1, "slot": "16:00", "appliance": "Refrigerator", "problem": "Making loud noise"},
    {"visit_id": 9, "customer_id": 9, "technician_id": 1, "slot": "14:00", "appliance": "Air conditioner", "problem": "Leaking water"},
    {"visit_id": 10, "customer_id": 10, "technician_id": 3, "slot": "14:00", "appliance": "Gas stove", "problem": "One burner does not light"},
]

WAITING_LIST = [
    {"waiting_id": 1, "customer_id": 11, "appliance": "Water heater", "problem": "Not heating, no hot water",
     "preferred_start": "09:00", "preferred_end": "11:00", "flexible": False, "priority": 1},
    {"waiting_id": 2, "customer_id": 12, "appliance": "Washing machine", "problem": "Showing error code E3",
     "preferred_start": "11:00", "preferred_end": "13:00", "flexible": False, "priority": 2},
    {"waiting_id": 3, "customer_id": 13, "appliance": "Washing machine", "problem": "Water leaking",
     "preferred_start": "14:00", "preferred_end": "16:00", "flexible": True, "priority": 3},
    {"waiting_id": 4, "customer_id": 14, "appliance": "Microwave oven", "problem": "Not heating",
     "preferred_start": "16:00", "preferred_end": "18:00", "flexible": True, "priority": 4},
]

# Appliance -> skill that a technician must have.
_SKILL_RULES = [
    (("refrigerator", "fridge", "air conditioner", "air-conditioner", "ac "), "cooling"),
    (("washing machine", "dishwasher"), "laundry"),
    (("microwave", "oven", "gas stove", "stove", "chimney"), "cooking"),
    (("water heater", "geyser", "boiler"), "heating"),
]


def required_skill(appliance: str):
    text = " " + (appliance or "").lower().strip() + " "
    for words, skill in _SKILL_RULES:
        for word in words:
            if word in text:
                return skill
    return None


def slot_end_for(slot_start: str) -> str:
    ends = {"09:00": "11:00", "11:00": "13:00", "14:00": "16:00", "16:00": "18:00"}
    return ends[slot_start]
