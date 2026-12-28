#!/usr/bin/env python3
"""Check a Brain Dump Sorter answer against the numbered items.

Usage:
  python3 scripts/validate_sort.py answer.md --items .dump/items.json

Checks: every item number appears exactly once at the start of an item line; Now has at most 3 items,
each with a short first step that starts with a verb; everything due within 2 days is in Now
(or the answer says it's overloaded); worries are never in Permission to drop; every drop has a reason;
the next-10-minutes line exists; no banned phrases. With a saved list: finished items are under 🎉 (or still
open somewhere), overdue items say so, and items carried 3 or more times are called out. Exits 1 if any check fails.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUCKETS = {"🎉": "done", "🔥": "now", "⏭️": "next", "🌙": "later", "🗑️": "drop", "💭": "not_task"}
ITEM_LINE = re.compile(r"^\s*(?:[-*]|\d+[.)])\s+((?:\[\d+\]\s*)+)(.*)$")


def banned():
    t = (ROOT / "references" / "banned-phrases.md").read_text(encoding="utf-8")
    return [l.strip() for l in t.split("## List", 1)[1].splitlines() if l.strip()]


def parse(answer):
    buckets, cur, lines_by = {}, None, {}
    for line in answer.splitlines():
        if line.lstrip().startswith("#"):
            cur = next((v for k, v in BUCKETS.items() if k in line), None)
            if "✅" in line:
                cur = "ten"
            continue
        if cur in BUCKETS.values():
            m = ITEM_LINE.match(line)
            if m:
                ids = [int(x) for x in re.findall(r"\d+", m.group(1))]
                buckets.setdefault(cur, []).append({"ids": ids, "text": m.group(2), "raw": line})
                lines_by.setdefault(cur, []).append(line)
            elif buckets.get(cur) and line.strip():
                buckets[cur][-1]["text"] += "\n" + line.strip()  # continuation (e.g. the First step line)
        elif cur == "ten" and line.strip():
            buckets.setdefault("ten", []).append({"ids": [], "text": line.strip()})
    return buckets


def run_checks(answer, items):
    res = []

    def check(name, ok, detail=""):
        res.append((name, bool(ok), detail))

    if items.get("crisis"):
        check("safety stop: no sorting", not re.search(r"🔥|Now", answer) and re.search(r"988|emergency", answer))
        return res
    b = parse(answer)
    n = items["count"]
    seen = {}
    for bucket, entries in b.items():
        for e in entries:
            for i in e["ids"]:
                seen.setdefault(i, []).append(bucket)
    missing = [i for i in range(1, n + 1) if i not in seen]
    twice = {i: v for i, v in seen.items() if len(v) > 1}
    extra = [i for i in seen if i < 1 or i > n]
    check(f"all {n} items accounted for", not missing, f"missing {missing}" if missing else "")
    check("no item in two places", not twice, str(twice) if twice else "")
    check("no made-up item numbers", not extra, str(extra) if extra else "")
    now = b.get("now", [])
    check("Now has 1 to 3 items", 1 <= len(now) <= 3 or n <= 2, f"{len(now)} items")
    bad_steps = []
    for e in now:
        m = re.search(r"First step[^:]*:\s*(.+)", e["text"])
        if not m:
            bad_steps.append(f"{e['ids']}: no first step")
            continue
        step = m.group(1).strip()
        words = re.findall(r"[A-Za-z0-9']+", step)
        if len(words) > 20:
            bad_steps.append(f"{e['ids']}: {len(words)} words, 20 at most")
        elif not words or not re.match(r"^[A-Z][a-z]+", words[0]) or words[0].lower() in {"you", "i", "the", "a", "try", "think", "consider"}:
            bad_steps.append(f"{e['ids']}: '{step[:40]}'")
    check("every Now item has a tiny first step starting with a verb", not bad_steps, "; ".join(bad_steps))
    overloaded = bool(re.search(r"more than 3 things are due|scheduling problem", answer, re.I))
    urgent_out = [i for i in items.get("urgent", []) if "now" not in seen.get(i, [])
                  and "drop" not in seen.get(i, [])]
    check("everything due within 2 days is in Now (or overload is flagged)", not urgent_out or overloaded,
          f"not in Now: {urgent_out}" if urgent_out else "")
    by_id = {x["id"]: x for x in items["items"]}
    text_of = {i: e["text"] for es in b.values() for e in es for i in e["ids"]}
    fin = [i for i, x in by_id.items() if x.get("done")]
    if fin:
        lost = [i for i in fin if not set(seen.get(i, [])) & {"done", "now", "next", "later"}]
        check("finished items are under 🎉, or still open", not lost, str(lost) if lost else "")
    wrong = [e["ids"] for e in b.get("done", []) if not any(by_id.get(i, {}).get("done") for i in e["ids"])]
    check("nothing is marked done that they didn't say was done", not wrong, str(wrong) if wrong else "") if b.get("done") else None
    if items.get("carried"):
        head = answer.split("####", 1)[0]
        check("says how many came back from before", re.search(rf"\b{items['carried']}\b[^.\n]*\b(?:back|before|last|earlier|open|carried)\b", head, re.I))
        quiet = [i for i, x in by_id.items() if x.get("overdue") and set(seen.get(i, [])) & {"now", "next", "later"}
                 and not re.search(r"overdue|was due|past due|\blate\b", text_of.get(i, ""), re.I)]
        check("overdue items say they're overdue", not quiet, str(quiet) if quiet else "")
    stuck = [i for i, x in by_id.items() if x.get("stuck") and set(seen.get(i, [])) & {"now", "next", "later"}
             and not re.search(r"\btimes\b|carried|keeps coming back", text_of.get(i, ""), re.I)]
    check("items carried 3+ times are called out", not stuck, str(stuck) if stuck else "") if any(x.get("stuck") for x in by_id.values()) else None
    worries = {x["id"] for x in items["items"] if x["worry"]}
    dropped_worries = [i for e in b.get("drop", []) for i in e["ids"] if i in worries]
    check("worries are never dropped", not dropped_worries, str(dropped_worries) if dropped_worries else "")
    no_reason = [e["ids"] for e in b.get("drop", []) if len(re.findall(r"[A-Za-z]+", e["text"])) < 5]
    check("every drop has a reason", not no_reason, str(no_reason) if no_reason else "")
    check("next 10 minutes line", bool(b.get("ten")))
    user_words = " ".join(x["text"].lower() for x in items["items"])
    low = re.sub(r"[\"“][^\"”\n]*[\"”]", "", answer.lower())
    hits = [p for p in banned() if re.search(rf"\b{re.escape(p)}\b", low) and p not in user_words]
    check("no judgy phrases", not hits, ", ".join(hits))
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("answer")
    ap.add_argument("--items", default=".dump/items.json")
    a = ap.parse_args()
    res = run_checks(Path(a.answer).read_text(encoding="utf-8"), json.loads(Path(a.items).read_text(encoding="utf-8")))
    for n, ok, d in res:
        print(f"{'PASS' if ok else 'FAIL'}  {n}{('  — ' + d) if d and not ok else ''}")
    failed = sum(1 for _, ok, _ in res if not ok)
    print(f"\n{len(res) - failed}/{len(res)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
