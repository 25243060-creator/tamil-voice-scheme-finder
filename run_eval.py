"""Accuracy test for the Tamil Voice Scheme Finder.

What it measures (full pipeline minus the microphone):
  Tanglish sentence  ->  LLM extracts the person's details  ->  rule engine picks schemes
and compares the schemes with the EXPECTED schemes for the true profile of that person.

Run from the project folder (venv active, .env filled):
    python run_eval.py            # all 50 cases (about 3 minutes, free Groq limits)
    python run_eval.py 10         # only the first 10 cases (quick check)
"""
import json
import sys
import time
from pathlib import Path

from app import llm, matcher

CASES = json.loads((Path(__file__).parent / "eval_cases.json").read_text(encoding="utf-8"))
SLEEP = 2.5   # seconds between LLM calls, keeps us under the free-tier rate limit


def same_value(field, truth, got):
    if got is None:
        return False
    if field == "annual_income":
        return abs(float(got) - float(truth)) <= 0.05 * float(truth)
    return got == truth


def eligible_ids(profile):
    return sorted(m["id"] for m in matcher.match_all(profile) if m["status"] == "eligible")


def evaluate(extract, cases, sleep=0.0):
    rows = []
    for c in cases:
        got = extract(c["sentence"])
        if not got:                       # one retry if the LLM call failed
            time.sleep(sleep)
            got = extract(c["sentence"])
        pred = eligible_ids(got)
        exp = eligible_ids(c["profile"])
        fields_ok = {f: same_value(f, v, got.get(f)) for f, v in c["profile"].items()}
        rows.append({"id": c["id"], "type": c["type"], "expected": exp, "predicted": pred,
                     "exact": pred == exp, "fields_ok": fields_ok, "extracted": got})
        print(f"{c['id']:>2} {'OK  ' if pred == exp else 'MISS'} expected={exp} predicted={pred}")
        time.sleep(sleep)
    return rows


def summarize(rows):
    n = len(rows)
    exact = sum(r["exact"] for r in rows)
    tp = sum(len(set(r["expected"]) & set(r["predicted"])) for r in rows)
    fp = sum(len(set(r["predicted"]) - set(r["expected"])) for r in rows)
    fn = sum(len(set(r["expected"]) - set(r["predicted"])) for r in rows)
    precision = tp / (tp + fp) if tp + fp else 1.0
    recall = tp / (tp + fn) if tp + fn else 1.0
    fields = [ok for r in rows for ok in r["fields_ok"].values()]
    return {
        "cases": n,
        "exact_match_cases": exact,
        "exact_match_percent": round(100 * exact / n, 1),
        "scheme_precision_percent": round(100 * precision, 1),
        "scheme_recall_percent": round(100 * recall, 1),
        "field_extraction_percent": round(100 * sum(fields) / len(fields), 1),
        "wrong_schemes_shown": fp,
        "schemes_missed": fn,
    }


def main():
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else len(CASES)
    rows = evaluate(lambda s: llm.extract_profile(s, "all details about the person", {}), CASES[:limit], SLEEP)
    summary = summarize(rows)
    Path("eval_results.json").write_text(json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n===== RESULT =====")
    for k, v in summary.items():
        print(f"{k}: {v}")
    print("\nDetails saved in eval_results.json")


if __name__ == "__main__":
    main()
