"""Rule-based scheme matcher.

The LLM only collects the user's details and speaks. THIS file decides
who is eligible, so the answer is always the same for the same facts
(important for the accuracy number we show the judges).

Profile fields (None = unknown):
  age, gender (female/male/transgender), occupation
  (farmer/artisan/student/business/salaried/govt_employee/unemployed/homemaker/retired/other),
  annual_income (family, rupees), marital_status (widow/married/single),
  owns_land, has_pucca_house, has_lpg, is_bpl, community (SC/ST/SCC/BC/MBC/DNC/Minority/OC),
  is_tax_payer, has_govt_pension, is_family_head, owns_vehicle, has_business,
  is_differently_abled, studying_after_class_10, govt_employee_in_family
"""
import json
from pathlib import Path

SCHEMES_PATH = Path(__file__).resolve().parent.parent / "data" / "schemes.json"
SCHEMES = {s["id"]: s for s in json.loads(SCHEMES_PATH.read_text(encoding="utf-8"))}

PM_INCOME_LIMIT = {"SC": 250000, "ST": 250000, "SCC": 250000,
                   "BC": 200000, "MBC": 200000, "DNC": 200000, "Minority": 200000}


def _run(profile, checks):
    """checks = list of (field, test_function, reason_if_failed)."""
    fails, missing = [], []
    for field, test, reason in checks:
        value = profile.get(field)
        if value is None:
            missing.append(field)
        elif not test(value):
            fails.append(reason)
    return fails, missing


def _rules(sid, p):
    not_govt = lambda v: v != "govt_employee"
    if sid == "pm_kisan":
        return [
            ("owns_land", lambda v: v is True, "needs own cultivable land (tenant farmers are not covered)"),
            ("is_tax_payer", lambda v: v is False, "income tax payers are not covered"),
            ("occupation", not_govt, "government employees are not covered"),
        ]
    if sid == "kmut":
        return [
            ("gender", lambda v: v in ("female", "transgender"), "only women / transgender heads of family"),
            ("age", lambda v: v >= 21, "minimum age is 21"),
            ("is_family_head", lambda v: v is True, "must be the family head on the ration card"),
            ("annual_income", lambda v: v <= 250000, "family income must be below Rs 2.5 lakh"),
            ("is_tax_payer", lambda v: v is False, "income tax payers are not covered"),
            ("occupation", not_govt, "government employees are not covered"),
            ("has_govt_pension", lambda v: v is False, "pension holders are not covered"),
            ("owns_vehicle", lambda v: v is False, "owners of car/jeep/tractor are not covered"),
        ]
    if sid == "old_age_pension":
        return [
            ("age", lambda v: v >= 60, "minimum age is 60"),
            ("is_bpl", lambda v: v is True, "must be poor / BPL / destitute"),
            ("has_govt_pension", lambda v: v is False, "people with another govt pension are not covered"),
            ("is_tax_payer", lambda v: v is False, "income tax payers are not covered"),
        ]
    if sid == "widow_pension":
        return [
            ("gender", lambda v: v == "female", "only for women"),
            ("marital_status", lambda v: v == "widow", "must be a widow (and not remarried)"),
            ("annual_income", lambda v: v <= 120000, "family income must be below Rs 1.2 lakh"),
            ("has_govt_pension", lambda v: v is False, "people with another govt pension are not covered"),
        ]
    if sid == "pm_vishwakarma":
        return [
            ("age", lambda v: v >= 18, "minimum age is 18"),
            ("occupation", lambda v: v == "artisan", "only for traditional artisans (carpenter, potter, tailor, barber, etc.)"),
            ("govt_employee_in_family", lambda v: v is False, "no family member in govt service"),
        ]
    if sid == "post_matric_scholarship":
        return [
            ("studying_after_class_10", lambda v: v is True, "must be studying after Class 10"),
            ("community", lambda v: v in PM_INCOME_LIMIT, "scheme covers SC/ST/SCC/BC/MBC/DNC/Minority only"),
            ("annual_income", lambda v: v <= PM_INCOME_LIMIT.get(p.get("community"), 200000),
             "family income is above the limit for this community"),
        ]
    if sid == "pmay":
        return [
            ("has_pucca_house", lambda v: v is False, "must not own a pucca house anywhere in India"),
            ("annual_income", lambda v: v <= 900000, "family income is above Rs 9 lakh"),
        ]
    if sid == "cmchis":
        return [
            ("annual_income", lambda v: v <= 120000 or p.get("is_differently_abled") is True,
             "family income must be below Rs 1.2 lakh (not needed for differently abled)"),
        ]
    if sid == "pmuy":
        return [
            ("gender", lambda v: v == "female", "only women can apply"),
            ("age", lambda v: v >= 18, "minimum age is 18"),
            ("has_lpg", lambda v: v is False, "household must not already have an LPG connection"),
            ("is_bpl", lambda v: v is True or p.get("community") in ("SC", "ST", "MBC"),
             "must be BPL / SC / ST / MBC household"),
        ]
    if sid == "pm_mudra":
        return [
            ("age", lambda v: 18 <= v <= 65, "age must be between 18 and 65"),
            ("has_business", lambda v: v is True, "needs a small non-farm business (or a plan for one)"),
        ]
    return []


# Things we do not ask in the conversation (to keep it short). We assume "no" unless the
# user said otherwise. The Tamil answer tells the user to confirm at the office.
DEFAULTS = {
    "is_tax_payer": False,
    "owns_vehicle": False,
    "govt_employee_in_family": False,
    "is_differently_abled": False,
}


def match_all(profile):
    profile = {**DEFAULTS, **{k: v for k, v in profile.items() if v is not None}}
    results = []
    for sid, s in SCHEMES.items():
        fails, missing = _run(profile, _rules(sid, profile))
        if fails:
            status = "not_eligible"
        elif missing:
            status = "check"          # nothing failed, but some facts unknown
        else:
            status = "eligible"
        results.append({
            "id": sid, "name": s["name"], "name_ta": s["name_ta"], "status": status,
            "why_not": fails, "unknown": missing,
            "benefit": s["benefit"], "documents": s["documents"],
            "apply": s["apply"], "source": s["source"], "notes": s.get("notes"),
        })
    order = {"eligible": 0, "check": 1, "not_eligible": 2}
    results.sort(key=lambda r: order[r["status"]])
    return results


# Questions are asked in this order. A question is skipped if the answer is known
# or does not apply (e.g. no need to ask a man about widow status).
def next_field(profile):
    p = profile
    plan = [
        ("age", True),
        ("gender", True),
        ("occupation", True),
        ("annual_income", True),
        ("marital_status", p.get("gender") == "female"),
        ("is_family_head", p.get("gender") in ("female", "transgender")),
        ("owns_land", p.get("occupation") == "farmer"),
        ("studying_after_class_10", p.get("occupation") == "student"),
        ("community", p.get("occupation") == "student"),
        ("has_business", p.get("occupation") in ("business", "unemployed", "homemaker", "artisan")),
        ("has_pucca_house", True),
        ("has_lpg", p.get("gender") == "female"),
        ("is_bpl", True),
        ("has_govt_pension", (p.get("age") or 0) >= 60 or p.get("marital_status") == "widow"),
    ]
    for field, applies in plan:
        if applies and p.get(field) is None:
            return field
    return None
