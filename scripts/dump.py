#!/usr/bin/env python3
"""Split a messy brain dump into numbered items, so nothing you said gets lost.

Usage:
  python3 scripts/dump.py dump.txt [--today 2026-12-08]     # writes .dump/items.json and prints the numbered list
  cat dump.txt | python3 scripts/dump.py -                   # from stdin
  python3 scripts/dump.py --demo                            # a made-up dump; never touches your saved list
  python3 scripts/dump.py --demo2                           # five days later: the same student, with the first list saved
  python3 scripts/dump.py --answer answer.md                # after sorting: save the files and today's list
  python3 scripts/dump.py --keep                            # save without a sorted answer (a 1 or 2 item dump)

Anything still open from earlier dumps is added after today's items (scripts/inbox.py keeps that list), repeats are
merged with it, and lines like "finished the econ final" close the item they're about. --no-memory skips all of that.

For each item it notes: a deadline it can read ("by friday", "tomorrow", "dec 12"), how many days away
that is, whether it's a worry or feeling rather than a task, whether it's a "someday" item, whether it's
vague (no clear action), and whether it repeats an earlier item. Claude does the sorting; the
validator (scripts/validate_sort.py) checks that every item landed somewhere exactly once.

A line like "today: 2026-12-08" at the top of the dump sets the date used for deadlines.
"""
import argparse
import csv
import datetime as _dt
import hashlib
import json
import re
import sys
from datetime import date, timedelta
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True  # keep the skill folder clean
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))  # works under python3 -I too
import inbox  # noqa: E402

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
    AND_VERB = re.compile(r"\s+and\s+(?=(?:call|text|email|do|buy|pay|return|clean|pick up|book|cancel|finish|submit|wash|schedule|reply|send|renew|order"
                          r"|called|texted|emailed|did|bought|paid|returned|cleaned|picked up|booked|cancell?ed|finished|submitted|washed|replied|sent|renewed)\b)", re.I)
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
            nums = [{w for w in x if w.isdigit()} for x in (ta, tb)]
            far = due and prev["due"] and abs((due - date.fromisoformat(prev["due"])).days) > 20
            if (nums[0] and nums[1] and nums[0] != nums[1]) or far:
                continue  # "chapter 3" and "chapter 4", or January's rent and February's, are two things
            if (SequenceMatcher(None, a, b).ratio() >= 0.8 and not (len(small) <= 8 and inbox.distinct(prev["text"], t))) or (len(small) >= 4 and len(small & big) >= 0.85 * len(small)):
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




# ---------- calendar (.ics) export: RFC 5545, stdlib only ----------

def _ics_esc(s):
    return str(s).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r\n", "\n").replace("\n", "\\n")


def _ics_fold(line):
    """Fold lines longer than 75 octets (continuation lines start with one space)."""
    if len(line.encode("utf-8")) <= 75:
        return line
    out, cur, size = [], "", 0
    for ch in line:
        n = len(ch.encode("utf-8"))
        if size + n > (75 if not out else 74):
            out.append(cur)
            cur, size = "", 0
        cur += ch
        size += n
    out.append(cur)
    return "\r\n ".join(out)


def write_ics(path, events, skill, stamp):
    """events: [{summary, start (date or datetime), end?, description?, rrule?}]. stamp: the run's date (DTSTAMP)."""
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:-//AbhinavT27//{skill}//EN", "CALSCALE:GREGORIAN", "METHOD:PUBLISH"]
    for ev in events:
        start = ev["start"]
        key = f"{ev['summary']}|{start.isoformat()}|{ev.get('description', '')}"
        lines += ["BEGIN:VEVENT", f"UID:{hashlib.sha1(key.encode('utf-8')).hexdigest()[:20]}@{skill}", f"DTSTAMP:{stamp:%Y%m%d}T000000Z"]
        if isinstance(start, _dt.datetime):
            end = ev.get("end") or start + timedelta(hours=1)
            lines += [f"DTSTART:{start:%Y%m%dT%H%M%S}", f"DTEND:{end:%Y%m%dT%H%M%S}"]
        else:
            end = ev.get("end") or start + timedelta(days=1)
            lines += [f"DTSTART;VALUE=DATE:{start:%Y%m%d}", f"DTEND;VALUE=DATE:{end:%Y%m%d}"]
        lines.append("SUMMARY:" + _ics_esc(ev["summary"]))
        if ev.get("description"):
            lines.append("DESCRIPTION:" + _ics_esc(ev["description"]))
        if ev.get("rrule"):
            lines.append("RRULE:" + ev["rrule"])
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    Path(path).write_bytes(("\r\n".join(_ics_fold(l) for l in lines) + "\r\n").encode("utf-8"))
    return Path(path)


# ---------- exports: .dump/now.ics and .dump/items.csv ----------

BUCKET_NAMES = {"done": "Done", "now": "Now", "next": "Next", "later": "Later", "drop": "Drop", "not_task": "Not a task"}


def provisional_buckets(res):
    """A first sort by the SKILL.md rules, used until Claude's answer is fed back with --answer.
    Repeats -> Drop, worries -> Not a task, due within 2 days -> Now (max 3, overflow to Next), within 7 -> Next, else Later."""
    out = {}
    urgent = sorted((x for x in res["items"] if x["days_left"] is not None and x["days_left"] <= 2 and not x.get("done")
                     and not x.get("passed") and not x["duplicate_of"] and not x["worry"]), key=lambda x: (x["days_left"], x["id"]))
    now_ids = {x["id"] for x in urgent[:3]}
    for x in res["items"]:
        if x["duplicate_of"] or x.get("passed"):
            b = "drop"
        elif x.get("done"):
            b = "done"
        elif x["worry"]:
            b = "not_task"
        elif x["id"] in now_ids:
            b = "now"
        elif x["days_left"] is not None and x["days_left"] <= 7:
            b = "next"
        else:
            b = "later"
        out[x["id"]] = (b, "")
    return out


def answer_buckets(answer_text):
    """Buckets and first steps from Claude's sorted answer (the same parser the validator uses)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import validate_sort
    out = {}
    for bucket, entries in validate_sort.parse(answer_text).items():
        if bucket not in BUCKET_NAMES:
            continue
        for e in entries:
            m = re.search(r"First step[^:]*:\s*(.+)", e["text"])
            step = m.group(1).strip() if m else ""
            for i in e["ids"]:
                out[i] = (bucket, step)
    return out


def answer_plans(answer_text, res):
    """The day the answer gave a Now or Next item that has no deadline of its own ("- [9] **Charger.** Mon Dec 14.")."""
    import validate_sort
    today, by, out = date.fromisoformat(res["today"]), {x["id"]: x for x in res["items"]}, {}
    for b, es in validate_sort.parse(answer_text).items():
        for e in es if b in ("now", "next", "later") else []:
            xs = [by[i] for i in e["ids"] if i in by]
            if not xs or any(x["due"] and x["due"] >= res["today"] for x in xs) or any(x.get("overdue") for x in xs):
                continue
            line = re.split(r"First step", e["text"])[0]
            # the first day it names is the plan: "Tue Jan 19. (Tomorrow is a holiday)" means Tuesday
            m = re.search(r"\b(?:" + "|".join(MONTHS) + r")[a-z]*\.? \d{1,2}\b|\b(?:tomorrow|today|tonight|this weekend)\b|\b(?:mon|tue|wed|thu|fri|sat|sun)[a-z]*\b(?:,? (?:" + "|".join(MONTHS) + r")[a-z]*\.? \d{1,2})?", line, re.I)
            d, _ = find_due(m.group(0), today) if m else (None, None)
            if d and today <= d <= today + timedelta(days=31):
                out[xs[0]["id"]] = d.isoformat()
    return out


def answer_titles(answer_text):
    """What the answer calls an item, from its bold title."""
    import validate_sort
    out = {}
    for es in validate_sort.parse(answer_text).values():
        for e in es:
            m = re.match(r"\s*\*\*(.+?)\*\*", e["text"])
            if m and e["ids"]:
                out[e["ids"][0]] = m.group(1).strip().rstrip(".")
    return out


def answer_groups(answer_text):
    """Numbers the answer put on one line, like "- [6][13] Gift for mom": the same task worded twice."""
    import validate_sort
    return [e["ids"] for b, es in validate_sort.parse(answer_text).items() if b in ("now", "next", "later") for e in es if len(e["ids"]) > 1]


def write_exports(res, folder, buckets, together=(), plans=None, titles=None):
    """-> (ics path, csv path). Now items and dated items go in the calendar (all-day); every item goes in the CSV."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    today = date.fromisoformat(res["today"])
    rows, events = [], []
    plans, titles = plans or {}, titles or {}
    folded = {i for ids in together for i in ids[1:]}  # the same task on one line gets one calendar event
    group_due = {ids[0]: min((x["due"] for x in res["items"] if x["id"] in ids and x["due"] and x["due"] >= res["today"]), default=None) for ids in together}
    for x in res["items"]:
        b, step = buckets.get(x["id"], ("later", ""))
        due = group_due.get(x["id"]) or x["due"]
        if x.get("passed"):
            due = group_due.get(x["id"])  # the birthday was yesterday; the gift isn't due then
        plan = plans.get(x["id"]) or (x.get("plan") if (x.get("plan") or "") >= res["today"] else None)
        lead = next((ids[0] for ids in together if x["id"] in ids), None)  # two numbers on one line share one date
        shared = group_due.get(lead) or plans.get(lead) if lead else None
        rows.append({"number": x["id"], "item": x["text"], "bucket": BUCKET_NAMES[b], "first_step": step, "date": shared or x["due"] or plan or ""})
        if b in ("drop", "done") or x["duplicate_of"] or x["id"] in folded:
            continue
        x = dict(x, due=due or plan, text=titles.get(x["id"], x["text"]) if x["id"] in group_due else x["text"])
        if b == "now" or x["due"]:
            when = max(date.fromisoformat(x["due"]), today) if x.get("overdue") else date.fromisoformat(x["due"]) if x["due"] else today
            desc = [f"Brain Dump Sorter item [{x['id']}] ({BUCKET_NAMES[b]})"] + ([f"Was due {x['due']}"] if x.get("overdue") else []) + ([f"First step: {step}"] if step else [])
            events.append({"summary": ("Now: " if b == "now" else "") + x["text"], "start": when, "description": "\n".join(desc)})
    ics = write_ics(folder / "now.ics", events, "brain-dump-sorter", today)
    csv_path = folder / "items.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["number", "item", "bucket", "first_step", "date"])
        w.writeheader()
        w.writerows(rows)
    return ics, csv_path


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
    ap.add_argument("--answer", help="your sorted answer (answer.md): rewrite now.ics/items.csv with its buckets and first steps")
    ap.add_argument("--keep", action="store_true", help="save the list without a sorted answer")
    ap.add_argument("--no-memory", action="store_true", help="don't read or save the list this time")
    ap.add_argument("--demo2", action="store_true")
    a = ap.parse_args(argv)
    if a.answer or a.keep:
        try:
            res = json.loads(Path(a.out).read_text(encoding="utf-8"))
            answer = Path(a.answer).read_text(encoding="utf-8") if a.answer else ""
        except FileNotFoundError as e:
            print(f"error: no file at {e.filename} (run dump.py on the dump first)", file=sys.stderr); return 2
        if res.get("crisis"):
            print("error: this dump stopped for safety; nothing to export", file=sys.stderr); return 2
        buckets = provisional_buckets(res)
        buckets.update(answer_buckets(answer))
        together, plans, titles = answer_groups(answer), answer_plans(answer, res), answer_titles(answer)
        ics, csv_path = write_exports(res, Path(a.out).parent, buckets, together, plans, titles)
        print(f"Export: {ics}, {csv_path}" + (f" (buckets and first steps from {a.answer})" if a.answer else ""))
        if res.get("memory") and not a.no_memory:
            try:
                box = inbox.update(res, buckets, inbox.load(), together, plans, titles)
                where = inbox.save(box, date.fromisoformat(res["today"]))
            except (ValueError, OSError) as e:
                print(f"List not saved: {e}", file=sys.stderr); return 2
            copy = Path(a.out).parent / "brain-dump-list.json"
            copy.write_text(Path(where).read_text(encoding="utf-8"), encoding="utf-8")
            print(f"List: {len(box['open'])} open items saved to {where} (copy to take to another chat: {copy})")
        return 0
    try:
        if a.demo2:
            text = (ROOT / "samples" / "finals-week-sunday.txt").read_text(encoding="utf-8")
        elif a.demo or not a.dump:
            text = (ROOT / "samples" / "finals-week.txt").read_text(encoding="utf-8")
        elif a.dump == "-":
            text = sys.stdin.read()
        else:
            text = Path(a.dump).read_text(encoding="utf-8")
        today = read_today(text, a.today)
        res = analyze(text, today)
        res["memory"] = not (a.no_memory or a.demo or a.demo2 or not a.dump)
        if not res["crisis"]:
            box = inbox.load(ROOT / "samples" / "finals-week-list.json") if a.demo2 else inbox.load() if res["memory"] else inbox.empty()
            res = inbox.merge(res, box, today)
            for x in res["items"]:
                x["someday"] = x["someday"] or bool(x.get("from_before") and SOMEDAY.search(x["text"]))
    except FileNotFoundError:
        print(f"error: no file at {a.dump}", file=sys.stderr); return 2
    except (DumpError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
    if res["crisis"]:
        print("STOP: this dump mentions wanting to hurt yourself or not wanting to be here. Don't sort it. "
              "Respond to the person first (see SKILL.md, section 6).")
        return 3
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    back = f": {res['new']} new, {res['carried']} still open from before" if res["carried"] else ""
    print(f"{res['count']} items{back} (today = {res['today']}). Urgent (due within 2 days): {res['urgent'] or 'none'}")
    for x in res["items"]:
        tags = []
        if x.get("from_before"):
            tags.append(f"from before, added {x['added']}")
        if x.get("overdue"):
            tags.append(f"OVERDUE {-x['days_left']}d, was due {x['due']}")
        elif x.get("passed"):
            tags.append(f"date passed {x['due']}: probably over")
        elif x["due"]:
            tags.append(f"due {x['due']} ({x['days_left']}d)")
        elif x["due_phrase"]:
            tags.append(x["due_phrase"])
        for k in ("worry", "someday", "vague"):
            if x[k]:
                tags.append(k)
        if x["duplicate_of"]:
            tags.append(f"repeats [{x['duplicate_of']}]")
        if x.get("plan"):
            tags.append(f"planned for {x['plan']}")
        if x.get("maybe_same"):
            tags.append("maybe the same as " + ", ".join(f"[{i}]" for i in x["maybe_same"]) + "?")
        if x.get("closes"):
            tags.append(f"DONE, closes saved item: \"{x['closes_text']}\"")
        elif x.get("could_close"):
            tags.append("DONE, but it could mean " + " or ".join(f"\"{t}\"" for t in x["could_close"]) + ": ask")
        elif x.get("done"):
            tags.append("DONE")
        if x.get("was"):
            tags.append(f"already on the list since {x['added']} as \"{x['was']}\"")
        if x.get("stuck"):
            tags.append(f"STUCK, carried {x['times']} times")
        print(f"[{x['id']}] {x['text']}" + (f"   <{', '.join(tags)}>" if tags else "") + (f"  last first step: {x['last_step']}" if x.get("last_step") else ""))
    print(f"Saved to {out}")
    ics, csv_path = write_exports(res, out.parent, provisional_buckets(res))
    print(f"Export: {ics}, {csv_path} (first sort by the rules; after you sort, run with --answer answer.md to save your buckets, first steps and list)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
