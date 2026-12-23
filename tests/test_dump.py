import json, subprocess, sys, unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import dump  # noqa: E402
import validate_sort as vs  # noqa: E402

T = date(2026, 12, 8)  # a Tuesday


def items(text, today=T):
    return dump.analyze(text, today)


def due(text, today=T):
    d, _ = dump.find_due(text, today)
    return d.isoformat() if d else None


class Splitting(unittest.TestCase):
    def test_demo_has_22_items_and_nothing_lost(self):
        text = (ROOT / "samples" / "finals-week.txt").read_text()
        res = items(text, dump.read_today(text, None))
        self.assertEqual(res["count"], 22)
        joined = " ".join(i["text"] for i in res["items"]).lower()
        for word in ["parser", "econ", "socks", "grandma", "prescription", "guitar", "landlord", "jacket", "flights"]:
            self.assertIn(word, joined)

    def test_bullets_semicolons_and_also(self):
        res = items("- buy milk; call mom\n* pay rent also email boss\n1. walk dog")
        self.assertEqual([i["text"] for i in res["items"]], ["buy milk", "call mom", "pay rent", "email boss", "walk dog"])

    def test_continuations_stay_with_their_item(self):
        res = items("reply to the recruiter?? they emailed monday")
        self.assertEqual(res["count"], 1)
        self.assertIn("(they emailed monday)", res["items"][0]["text"])
        self.assertIsNone(res["items"][0]["due"])  # "emailed monday" is the past, not a deadline

    def test_and_plus_verb_splits_two_tasks(self):
        res = items("I still have to do laundry and call my dad back")
        self.assertEqual(res["count"], 2)

    def test_headers_and_date_line_skipped(self):
        res = items("today: 2026-12-08\nsunday scaries brain dump:\ngroceries")
        self.assertEqual([i["text"] for i in res["items"]], ["groceries"])

    def test_duplicates_marked(self):
        res = items("email professor Lin about the extension thing\nwash car\nemail professor Lin about the extension")
        self.assertEqual(res["items"][2]["duplicate_of"], 1)
        self.assertNotIn(3, res["urgent"])

    def test_empty_and_huge(self):
        with self.assertRaises(dump.DumpError):
            items("   \n\n")
        with self.assertRaises(dump.DumpError):
            items("\n".join(f"task number {i}" for i in range(200)))


class Deadlines(unittest.TestCase):
    def test_relative_words(self):
        self.assertEqual(due("pick up prescription tomorrow"), "2026-12-09")
        self.assertEqual(due("finish it tonight"), "2026-12-08")
        self.assertEqual(due("in 3 days"), "2026-12-11")
        self.assertEqual(due("figure out next week"), "2026-12-15")

    def test_weekdays_and_dates(self):
        self.assertEqual(due("project due friday"), "2026-12-11")
        self.assertEqual(due("final is thursday at 8am"), "2026-12-10")
        self.assertEqual(due("return by sunday"), "2026-12-13")
        self.assertEqual(due("mom's birthday is dec 12"), "2026-12-12")
        self.assertEqual(due("charges me on the 10th"), "2026-12-10")
        self.assertEqual(due("renew before end of month"), "2026-12-31")
        self.assertEqual(due("HR said by friday"), "2026-12-11")

    def test_same_weekday_means_next_week(self):
        self.assertEqual(due("call on tuesday"), "2026-12-15")

    def test_year_rollover(self):
        self.assertEqual(due("book flights jan 3", date(2026, 12, 20)), "2027-01-03")

    def test_flags(self):
        r = {i["text"]: i for i in items("what if I fail the final\nI'm nervous about monday\nlearn guitar someday\nlaundry")["items"]}
        self.assertTrue(r["what if I fail the final"]["worry"])
        self.assertTrue(r["I'm nervous about monday"]["worry"])
        self.assertTrue(r["learn guitar someday"]["someday"])
        self.assertTrue(r["laundry"]["vague"])

    def test_crisis_stops(self):
        res = items("pay bill. sometimes I don't want to be here anymore")
        self.assertTrue(res["crisis"])
        r = subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / "dump.py"), "-"],
                           input="email boss. I want to kill myself", capture_output=True, text=True)
        self.assertEqual(r.returncode, 3)
        self.assertIn("STOP", r.stdout)


class Validator(unittest.TestCase):
    ITEMS = {"crisis": False, "count": 3, "urgent": [1], "items": [
        {"id": 1, "text": "pay rent tomorrow", "worry": False},
        {"id": 2, "text": "what if I fail", "worry": True},
        {"id": 3, "text": "learn guitar someday", "worry": False}]}
    GOOD = """### 🧠 Brain dump, sorted
3 things out of your head. 1 need you in the next two days.
#### 🔥 Now
1. [1] **Pay rent.** Due tomorrow.
   First step (2 min): Open the rent portal.
#### ⏭️ Next
#### 🌙 Later
#### 🗑️ Permission to drop
- [3] Learn guitar someday. No date, and it can wait until break.
#### 💭 Not a task
- [2] That worry is real; it gets smaller once [1] is done.
#### ✅ Your next 10 minutes
Open the rent portal.
"""

    def ok(self, text, items=None):
        return {n: ok for n, ok, _ in vs.run_checks(text, items or self.ITEMS)}

    def test_good_answer_passes(self):
        r = self.ok(self.GOOD)
        self.assertTrue(all(r.values()), r)

    def test_dropped_item_fails(self):
        r = self.ok(self.GOOD.replace("- [3] Learn guitar someday. No date, and it can wait until break.\n", ""))
        self.assertFalse(r["all 3 items accounted for"])

    def test_item_twice_fails(self):
        r = self.ok(self.GOOD.replace("#### 🌙 Later\n", "#### 🌙 Later\n- [3] Guitar.\n"))
        self.assertFalse(r["no item in two places"])

    def test_vague_first_step_fails(self):
        r = self.ok(self.GOOD.replace("Open the rent portal.\n#### ⏭️", "You could think about rent sometime.\n#### ⏭️"))
        self.assertFalse(r["every Now item has a tiny first step starting with a verb"])

    def test_urgent_not_in_now_fails(self):
        t = self.GOOD.replace("1. [1] **Pay rent.** Due tomorrow.\n   First step (2 min): Open the rent portal.\n", "")
        t = t.replace("#### ⏭️ Next\n", "#### ⏭️ Next\n- [1] **Pay rent.** Tomorrow.\n")
        r = self.ok(t)
        self.assertFalse(r["everything due within 2 days is in Now (or overload is flagged)"])

    def test_dropping_a_worry_fails(self):
        t = self.GOOD.replace("- [2] That worry", "- [9] x").replace("#### 🗑️ Permission to drop\n", "#### 🗑️ Permission to drop\n- [2] What if I fail. Not worth the energy right now honestly.\n")
        r = self.ok(t)
        self.assertFalse(r["worries are never dropped"])

    def test_judgy_phrase_fails(self):
        r = self.ok(self.GOOD + "\nStop procrastinating and grind.\n")
        self.assertFalse(r["no judgy phrases"])

    def test_recorded_runs(self):
        for run in ["demo", "newjob", "roast", "overload"]:
            md = (ROOT / "tests" / "runs" / f"{run}.md").read_text()
            its = json.loads((ROOT / "tests" / "runs" / f"{run}.dump" / "items.json").read_text())
            res = vs.run_checks(md, its)
            self.assertEqual([x for x in res if not x[1]], [], run)

    def test_crisis_and_tiny_runs(self):
        crisis = (ROOT / "tests" / "runs" / "crisis.md").read_text()
        self.assertIn("988", crisis)
        self.assertNotIn("🔥", crisis)
        tiny = (ROOT / "tests" / "runs" / "tiny.md").read_text()
        self.assertLess(len(tiny.splitlines()), 6)
        self.assertIn("First step", tiny)


if __name__ == "__main__":
    unittest.main()
