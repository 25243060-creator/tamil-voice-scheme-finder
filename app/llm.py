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


def extract_profile(user_message, asked_field, profile):
    system = (
        "You extract facts about a person from Tamil, Tanglish or English text. "
        "Reply with ONLY a JSON object of the fields found, nothing else.\n" + FIELDS_HELP +
        f"\nThe assistant just asked about: {asked_field}. A short answer like 'aama'/'illa'/'yes'/'no' "
        "or a bare number refers to that field. 'aama' = true, 'illa' = false."
    )
    user = f"Known so far: {json.dumps(profile)}\nUser said: {user_message}"
    try:
        return _json_from(_chat(system, user, 1000))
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
    return QUESTIONS[field]


def compose_answer(profile, matches):
    eligible = [m for m in matches if m["status"] == "eligible"]
    check = [m for m in matches if m["status"] == "check"]
    facts = {
        "user": profile,
        "eligible": [{k: m[k] for k in ("name", "name_ta", "benefit", "documents", "apply", "notes")} for m in eligible],
        "maybe_eligible_need_to_confirm": [{"name": m["name"], "name_ta": m["name_ta"], "unknown": m["unknown"]} for m in check][:3],
    }
    system = (
        "You are a friendly Tamil voice assistant helping people find government schemes. "
        "Answer in simple spoken Tamil (Tamil script), short sentences, no bullet symbols, no markdown, "
        "maximum 6 sentences because it will be read aloud. Mention at most 3 schemes: name, benefit amount, "
        "2-3 key documents, and where to apply. ONLY use facts given below; never invent amounts or rules. "
        "If a scheme has notes, say the amount may change and to confirm. If none are eligible, say so kindly."
    )
    return _chat(system, json.dumps(facts, ensure_ascii=False), 1500).strip()