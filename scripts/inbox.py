#!/usr/bin/env python3
"""The saved list: what's still open from earlier dumps, so tomorrow's dump builds on today's.

  python3 scripts/inbox.py                          # what's still open, overdue first
  python3 scripts/inbox.py --done 2,3 --drop 4      # by the numbers it last showed, or by name: --done "laundry"
  python3 scripts/inbox.py --move 5=2026-12-20      # a day to do it. A deadline stays the deadline; 5=none clears both
  python3 scripts/inbox.py --due 5=2026-12-20       # the deadline itself moved
  python3 scripts/inbox.py --import list.json       # load a list you saved from another chat or computer
  python3 scripts/inbox.py --forget                 # delete the saved list

One small file on your own computer: ~/.brain-dump-sorter/list.json (plus list.md, the same list to read).
Set BRAIN_DUMP_HOME to keep it somewhere else. Only open tasks and finished tasks are saved. Worries, feelings
and anything you dropped are never written down, and a dump that stops for safety saves nothing.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path

KEEP_DONE_DAYS = 30
STUCK_AFTER = 3  # carried through this many earlier sorts without moving

STOP = set("""a an the my your our for to on in at and of with about i i'm im need needs have has gotta got should must want
still really finally please it its is are was be that this some also just again by before due until from up out so
today tonight tomorrow tmrw tmr weekend week month next morning afternoon evening night asap end day
mon tue tues wed thu thur thurs fri sat sun monday tuesday wednesday thursday friday saturday sunday
jan feb mar apr jun jul aug sep sept oct nov dec january february march april june july august september october november december""".split())
IRREGULAR = {"paid": "pay", "sent": "send", "bought": "buy", "did": "do", "done": "do", "went": "go", "took": "take", "wrote": "write",
             "made": "make", "handed": "hand", "turned": "turn", "replied": "reply", "applied": "apply", "tried": "try"}
DONE_VERBS = ("finished|did|done(?: with)?|paid|submitted|sent(?: in| off)?|emailed|texted|called|booked|bought|cleaned|washed|picked up|dropped off|"
              "returned|cancell?ed|replied(?: to)?|answered|turned in|handed in|took out|went to|wrote|completed|renewed|scheduled|signed(?: up for)?|"
              "ordered|applied(?: to| for)?|fixed|uploaded|printed|packed|mailed|registered(?: for)?|knocked out|crossed off")
DONE_START = re.compile(rf"^(?:(?:ok(?:ay)?|so|i|i've|ive|we|already|finally|just|also|yay|oh)[\s,]+)*(?P<verb>{DONE_VERBS})\b\s*(?P<rest>.*)$", re.I)
DONE_END = re.compile(r"^(?P<rest>.+?)[\s:,\-–(]+(?:is |are |was |all |got )*(?:done|finished|✓|✅|✔️?)(?:[\s.!)]*$|\s*[,(;!].*$)", re.I)
DONE_BOX = re.compile(r"^\s*(?:\[x\]|✓|✅|✔️?)\s*(?P<rest>.+)$", re.I)
NOT_DONE = re.compile(r"\b(?:but|haven'?t|hasn'?t|didn'?t|not yet|isn'?t|aren'?t|no (?:reply|answer|word)|waiting|half|almost|need|part of|some of|never (?:did|got|sent|went|paid|called|finished))\b|\?\s*$", re.I)
PLAIN = {"email", "reply", "study", "write", "schedule", "return", "clean", "finish", "start", "still", "thing", "about", "haven't", "keep", "going", "friday", "today", "class", "submit", "cancel", "order"}
EVENT = re.compile(r"\b(?:exam|final|midterm|quiz|interview|appointment|appt|meeting|party|birthday|flight|viewing|class|lecture|concert|game|wedding|dinner|lunch|brunch|orientation|office hours|date night)\b", re.I)
PREP = re.compile(r"\b(?:book|schedule|resched\w*|cancel|make (?:an |the )?(?:appointment|appt)|sign up|register|buy|send|email|text|call|reply|thank)\b", re.I)


# ---------- where it lives ----------

def home():
    return Path(os.environ.get("BRAIN_DUMP_HOME") or Path.home() / ".brain-dump-sorter")


def empty():
    return {"version": 1, "updated": None, "open": [], "done": []}


def load(path=None):
    p = Path(path) if path else home() / "list.json"
    if not p.exists():
        return empty()
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        opens = [x for x in d["open"] if isinstance(x, dict) and str(x.get("text", "")).strip()]
        out = empty()
        for x in opens:
            due = x.get("due")
            if due:
                dt.date.fromisoformat(due)
            out["open"].append({"uid": str(x.get("uid") or uid(x["text"], "")), "text": " ".join(str(x["text"]).split())[:400], "bucket": x.get("bucket") if x.get("bucket") in ("now", "next", "later") else "later",
                                "due": due or None, "plan": dt.date.fromisoformat(x["plan"]).isoformat() if x.get("plan") else None, "first_step": str(x.get("first_step") or "")[:200], "added": x.get("added") or d.get("updated"),
                                "last_seen": x.get("last_seen") or d.get("updated"), "times": int(x.get("times") or 1), "number": x.get("number")})
        out["done"] = [{"text": str(x["text"])[:400], "done": x["done"], "uid": str(x.get("uid", ""))} for x in d.get("done", []) if isinstance(x, dict) and x.get("text") and x.get("done")]
        out["updated"] = d.get("updated")
        return out
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        raise ValueError(f"the saved list at {p} can't be read ({e.__class__.__name__}). Fix or move that file; nothing was changed")


def save(box, today):
    h = home()
    h.mkdir(parents=True, exist_ok=True)
    cut = (today - dt.timedelta(days=KEEP_DONE_DAYS)).isoformat()
    box["done"] = [x for x in box["done"] if x["done"] >= cut]
    box["updated"] = today.isoformat()
    text = json.dumps(box, indent=1, ensure_ascii=False)
    for name, body in (("list.json", text), ("list.md", as_markdown(box, today))):
        tmp = h / (name + ".tmp")
        tmp.write_text(body, encoding="utf-8")
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(tmp, h / name)
    if Path(".dump").is_dir():  # the copy to download and take to another chat
        Path(".dump/brain-dump-list.json").write_text(text, encoding="utf-8")
    return h / "list.json"


def forget():
    n = 0
    for name in ("list.json", "list.md"):
        p = home() / name
        if p.exists():
            p.unlink()
            n += 1
    try:
        home().rmdir()  # only if nothing else is in there
    except OSError:
        pass
    return n


# ---------- matching ----------

def uid(text, day):
    return hashlib.sha1(f"{day}|{' '.join(text.lower().split())}".encode("utf-8")).hexdigest()[:10]


def stem(w):
    if w in IRREGULAR:
        return IRREGULAR[w]
    for suf in ("ing", "ed", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 4 and not w.endswith("ss"):
            return w[:-len(suf)]
    return w


def tokens(text):
    t = re.sub(r"\([^)]*\)", " ", text.lower()) if len(re.sub(r"\([^)]*\)", "", text).split()) >= 2 else text.lower()
    t = re.sub(r"\b\d{1,2}/\d{1,2}\b|\b\d{1,2}(?:st|nd|rd|th)\b|\b\d{1,2}(?::\d\d)?\s*(?:am|pm)\b", " ", t)
    t = re.sub(r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.? \d{1,2}\b", " ", t)
    return {stem(w.strip("'")) for w in re.findall(r"[a-z0-9][a-z0-9']*", t) if w not in STOP and w.strip("'")}


def distinct(a, b):
    """Each line has a word of its own that isn't a typo of the other's: 'email Sam about the lease' and '... the couch'."""
    ta, tb = tokens(a), tokens(b)
    la, lb = ta - tb, tb - ta
    return bool(la and lb) and max(SequenceMatcher(None, x, y).ratio() for x in la for y in lb) < 0.6


def same_task(a, b, due_a=None, due_b=None):
    """Is this the same task written twice? 'chapter 3' and 'chapter 4' aren't, and neither is next month's rent."""
    if due_a and due_b and abs((dt.date.fromisoformat(due_a) - dt.date.fromisoformat(due_b)).days) > 20:
        return False
    ta, tb = tokens(a), tokens(b)
    na, nb = {x for x in ta if x.isdigit()}, {x for x in tb if x.isdigit()}
    if na and nb and na != nb:
        return False
    if not ta or not tb:
        return False
    small, big = (ta, tb) if len(ta) <= len(tb) else (tb, ta)
    if len(small) >= 2:
        return len(small & big) >= 0.85 * len(small) or (not distinct(a, b) and SequenceMatcher(None, " ".join(sorted(ta)), " ".join(sorted(tb))).ratio() >= 0.9)
    return small <= big and next(iter(small)) not in {"email", "text", "call", "read", "study", "write", "buy", "pay", "go", "do", "work", "project", "homework"}


def done_claim(text):
    """-> (verb, what) when the line says something is finished, else None. 'emailed Sam but no reply' isn't finished."""
    if NOT_DONE.search(text):
        return None
    for rx in (DONE_BOX, DONE_START, DONE_END):
        m = rx.match(text.strip())
        if m and m.group("rest").strip():
            verb = m.groupdict().get("verb") or ""
            return stem(verb.lower().split()[0]) if verb else "", m.group("rest").strip()
    return None


def find_closed(verb, what, opens):
    """The open item a 'finished X' line closes. -> (item or None, [other items it could mean])"""
    w = tokens(what)
    if not w:
        return None, []
    ranked = []
    for o in opens:
        t = tokens(o["text"])
        hit = len(w & t)
        if not hit or hit / len(w) < 0.6:
            continue
        nums_w, nums_t = {x for x in w if x.isdigit()}, {x for x in t if x.isdigit()}
        if nums_w and nums_t and nums_w != nums_t:
            continue
        ranked.append((hit / len(w), 1 if verb and verb != "do" and verb in t else 0, hit / len(w | t), o))
    if not ranked:
        return None, []
    ranked.sort(key=lambda x: x[:3], reverse=True)
    best = ranked[0]
    rivals = [r[3] for r in ranked[1:] if r[:2] == best[:2] and best[2] - r[2] < 0.2]
    return (None, [best[3]] + rivals) if rivals else (best[3], [])


RELATIVE = re.compile(r"\b(?:(?:on|this|next)\s+)?(?:mon|tues?|wed(?:nes)?|thu(?:rs)?|fri|sat(?:ur)?|sun)(?:day)?\b|\btomorrow\b|\btmrw\b|\btmr\b|\btoday\b|\btonight\b|\bthis (?:morning|afternoon|weekend)\b|\bthe weekend\b|\bnext week\b|\bin \d{1,2} days?\b", re.I)


def day_name(iso):
    d = dt.date.fromisoformat(iso)
    return f"{d:%a %b} {d.day}"


def day(o):
    """The day an item is for: the planned day, or the deadline when there's no plan or the deadline comes first."""
    return min((d for d in (o.get("plan"), o.get("due")) if d), default=None)


def settle_dates(text, due):
    """'pick up prescription tomorrow' -> 'pick up prescription Wed Dec 9', so it still makes sense next week."""
    return RELATIVE.sub(day_name(due), text, count=1) if due else text


# ---------- merging a new dump with the list ----------

def merge(res, box, today):
    """Add what's still open to today's numbered items. New items keep their numbers; carried items come after them."""
    left = {o["uid"]: o for o in box["open"]}
    for x in res["items"]:
        if x["worry"] or x["duplicate_of"]:
            continue
        claim = done_claim(x["text"])
        if claim:
            x["done"] = True
            x["due"] = x["due_phrase"] = x["days_left"] = None  # "submitted it friday" isn't a deadline
            x["vague"] = False
            hit, maybe = find_closed(*claim, list(left.values()))
            if hit:
                x["closes"] = hit["uid"]
                x["closes_text"] = hit["text"]
                left.pop(hit["uid"])
            elif maybe:
                x["could_close"] = [m["text"] for m in maybe]
            continue
        hit = next((o for o in left.values() if same_task(x["text"], o["text"], x["due"], o["due"])), None)
        if hit:
            left.pop(hit["uid"])
            x.update(uid=hit["uid"], added=hit["added"], times=prior_times(hit, today), was=hit["text"], plan=hit.get("plan"))
            if not x["due"] and hit["due"]:
                x["due"], x["due_phrase"] = hit["due"], "saved date"
                x["days_left"] = (dt.date.fromisoformat(hit["due"]) - today).days
    n = len(res["items"])
    for o in sorted(left.values(), key=lambda o: (day(o) or "9999", o["added"] or "")):
        n += 1
        res["items"].append({"id": n, "text": o["text"], "due": o["due"], "due_phrase": "saved date" if o["due"] else None,
                             "days_left": (dt.date.fromisoformat(o["due"]) - today).days if o["due"] else None, "plan": o.get("plan"),
                             "worry": False, "someday": False, "vague": False, "duplicate_of": None, "from_before": True,
                             "uid": o["uid"], "added": o["added"], "times": prior_times(o, today), "last_step": o["first_step"]})
    fresh = [x for x in res["items"] if not x.get("from_before") and not x.get("done") and not x["worry"] and not x["duplicate_of"] and not x.get("uid")]
    for x in fresh:  # a shared word isn't proof, so point it out and let Claude decide
        near = [o["id"] for o in res["items"] if o.get("from_before") and {w for w in tokens(x["text"]) & tokens(o["text"]) if len(w) >= 5 and w not in PLAIN}]
        if near:
            x["maybe_same"] = near
    for x in res["items"]:
        if x.get("done") or x["duplicate_of"]:
            continue
        if x["days_left"] is not None and x["days_left"] < 0:
            x["passed" if EVENT.search(x["text"]) and not PREP.search(x["text"]) else "overdue"] = True
        if x.get("times", 0) >= STUCK_AFTER:
            x["stuck"] = True
    res["count"] = len(res["items"])
    res["new"] = sum(1 for x in res["items"] if not x.get("from_before"))
    res["carried"] = res["count"] - res["new"]
    soon = (today + dt.timedelta(days=2)).isoformat()
    res["urgent"] = [x["id"] for x in res["items"] if (x["days_left"] is not None and x["days_left"] <= 2 or (x.get("plan") or "9999") <= soon) and not x["duplicate_of"]
                     and not x.get("done") and not x.get("passed")]
    return res


def prior_times(o, today):
    return o["times"] - 1 if o["last_seen"] == today.isoformat() else o["times"]


def update(res, buckets, box, together=(), plans=None, titles=None):
    """The list after today's sort. Running it twice for the same sort changes nothing.
    together: groups of numbers the answer put on one line ("[6][13] ..."), kept as one task from now on, under the
    answer's own title for them (titles). plans: a day the answer gave an item that has no deadline."""
    plans, titles = plans or {}, titles or {}
    today = res["today"]
    opens = {o["uid"]: o for o in box["open"]}
    done = {d["uid"]: d for d in box["done"]}
    touched = set()
    for x in res["items"]:
        b, step = buckets.get(x["id"], ("later", ""))
        key = x.get("uid") or uid(x["text"], today)
        if x["duplicate_of"]:
            continue
        if b == "done":
            k = x.get("closes") or key
            opens.pop(k, None)
            done[k] = {"text": x.get("closes_text") or x["text"], "done": today, "uid": k}
            continue
        if b in ("drop", "not_task") or x["worry"]:
            opens.pop(key, None)
            continue
        text = settle_dates(x["text"], x["due"]) if x.get("due_phrase") != "saved date" else x["text"]
        opens[key] = {"uid": key, "text": text, "bucket": b, "due": x["due"], "first_step": step or x.get("last_step", ""),
                      "plan": plans.get(x["id"]) or (x.get("plan") if (x.get("plan") or "") >= today else None),
                      "added": x.get("added") or today, "last_seen": today, "times": x.get("times", 0) + 1, "number": x["id"]}
        done.pop(key, None)
        touched.add(key)
    for ids in together:
        keep = [(i, k) for i in ids for k in touched if k in opens and opens[k]["number"] == i]
        if len(keep) < 2:
            continue
        first, rest = opens[keep[0][1]], [opens[k] for _, k in keep[1:]]
        first["text"] = titles.get(keep[0][0]) or max([first] + rest, key=lambda o: len(o["text"]))["text"]
        first["due"] = first["due"] or next((o["due"] for o in rest if o["due"] and o["due"] >= today), None)
        first["added"] = min(o["added"] for o in [first] + rest)
        first["times"] = max(o["times"] for o in [first] + rest)
        for _, k in keep[1:]:
            opens.pop(k)
            touched.discard(k)
    used = {opens[k]["number"] for k in touched}
    nxt = max(used, default=0)
    for k, o in opens.items():
        if k not in touched and (o.get("number") in used or not o.get("number")):
            nxt += 1
            o["number"] = nxt
            used.add(nxt)
    return {"version": 1, "updated": today, "open": list(opens.values()), "done": list(done.values())}


# ---------- reading it ----------

def when(o, today):
    if o.get("plan") and (not o["due"] or o["plan"] < o["due"]):
        return f"planned for {day_name(o['plan'])}" + (f", due {day_name(o['due'])}" if o["due"] else "")
    if not o["due"]:
        return ""
    n = (dt.date.fromisoformat(o["due"]) - today).days
    return f"{-n} day{'s' if n != -1 else ''} overdue" if n < 0 else "due today" if n == 0 else "due tomorrow" if n == 1 else f"due {day_name(o['due'])}"


def ordered(box):
    return sorted(box["open"], key=lambda o: (day(o) or "9999", {"now": 0, "next": 1, "later": 2}[o["bucket"]], o["added"] or ""))


def as_markdown(box, today):
    L = [f"# Still open ({today.isoformat()})", ""]
    for o in ordered(box):
        L.append(f"- [ ] {o['text']}" + (f" ({when(o, today)})" if when(o, today) else ""))
    if not box["open"]:
        L.append("Nothing open.")
    if box["done"]:
        L += ["", "## Done lately", ""] + [f"- [x] {d['text']} ({d['done']})" for d in sorted(box["done"], key=lambda d: d["done"], reverse=True)]
    return "\n".join(L) + "\n"


def show(box, today):
    if not box["open"]:
        return "Nothing open on the saved list."
    L = [f"{len(box['open'])} still open (today = {today.isoformat()}):"]
    for i, o in enumerate(ordered(box), 1):
        o["number"] = i
        bits = [b for b in (when(o, today), f"carried {o['times']} times" if o["times"] >= STUCK_AFTER else "", f"added {o['added']}") if b]
        L.append(f"[{i}] {o['text']}   <{', '.join(bits)}>" + (f"  first step: {o['first_step']}" if o["first_step"] else ""))
    wk = (today - dt.timedelta(days=7)).isoformat()
    n = sum(1 for d in box["done"] if d["done"] >= wk)
    if n:
        L.append(f"Done in the last 7 days: {n}")
    return "\n".join(L)


def pick(box, ref):
    ref = ref.strip()
    if ref.isdigit():
        hits = [o for o in box["open"] if o.get("number") == int(ref)]
    else:
        hits = [o for o in box["open"] if ref.lower() in o["text"].lower()] or [o for o in box["open"] if tokens(ref) and tokens(ref) <= tokens(o["text"])]
    if len(hits) != 1:
        raise ValueError(f"'{ref}' matches {len(hits) or 'no'} open items" + (": " + " / ".join(h["text"] for h in hits[:4]) if hits else "") + ". Nothing was changed")
    return hits[0]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--done", help="numbers or names, separated by commas")
    ap.add_argument("--drop")
    ap.add_argument("--move", action="append", default=[], help="5=2026-12-20")
    ap.add_argument("--due", action="append", default=[], help="5=2026-12-20, when the deadline itself changed")
    ap.add_argument("--import", dest="imp")
    ap.add_argument("--forget", action="store_true")
    ap.add_argument("--today")
    a = ap.parse_args(argv)
    try:
        today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
        if a.forget:
            print("Saved list deleted." if forget() else "There was no saved list.")
            return 0
        if a.imp:
            if not Path(a.imp).exists():
                raise ValueError(f"no file at {a.imp}")
            new, box = load(a.imp), load()
            have = {o["uid"] for o in box["open"]} | {d["uid"] for d in box["done"]}
            add = [o for o in new["open"] if o["uid"] not in have and not any(same_task(o["text"], x["text"], o["due"], x["due"]) for x in box["open"])]
            box["open"] += add
            box["done"] += [d for d in new["done"] if d["uid"] not in have]
            print(f"Loaded {len(add)} open items.")
            print(show(box, today))
            save(box, today)
            return 0
        box = load()
        changes = []  # look everything up before changing anything
        for o in [pick(box, r) for r in (a.done or "").split(",") if r.strip()]:
            changes.append(("done", o, None))
        for o in [pick(box, r) for r in (a.drop or "").split(",") if r.strip()]:
            changes.append(("drop", o, None))
        for what, mvs in (("move", a.move), ("due", a.due)):
            for mv in mvs:
                ref, _, to = mv.rpartition("=")
                changes.append((what, pick(box, ref), None if to.strip().lower() == "none" else dt.date.fromisoformat(to.strip()).isoformat()))
        for what, o, to in changes:
            if what in ("move", "due"):
                if (what == "due" or not to) and o["due"]:  # the old day may be written into the text
                    o["text"] = o["text"].replace(day_name(o["due"]), day_name(to) if to else "").strip()
                if what == "due" or not to:
                    o["due"], o["plan"] = to, None
                else:
                    o["plan"] = to
                o["times"] = 1
                print(f"Moved: {o['text']} ({when(o, today) or 'no date'})" + (" WARNING: that's after the deadline" if what == "move" and to and o["due"] and to > o["due"] else ""))
            elif o in box["open"]:
                box["open"].remove(o)
                if what == "done":
                    box["done"].append({"text": o["text"], "done": today.isoformat(), "uid": o["uid"]})
                print(f"{'Done' if what == 'done' else 'Dropped'}: {o['text']}")
        print(show(box, today))
        if box["open"] or box["done"]:
            save(box, today)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
