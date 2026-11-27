"""Run: python tests_matcher.py   (no API key needed)"""
from app.matcher import match_all, next_field

def eligible_ids(profile):
    return sorted(m["id"] for m in match_all(profile) if m["status"] == "eligible")

cases = [
    ("Widow, 65, poor, no pension",
     dict(age=65, gender="female", occupation="retired", annual_income=60000, marital_status="widow",
          is_family_head=True, owns_land=False, has_pucca_house=False, has_lpg=False, is_bpl=True,
          has_govt_pension=False, is_tax_payer=False, owns_vehicle=False, has_business=False),
     ["old_age_pension", "widow_pension"]),
    ("Farmer, 45, owns land",
     dict(age=45, gender="male", occupation="farmer", annual_income=150000, owns_land=True,
          is_tax_payer=False),
     ["pm_kisan"]),
]
for name, profile, must_have in cases:
    got = eligible_ids(profile)
    ok = all(m in got for m in must_have)
    print(("PASS" if ok else "FAIL"), name, "->", got)
print("next question for empty profile:", next_field({}))
