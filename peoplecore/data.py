"""Synthetic seed data. Nothing here describes real people or real pay."""

from __future__ import annotations

from datetime import date

from .authz import EMPLOYEE, HR, MANAGER, PAYROLL
from .models import AttendanceException, Document, Employee, LeaveRequest, PerformanceReview
from .money import parse_inr
from .payroll import Adjustment

# Company-level headline figures shown on the overview. These are fixed demo
# numbers, not derived from the eight sample records below.
HEADCOUNT = 248
HEADCOUNT_DELTA = 12
PRESENT_TODAY = 218
PRESENT_DELTA_PCT = 4.8
ATTENDANCE_TREND = [72, 80, 76, 88, 84, 91, 87]
DEPARTMENT_HEADCOUNT = [("Engineering", 96), ("People Ops", 42), ("Sales", 38), ("Finance", 28)]

# Which sample employee each demo persona acts as.
PERSONA_EMPLOYEE = {
    HR: "EMP-1032",  # Priya Nair
    MANAGER: "EMP-0900",  # Maya Chen
    PAYROLL: "EMP-1107",  # Rohan Kapoor
    EMPLOYEE: "EMP-1048",  # Aarav Mehta
}


def _emp(id, name, department, title, manager_id, status, location, joined, basic, allowances):
    return Employee(
        id=id,
        name=name,
        department=department,
        title=title,
        manager_id=manager_id,
        status=status,
        location=location,
        joined=joined,
        basic_paise=parse_inr(basic),
        allowances_paise=tuple(parse_inr(a) for a in allowances),
    )


EMPLOYEES = [
    _emp("EMP-0900", "Maya Chen", "Engineering", "Head of Engineering", None, "Active", "Bengaluru", date(2018, 6, 11), "220000", ("88000", "30000")),
    _emp("EMP-0901", "Nikhil Rao", "Finance", "Finance Controller", None, "Active", "Delhi", date(2019, 2, 4), "180000", ("72000", "20000")),
    _emp("EMP-0902", "Leena Menon", "Sales", "Sales Director", None, "Active", "Mumbai", date(2019, 9, 16), "170000", ("68000", "25000")),
    _emp("EMP-1048", "Aarav Mehta", "Engineering", "Senior Product Engineer", "EMP-0900", "Active", "Bengaluru", date(2022, 3, 12), "125000", ("50000", "15000")),
    _emp("EMP-1032", "Priya Nair", "People Operations", "HR Business Partner", "EMP-0900", "Active", "Mumbai", date(2021, 8, 4), "95000", ("38000", "10000")),
    _emp("EMP-1107", "Rohan Kapoor", "Finance", "Payroll Analyst", "EMP-0901", "On leave", "Delhi", date(2023, 11, 18), "70000", ("28000", "8000")),
    _emp("EMP-0986", "Sana Iqbal", "Design", "Product Designer", "EMP-0900", "Active", "Hyderabad", date(2020, 1, 27), "98000", ("39200", "9000")),
    _emp("EMP-1120", "Kabir Shah", "Sales", "Account Executive", "EMP-0902", "Onboarding", "Pune", date(2024, 9, 2), "60000", ("24000", "6000")),
]

LEAVE_REQUESTS = [
    LeaveRequest("LV-2098", "EMP-1032", "Earned leave", date(2024, 9, 19), date(2024, 9, 20), "Family commitment"),
    LeaveRequest("LV-2101", "EMP-1107", "Sick leave", date(2024, 9, 24), date(2024, 9, 24), "Medical appointment"),
    LeaveRequest("LV-2103", "EMP-1120", "Casual leave", date(2024, 9, 26), date(2024, 9, 27), "Relocation paperwork"),
    LeaveRequest("LV-2094", "EMP-1048", "Earned leave", date(2024, 9, 5), date(2024, 9, 6), "Travel", status="approved", decided_by="EMP-0900"),
    LeaveRequest("LV-2090", "EMP-0986", "Casual leave", date(2024, 9, 12), date(2024, 9, 12), "Personal", status="approved", decided_by="EMP-0900"),
]

# Remaining days per employee and leave type.
LEAVE_BALANCES = {
    "EMP-0900": {"Earned leave": 14, "Casual leave": 6, "Sick leave": 8},
    "EMP-0901": {"Earned leave": 12, "Casual leave": 5, "Sick leave": 8},
    "EMP-0902": {"Earned leave": 11, "Casual leave": 4, "Sick leave": 7},
    "EMP-1048": {"Earned leave": 8, "Casual leave": 5, "Sick leave": 8},
    "EMP-1032": {"Earned leave": 10, "Casual leave": 6, "Sick leave": 8},
    "EMP-1107": {"Earned leave": 7, "Casual leave": 4, "Sick leave": 6},
    "EMP-0986": {"Earned leave": 9, "Casual leave": 4, "Sick leave": 8},
    "EMP-1120": {"Earned leave": 0, "Casual leave": 3, "Sick leave": 4},
}

ATTENDANCE_EXCEPTIONS = [
    AttendanceException("ATT-4481", "EMP-1107", date(2024, 9, 16), "09:00–18:00 · Finance", "Missing clock-out", "Last event recorded at 17:42 from Bengaluru office network."),
    AttendanceException("ATT-4479", "EMP-1048", date(2024, 9, 17), "10:00–19:00 · Engineering", "Late clock-in", "Clock-in at 10:52; no shift-swap request on file."),
    AttendanceException("ATT-4483", "EMP-1120", date(2024, 9, 18), "09:30–18:30 · Sales", "Duplicate clock-in", "Two clock-in events three minutes apart from different devices."),
]

PAYROLL_ADJUSTMENTS = {
    "EMP-1120": (Adjustment("earning", parse_inr("5000"), "Onboarding reimbursement"),),
    "EMP-1107": (Adjustment("deduction", parse_inr("2500"), "Loss-of-pay correction"),),
}

DOCUMENTS = [
    Document("DOC-501", "EMP-1120", "Offer letter", date(2024, 8, 20), "Verified"),
    Document("DOC-502", "EMP-1120", "PAN card · number masked", date(2024, 9, 3), "Pending verification"),
    Document("DOC-503", "EMP-1048", "Employment contract", date(2022, 3, 10), "Verified"),
    Document("DOC-504", "EMP-1032", "Work visa", date(2023, 1, 9), "Verified", expires_on=date(2024, 10, 15)),
    Document("DOC-505", "EMP-1107", "Bank mandate · account masked", date(2023, 11, 20), "Verified"),
    Document("DOC-506", "EMP-0986", "Employment contract", date(2020, 1, 20), "Verified"),
]

PERFORMANCE_REVIEWS = [
    PerformanceReview("EMP-1048", "Q3 2024", "In progress", 3, 4, False),
    PerformanceReview("EMP-1032", "Q3 2024", "Awaiting acknowledgement", 5, 5, False),
    PerformanceReview("EMP-1107", "Q3 2024", "In progress", 2, 4, False),
    PerformanceReview("EMP-0986", "Q3 2024", "Completed", 4, 4, True),
    PerformanceReview("EMP-1120", "Probation", "In progress", 1, 3, False),
]

# (audit id number, actor, action, target, minutes ago, tone)
AUDIT_SEED = [
    (3382, "Maya Chen", "Approved leave request", "Priya Nair · 19–20 Sep", 9, "success"),
    (3381, "System", "Payroll input snapshot created", "September 2024 · 8 sample employees", 24, "neutral"),
    (3379, "Nikhil Rao", "Corrected attendance exception", "Rohan Kapoor · 16 Sep", 41, "warning"),
    (3374, "Priya Nair", "Uploaded onboarding document", "Kabir Shah · PAN masked", 60, "neutral"),
]
