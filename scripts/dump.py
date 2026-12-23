#!/usr/bin/env python3
"""Split a messy brain dump into numbered items, so nothing you said gets lost.

Usage:
  python3 scripts/dump.py dump.txt [--today 2026-12-08]     # writes .dump/items.json and prints the numbered list
  cat dump.txt | python3 scripts/dump.py -                   # from stdin
  python3 scripts/dump.py --demo

For each item it notes: a deadline it can read ("by friday", "tomorrow", "dec 12"), how many days away
that is, whether it's a worry or feeling rather than a task, whether it's a "someday" item, whether it's
vague (no clear action), and whether it repeats an earlier item. Claude does the sorting; the
validator (scripts/validate_sort.py) checks that every item landed somewhere exactly once.

A line like "today: 2026-12-08" at the top of the dump sets the date used for deadlines.
"""
import argparse
import json
import re
import sys
from datetime import date, timedelta
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
WORRY = re.compile(r"^(what if|i'?m (so |really |kinda )?(worried|scared|anxious|stressed|nervous|dreading)|i feel|i'?m afraid|why do i|i hate that|ugh|idk if|i keep thinking)\b|\b(worried|anxious|nervous|dreading|panicking|freaking out|overwhelmed)\b", re.I)
SOMEDAY = re.compile(r"\b(someday|eventually|one day|at some point|would be (nice|cool)|maybe (i should|learn|start)|i should really|i've been meaning to|bucket list)\b", re.I)
VERBS = set("""email text call reply send submit pay buy book cancel return finish start write read study review fix clean
wash do make schedule ask tell apply sign renew order pick drop file print text message plan prep practice
update move pack check go get call finish register sort return post upload download install clear empty take
meet find research talk set cook grab bring print respond follow confirm""".split())
CRISIS = re.compile(r"\b(kill myself|end it all|don'?t want to (be here|live)|suicid|self[- ]harm|hurt myself|no reason to live)\b", re.I)


class DumpError(ValueError):
    pass


def split_items(text):
    text = text.replace("\r\n", "\n")
    lines = []
    for raw in text.split("\n"):
        l = raw.strip()
        if not l or re.match(r"^today\s*:", l, re.I) or l.startswith("#") or (l.endswith(":") and len(l.split()) <= 6):
            continue  # blank lines, the date line, and short headers like "sunday scaries brain dump:"
        l = re.sub(r"^([-*•·+]|\d+[.)]|\[ ?\])\s*", "", l)
        lines.append(l)
    items = []
    CONT = re.compile(r"^(they|it|it's|its|he|she|which|that|nobody|this|so|but|because|cause|bc|haven't|hasn't|been|since|due|by)\b|^(tomorrow|tonight|today)$", re.I)
    AND_VERB = re.compile(r"\s+and\s+(?=(?:call|text|email|do|buy|pay|return|clean|pick up|book|cancel|finish|submit|wash|schedule|reply|send|renew|order)\b)", re.I)
    for l in lines:
        parts = re.split(r"\s*;\s*|\s+(?:oh and|and also|also|plus|ALSO)\s+|(?<=[.!?])\s+(?=[A-Za-z])|\s+-\s+(?=[a-z])", l)
        line_items = []
        split_parts = []
        for p in parts:
            p = re.sub(r"^(and|also|oh and|plus)\s+", "", p.strip(" ,.-"), flags=re.I)
            pieces = AND_VERB.split(p)
            if len(pieces) > 1 and len(pieces[0].split()) >= 2:
                split_parts += pieces
            else:
                split_parts.append(p)
        for p in split_parts:
            p = p.strip(" ,.-").strip()
            if len(p) < 3:
                continue
            if line_items and CONT.match(p):
                line_items[-1] = f"{line_items[-1]} ({p})"  # "they emailed monday" belongs to the item before it
            else:
                line_items.append(p)
        items += line_items
    return items


def next_weekday(today, wd):
    delta = (wd - today.weekday()) % 7
    return today + timedelta(days=delta or 7)


def find_due(text, today):
    t = text.lower()
    if re.search(r"\b(tonight|today|asap|right now|this morning|this afternoon)\b", t):
        return today, "today"
    if re.search(r"\btomorrow\b|\btmrw\b|\btmr\b", t):
        return today + timedelta(days=1), "tomorrow"
    m = re.search(r"\bin (\d{1,2}) days?\b", t)
    if m:
        return today + timedelta(days=int(m.group(1))), m.group(0)
    m = re.search(r"\b(" + "|".join(MONTHS) + r")[a-z]*\.? (\d{1,2})(st|nd|rd|th)?\b", t)
    if m:
        mo, d = MONTHS.index(m.group(1)) + 1, int(m.group(2))
        try:
            dt = date(today.year, mo, d)
            if dt < today - timedelta(days=60):
                dt = date(today.year + 1, mo, d)
            return dt, m.group(0)
        except ValueError:
            pass
    m = re.search(r"\bthe (\d{1,2})(st|nd|rd|th)\b", t)
    if m:
        d = int(m.group(1))
        try:
            dt = date(today.year, today.month, d)
            if dt < today:
                dt = date(today.year + (today.month == 12), today.month % 12 + 1, d)
            return dt, m.group(0)
        except ValueError:
            pass
    m = re.search(r"\b(\d{1,2})/(\d{1,2})\b", t)
    if m:
        try:
            dt = date(today.year, int(m.group(1)), int(m.group(2)))
            if dt < today - timedelta(days=60):
                dt = date(today.year + 1, dt.month, dt.day)
            return dt, m.group(0)
        except ValueError:
            pass
    m = re.search(r"\b(?:by |on |this |next |before )?(mon|tues?|wed(?:nes)?|thu(?:rs)?|fri|sat(?:ur)?|sun)(?:day)?\b", t)
    past = re.search(r"\b(emailed|texted|called|said|sent|asked|was|were|did|got|happened|messaged|replied)\b(?:(?!\b(?:by|before|due|until|on or before)\b)[^.;])*?\b(mon|tue|wed|thu|fri|sat|sun)[a-z]*\b", t)
    if m and past and past.start(2) <= m.start(1) <= past.end(2):
        m = None
    if m:
        wd = DAYS.index(m.group(1)[:3])
        dt = next_weekday(today, wd)
        if re.search(r"\bnext (mon|tue|wed|thu|fri|sat|sun)", t):
            dt += timedelta(days=7) if (dt - today).days < 7 else timedelta(0)
        return dt, m.group(0).strip()
    if re.search(r"\bthis weekend\b|\bweekend\b", t):
        return next_weekday(today, 5) if today.weekday() != 5 else today, "this weekend"
    if re.search(r"\bnext week\b", t):
        return today + timedelta(days=7), "next week"
    if re.search(r"\bend of (the )?month\b", t):
        nxt = date(today.year + (today.month == 12), today.month % 12 + 1, 1)
        return nxt - timedelta(days=1), "end of month"
    if re.search(r"\bdue\b|\bdeadline\b", t):
        return None, "due (no date given)"
    return None, None


def first_word_verb(text):
    w = re.findall(r"[a-z']+", text.lower())
    w = [x for x in w if x not in {"i", "need", "to", "have", "gotta", "should", "must", "remember", "dont", "don't", "forget", "need to", "got", "finally", "still"}]
    return bool(w) and w[0] in VERBS


def analyze(text, today):
    if CRISIS.search(text):
        return {"crisis": True, "items": []}
    raw = split_items(text)
    if not raw:
        raise DumpError("nothing to sort: the dump is empty")
    if len(raw) > 150:
        raise DumpError(f"{len(raw)} items is a lot for one pass: split the dump into two")
    items = []
    for i, t in enumerate(raw, 1):
        due, phrase = find_due(t, today)
        dup = None
        for prev in items:
            a, b = re.sub(r"\W+", " ", prev["text"].lower()), re.sub(r"\W+", " ", t.lower())
            ta, tb = set(a.split()), set(b.split())
            small, big = (ta, tb) if len(ta) <= len(tb) else (tb, ta)
            if SequenceMatcher(None, a, b).ratio() >= 0.8 or (len(small) >= 4 and len(small & big) >= 0.85 * len(small)):
                dup = prev["id"]
                break
        items.append({
            "id": i, "text": t,
            "due": due.isoformat() if due else None, "due_phrase": phrase,
            "days_left": (due - today).days if due else None,
            "worry": bool(WORRY.search(t)),
            "someday": bool(SOMEDAY.search(t)),
            "vague": not first_word_verb(t) and not WORRY.search(t),
            "duplicate_of": dup,
        })
    urgent = [x["id"] for x in items if x["days_left"] is not None and x["days_left"] <= 2 and not x["duplicate_of"]]
    return {"crisis": False, "today": today.isoformat(), "count": len(items), "urgent": urgent, "items": items}


def read_today(text, override):
    if override:
        return date.fromisoformat(override)
    m = re.search(r"^today\s*:\s*(\d{4}-\d{2}-\d{2})", text, re.I | re.M)
    return date.fromisoformat(m.group(1)) if m else date.today()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dump", nargs="?")
    ap.add_argument("--today")
    ap.add_argument("--out", default=".dump/items.json")
    ap.add_argument("--demo", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.demo or not a.dump:
            text = (ROOT / "samples" / "finals-week.txt").read_text(encoding="utf-8")
        elif a.dump == "-":
            text = sys.stdin.read()
        else:
            text = Path(a.dump).read_text(encoding="utf-8")
        res = analyze(text, read_today(text, a.today))
    except FileNotFoundError:
        print(f"error: no file at {a.dump}", file=sys.stderr); return 2
    except (DumpError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
    if res["crisis"]:
        print("STOP: this dump mentions wanting to hurt yourself or not wanting to be here. Don't sort it. "
              "Respond to the person first (see SKILL.md, section 5).")
        return 3
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{res['count']} items (today = {res['today']}). Urgent (due within 2 days): {res['urgent'] or 'none'}")
    for x in res["items"]:
        tags = []
        if x["due"]:
            tags.append(f"due {x['due']} ({x['days_left']}d)")
        elif x["due_phrase"]:
            tags.append(x["due_phrase"])
        for k in ("worry", "someday", "vague"):
            if x[k]:
                tags.append(k)
        if x["duplicate_of"]:
            tags.append(f"repeats [{x['duplicate_of']}]")
        print(f"[{x['id']}] {x['text']}" + (f"   <{', '.join(tags)}>" if tags else ""))
    print(f"Saved to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
