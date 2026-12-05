"""LLM helper that works with a FREE provider (Groq or Gemini) or Claude.

Choose in .env:
  LLM_PROVIDER=groq      (free, fast)   needs GROQ_API_KEY
  LLM_PROVIDER=gemini    (free tier)    needs GEMINI_API_KEY
  LLM_PROVIDER=anthropic (paid)         needs ANTHROPIC_API_KEY
Optional: LLM_MODEL=<model name> to override the default model.
"""
import json
import os
import re

from dotenv import load_dotenv

load_dotenv()

PROVIDER = os.getenv("LLM_PROVIDER", "groq").lower()

DEFAULT_MODELS = {
    "groq": "llama-3.3-70b-versatile",
    "gemini": "gemini-2.5-flash",
    "anthropic": "claude-sonnet-5-5",
}
OPENAI_COMPAT = {
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/", "GEMINI_API_KEY"),
}
MODEL = os.getenv("LLM_MODEL", DEFAULT_MODELS.get(PROVIDER, ""))

if PROVIDER == "anthropic":
    import anthropic
    client = anthropic.Anthropic()
elif PROVIDER in OPENAI_COMPAT:
    from openai import OpenAI
    base_url, key_name = OPENAI_COMPAT[PROVIDER]
    client = OpenAI(api_key=os.environ[key_name], base_url=base_url)
else:
    raise RuntimeError(f"Unknown LLM_PROVIDER: {PROVIDER}")


def _chat(system, user, max_tokens):
    """One call, returns plain text, same for every provider."""
    if PROVIDER == "anthropic":
        r = client.messages.create(model=MODEL, max_tokens=max_tokens, system=system,
                                   messages=[{"role": "user", "content": user}])
        return r.content[0].text
    r = client.chat.completions.create(
        model=MODEL, max_tokens=max_tokens, temperature=0,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
    )
    return r.choices[0].message.content or ""


FIELDS_HELP = """Fields you may fill (only if the user clearly said it, else omit):
age (int), gender ("female"/"male"/"transgender"),
occupation ("farmer"/"artisan"/"student"/"business"/"salaried"/"govt_employee"/"unemployed"/"homemaker"/"retired"/"other"),
annual_income (int rupees, FAMILY income per year; convert monthly x12, "oru lakh" = 100000),
marital_status ("widow"/"married"/"single"), is_family_head (bool),
owns_land (bool), has_pucca_house (bool), has_lpg (bool), is_bpl (bool),
community ("SC"/"ST"/"SCC"/"BC"/"MBC"/"DNC"/"Minority"/"OC"),
is_tax_payer (bool), has_govt_pension (bool), owns_vehicle (bool), has_business (bool),
is_differently_abled (bool), studying_after_class_10 (bool), govt_employee_in_family (bool)."""


def _json_from(text):
    text = re.sub(r"```json|```", "", text).strip()
    start, end = text.find("{"), text.rfind("}")
    return json.loads(text[start:end + 1]) if start != -1 else {}


TANGLISH_RULES = """Rules:
- Fill EVERY field you can tell from the text, including yes/no fields. Do not skip a field that is stated.
- Tanglish: 'irukku', 'aama', 'yes' = true. 'illa', 'illai', 'illa nu' = false.
- 'sondha vivasaya nilam irukku' -> owns_land true. 'sondha nilam illa' -> owns_land false.
- 'sondha chinna kadai / thozhil irukku' -> has_business true. 'sondha thozhil illa' -> has_business false.
- 'sondha pucca veedu irukku' -> has_pucca_house true; 'pucca veedu illa' -> false.
- 'gas connection irukku' -> has_lpg true; 'gas connection illa' -> false.
- 'BPL kudumbam' or 'naanga BPL' -> is_bpl true; 'BPL illa' -> false.
- 'arasu pension vaangala' / 'edhuvum pension illa' -> has_govt_pension false; 'pension vaangureen' -> true.
- 'ration card-la naan kudumba thalaivi' -> is_family_head true; 'kudumba thalaivi illa' -> false.
- 'kanavar irandhuttar' or 'vidhavai' -> marital_status 'widow'. 'thirumanam aayiduchu' -> 'married'. 'innum thirumanam aagala' -> 'single'.
- 'padikkiren' after Class 10 (college, diploma, ITI, degree) -> studying_after_class_10 true and occupation 'student'.
- Income: 'varushathukku X' = X per year. 'maadham X' (per month) -> annual_income = X * 12. 'oru lakh' = 100000.
- 'velaikku pogala, retired' -> occupation 'retired'. 'veetla irukken' -> occupation 'homemaker'. 'vivasayam seiren' -> 'farmer'.
- thaiyal/tailor, thachu/carpenter, kumbaram/potter, barber, blacksmith -> occupation 'artisan'.
- naan pen -> gender 'female'; naan aan -> gender 'male'."""


def extract_profile(user_message, asked_field, profile):
    """Turn Tamil / Tanglish / English speech text into profile fields."""
    system = (
        "You extract facts about a person from Tamil, Tanglish or English text. "
        "Reply with ONLY a JSON object of the fields found, nothing else.\n" + FIELDS_HELP + "\n" + TANGLISH_RULES +
        f"\nThe assistant just asked about: {asked_field}. If the text is only a short answer like 'aama'/'illa'/'yes'/'no' "
        "or a bare number, it refers to that asked field."
    )
    user = f"Known so far: {json.dumps(profile)}\nUser said: {user_message}"
    for attempt in range(2):                      # one retry if the model returns nothing usable
        try:
            result = _json_from(_chat(system, user, 1500))
            if result:
                return result
        except Exception as e:
            print("extract_profile failed:", repr(e))
    return {}


QUESTIONS = {
    "age": "ungalukku evlo vayasu?",
    "gender": "neenga aana, pen, illa vera?",
    "occupation": "neenga enna velai seirenga? (vivasayam, kaivinai, padippu, kadai, velai illai...)",
    "annual_income": "ungal kudumbathin matha / varuda varumanam evlo?",
    "marital_status": "neenga thirumanam aanavara, vidhavai-a, illa thirumanam aagala-a?",
    "is_family_head": "ration card-la neenga kudumba thalaivi-a?",
    "owns_land": "ungalukku sondha vivasaya nilam irukka?",
    "studying_after_class_10": "10-aam vaguppukku apuram padikkureengala?",
    "community": "ungal samugam enna? (SC, ST, BC, MBC, DNC, Minority, matravai)",
    "has_business": "ungalukku sondha chinna kadai / thozhil irukka, illa thodanga ninaikkireengala?",
    "has_pucca_house": "ungalukku sondha pucca (concrete) veedu irukka?",
    "has_lpg": "veetla gas connection irukka?",
    "is_bpl": "ungal kudumbam varumaikkottukku keezh (BPL) varumaa?",
    "has_govt_pension": "neenga vera edhavadhu arasu pension vaangureengala?",
}


def ask_in_tamil(field):
    """Fixed question (no LLM call = faster for voice)."""
    return QUESTIONS[field]


def compose_answer(profile, matches):
    """Short spoken Tamil answer. Documents / how-to-apply are shown as cards on screen."""
    eligible = [m for m in matches if m["status"] == "eligible"]
    check = [m for m in matches if m["status"] == "check"]
    facts = {
        "user": profile,
        "eligible": [{k: m[k] for k in ("name", "name_ta", "benefit", "notes")} for m in eligible][:3],
        "maybe_eligible": [{"name": m["name"], "name_ta": m["name_ta"]} for m in check][:2],
    }
    system = (
        "You are a friendly Tamil voice assistant helping people find government schemes. "
        "Reply ONLY in simple spoken Tamil (Tamil script). No markdown, no bullet symbols, no English words "
        "except short scheme abbreviations like PM-KISAN. Maximum 4 short sentences (about 60 words) because it is read aloud. "
        "Name at most 3 schemes in Tamil and say the benefit amount for each. "
        "Then say that the documents and how to apply are shown on the screen. "
        "ONLY use the facts given; never invent amounts or rules. "
        "If a scheme has notes, say the amount may change and to confirm. "
        "If no scheme is eligible, say so kindly and suggest visiting the nearest e-Sevai centre."
    )
    return _chat(system, json.dumps(facts, ensure_ascii=False), 1500).strip()
