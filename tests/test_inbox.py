import json, os, re, stat, subprocess, sys, tempfile, unittest
from datetime import date
from pathlib import Path

os.environ["BRAIN_DUMP_HOME"] = tempfile.mkdtemp()  # tests never touch your real list
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import dump  # noqa: E402
import inbox  # noqa: E402
import validate_sort as vs  # noqa: E402

T = date(2026, 12, 8)  # a Tuesday


class Two(unittest.TestCase):
    """Runs the real commands, day after day, in a throwaway folder."""

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.w = Path(self.td.name)
        self.env = dict(os.environ, BRAIN_DUMP_HOME=str(self.w / "home"))

    def tearDown(self):
        self.td.cleanup()

    def cli(self, script, *args, text=None):
        return subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / script), *args], cwd=self.w, env=self.env, input=text, capture_output=True, text=True)

    def sort(self, text, day, answer=None):
        r = self.cli("dump.py", "-", "--today", day, text=text)
        self.assertEqual(r.returncode, 0, r.stderr)
        if answer is None:
            k = self.cli("dump.py", "--keep")
        else:
            (self.w / "a.md").write_text(answer)
            k = self.cli("dump.py", "--answer", "a.md")
        self.assertEqual(k.returncode, 0, k.stderr)
        return json.loads((self.w / ".dump" / "items.json").read_text())

    def list(self):
        return json.loads((self.w / "home" / "list.json").read_text())

    def test_open_items_come_back_and_overdue_is_flagged(self):
        self.sort("pay the card bill by dec 9\nbuy a jacket", "2026-12-08")
        res = self.sort("text sam", "2026-12-11")
        self.assertEqual((res["new"], res["carried"], res["count"]), (1, 2, 3))
        bill = next(x for x in res["items"] if "card" in x["text"])
        self.assertTrue(bill["overdue"])
        self.assertIn(bill["id"], res["urgent"])
        self.assertEqual(bill["added"], "2026-12-08")

    def test_done_line_closes_the_saved_item(self):
        self.sort("pay the card bill by dec 9\nbuy a jacket", "2026-12-08")
        res = self.sort("paid the card bill", "2026-12-11")
        self.assertEqual(res["count"], 2)
        self.assertEqual(res["items"][0]["closes_text"], "pay the card bill by dec 9")
        self.assertEqual([o["text"] for o in self.list()["open"]], ["buy a jacket"])
        self.assertEqual([d["text"] for d in self.list()["done"]], ["pay the card bill by dec 9"])

    def test_done_line_that_could_mean_two_things_closes_neither(self):
        self.sort("email sam about the lease\nemail sam about the couch", "2026-12-08")
        res = self.sort("emailed sam", "2026-12-09")
        self.assertEqual(len(res["items"][0]["could_close"]), 2)
        self.assertEqual(res["carried"], 2)

    def test_repeat_merges_and_takes_the_new_date(self):
        self.sort("email professor lin about the extension by friday", "2026-12-08")
        res = self.sort("still need to email professor lin about the extension by monday", "2026-12-11")
        self.assertEqual((res["count"], res["carried"]), (1, 0))
        self.assertEqual(res["items"][0]["due"], "2026-12-14")
        self.assertEqual(res["items"][0]["added"], "2026-12-08")
        self.assertEqual(len(self.list()["open"]), 1)

    def test_relative_days_are_written_out(self):
        self.sort("pick up prescription tomorrow", "2026-12-08")
        self.assertEqual(self.list()["open"][0]["text"], "pick up prescription Wed Dec 9")

    def test_same_sort_saved_twice_counts_once(self):
        self.sort("buy a jacket", "2026-12-08")
        before = self.list()
        self.cli("dump.py", "--keep")
        self.assertEqual(self.list(), before)
        self.sort("buy a jacket", "2026-12-08")
        self.assertEqual(self.list()["open"][0]["times"], 1)

    def test_third_time_is_stuck(self):
        for d in ("08", "09", "10"):
            self.sort("buy a jacket" if d == "08" else "text sam " + d, f"2026-12-{d}")
        res = self.sort("call the bank", "2026-12-11")
        self.assertTrue(next(x for x in res["items"] if "jacket" in x["text"])["stuck"])

    def test_worries_drops_and_crisis_are_never_saved(self):
        self.sort("what if I fail everything\nlearn guitar someday\npay rent by dec 12",
                  "2026-12-08", "#### 🔥 Now\n1. [3] Rent.\n   First step (2 min): Open the app.\n#### 🗑️ Permission to drop\n- [2] Guitar. No date and no rush right now.\n#### 💭 Not a task\n- [1] That's a heavy one.")
        saved = (self.w / "home" / "list.json").read_text() + (self.w / "home" / "list.md").read_text()
        self.assertIn("pay rent", saved)
        self.assertNotIn("fail", saved)
        self.assertNotIn("guitar", saved)
        before = saved
        r = self.cli("dump.py", "-", "--today", "2026-12-09", text="pay phone bill\nI don't want to be here anymore")
        self.assertEqual(r.returncode, 3)
        self.assertEqual((self.w / "home" / "list.json").read_text() + (self.w / "home" / "list.md").read_text(), before)

    def test_two_numbers_on_one_line_become_one_task(self):
        self.sort("mom's birthday is dec 12 and I have nothing for her", "2026-12-08")
        self.sort("get a gift for mom", "2026-12-09", "#### 🔥 Now\n1. [1][2] Gift for mom.\n   First step (2 min): Open a note.\n")
        box = self.list()["open"]
        self.assertEqual(len(box), 1)
        self.assertEqual((box[0]["due"], box[0]["added"]), ("2026-12-12", "2026-12-08"))

    def test_no_memory_and_demos_leave_no_trace(self):
        self.cli("dump.py", "-", "--no-memory", "--today", "2026-12-08", text="buy a jacket")
        self.cli("dump.py", "--keep")
        for d in ("--demo", "--demo2"):
            self.assertEqual(self.cli("dump.py", d).returncode, 0)
            self.cli("dump.py", "--keep")
        self.assertFalse((self.w / "home").exists())

    def test_item_left_open_if_the_answer_disagrees_it_is_done(self):
        self.sort("fix the sink", "2026-12-08")
        self.sort("fixed the sink", "2026-12-09", "#### ⏭️ Next\n- [1] Sink, still dripping.\n")
        self.assertIn("fix the sink", [o["text"] for o in self.list()["open"]])

    def test_inbox_commands(self):
        self.sort("pay the card bill by dec 9\nbuy a jacket\nlaundry\ncall grandma", "2026-12-08")
        r = self.cli("inbox.py", "--today", "2026-12-10")
        self.assertIn("[1] pay the card bill by dec 9   <1 day overdue", r.stdout)
        r = self.cli("inbox.py", "--done", "1,laundry", "--today", "2026-12-10")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Done in the last 7 days: 2", r.stdout)
        r = self.cli("inbox.py", "--move", "jacket=2026-12-20", "--today", "2026-12-10")
        self.assertIn("planned for Sun Dec 20", r.stdout)
        r = self.cli("inbox.py", "--drop", "99")
        self.assertEqual(r.returncode, 2)
        self.assertIn("Nothing was changed", r.stderr)
        self.assertEqual(len(self.list()["open"]), 2)
        self.assertIn("deleted", self.cli("inbox.py", "--forget").stdout)
        self.assertFalse((self.w / "home").exists())

    def test_a_plan_is_not_a_deadline(self):
        self.sort("write the scholarship essay, due feb 1", "2027-01-11")
        r = self.cli("inbox.py", "--move", "essay=2027-01-24", "--today", "2027-01-15")
        self.assertIn("planned for Sun Jan 24, due Mon Feb 1", r.stdout)
        self.assertIn("after the deadline", self.cli("inbox.py", "--move", "essay=2027-02-10", "--today", "2027-01-15").stdout)
        self.cli("inbox.py", "--move", "essay=2027-01-24", "--today", "2027-01-15")
        res = self.sort("text sam", "2027-01-25")
        e = next(x for x in res["items"] if "essay" in x["text"])
        self.assertFalse(e.get("overdue"))
        self.assertIn(e["id"], res["urgent"])
        self.cli("inbox.py", "--due", "essay=2027-02-08", "--today", "2027-01-25")
        self.assertEqual(next(o for o in self.list()["open"] if "essay" in o["text"])["due"], "2027-02-08")

    def test_day_in_the_answer_is_saved_as_a_plan(self):
        self.sort("find my charger", "2026-12-13", "#### ⏭️ Next\n- [1] **Find the charger.** Mon Dec 14.\n")
        o = self.list()["open"][0]
        self.assertEqual((o["plan"], o["due"]), ("2026-12-14", None))
        self.sort("call the dentist", "2027-01-17", "#### 🔥 Now\n1. [1] **Call the dentist.** Tue Jan 19. (Tomorrow is a holiday.)\n   First step (2 min): Save the number.\n")
        self.assertEqual(next(o for o in self.list()["open"] if "dentist" in o["text"])["plan"], "2027-01-19")
        self.sort("find my charger again", "2026-12-13", "#### ⏭️ Next\n- [1] **Find the charger.** Mon Dec 14.\n")
        self.assertIn(b"DTSTART;VALUE=DATE:20261214", (self.w / ".dump" / "now.ics").read_bytes())

    def test_likely_pair_is_pointed_out_and_merging_keeps_the_better_title(self):
        self.sort("call the dentist about my tooth", "2027-01-11")
        r = self.cli("dump.py", "-", "--today", "2027-01-17", text="dentist still ugh i keep putting it off")
        self.assertIn("maybe the same as [2]?", r.stdout)
        (self.w / "a.md").write_text("#### 🔥 Now\n1. [1][2] **Call the dentist about your tooth.** Tuesday.\n   First step (2 min): Save the number.\n")
        self.cli("dump.py", "--answer", "a.md")
        self.assertEqual([o["text"] for o in self.list()["open"]], ["Call the dentist about your tooth"])
        self.assertEqual((self.w / ".dump" / "now.ics").read_bytes().count(b"BEGIN:VEVENT"), 1)

    def test_import_moves_a_list_and_skips_repeats(self):
        self.sort("buy a jacket\ncall grandma", "2026-12-08")
        copy = self.w / "copy.json"
        copy.write_text((self.w / ".dump" / "brain-dump-list.json").read_text())
        self.cli("inbox.py", "--forget")
        self.sort("buy a jacket", "2026-12-09")
        self.assertIn("Loaded 1", self.cli("inbox.py", "--import", str(copy), "--today", "2026-12-09").stdout)
        self.assertEqual(len(self.list()["open"]), 2)
        copy.write_text('{"open": 5}')
        r = self.cli("inbox.py", "--import", str(copy))
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("Traceback", r.stderr)

    def test_broken_list_is_reported_not_overwritten(self):
        (self.w / "home").mkdir()
        (self.w / "home" / "list.json").write_text("{oops")
        r = self.cli("dump.py", "-", "--today", "2026-12-08", text="buy a jacket")
        self.assertEqual(r.returncode, 2)
        self.assertEqual((self.w / "home" / "list.json").read_text(), "{oops")

    @unittest.skipIf(os.name == "nt", "posix permissions")
    def test_only_you_can_read_it(self):
        self.sort("buy a jacket", "2026-12-08")
        self.assertEqual(stat.S_IMODE((self.w / "home" / "list.json").stat().st_mode), 0o600)


class Matching(unittest.TestCase):
    def test_done_claims(self):
        for t in ["finished chapter 3", "paid the card bill!", "econ quiz ✅", "[x] laundry", "i finally called grandma", "econ final is done, never opening those slides again"]:
            self.assertTrue(inbox.done_claim(t), t)
        for t in ["did i pay rent?", "got a parking ticket", "emailed prof lin, no reply yet", "almost finished the essay", "return the package", "started the parser but it's not done"]:
            self.assertIsNone(inbox.done_claim(t), t)

    def test_same_task(self):
        yes = [("pay rent", "pay the rent"), ("laundry", "laundry, no clean socks"), ("groceries", "buy groceries")]
        no = [("read chapter 3", "read chapter 4"), ("pay card bill", "pay phone bill"), ("email", "email landlord"), ("email prof lin about the grade", "email prof lin about the extension")]
        for a, b in yes:
            self.assertTrue(inbox.same_task(a, b), (a, b))
        for a, b in no:
            self.assertFalse(inbox.same_task(a, b), (a, b))
        self.assertFalse(inbox.same_task("pay rent jan 1", "pay rent feb 1", "2027-01-01", "2027-02-01"))

    def test_numbered_chapters_in_one_dump_are_not_repeats(self):
        res = dump.analyze("read chapter 3\nread chapter 4", T)
        self.assertIsNone(res["items"][1]["duplicate_of"])
        res = dump.analyze("email sam about the lease\nemail sam about the couch\nemial sam about the couch", T)
        self.assertEqual([x["duplicate_of"] for x in res["items"]], [None, None, 2])


class Demo2(unittest.TestCase):
    def setUp(self):
        text = (ROOT / "samples" / "finals-week-sunday.txt").read_text()
        today = dump.read_today(text, None)
        self.res = inbox.merge(dump.analyze(text, today), inbox.load(ROOT / "samples" / "finals-week-list.json"), today)

    def test_story(self):
        self.assertEqual((self.res["new"], self.res["carried"]), (10, 13))
        self.assertEqual(sum(1 for x in self.res["items"] if x.get("closes")), 4)
        trial = next(x for x in self.res["items"] if "free trial" in x["text"])
        self.assertTrue(trial["overdue"])
        self.assertTrue(next(x for x in self.res["items"] if x["text"].startswith("mom's birthday"))["passed"])


class ValidatorWithList(unittest.TestCase):
    RUNS = ["day2", "stuck"]

    def load(self, name):
        return (ROOT / "tests" / "runs" / f"{name}.md").read_text(), json.loads((ROOT / "tests" / "runs" / f"{name}.dump" / "items.json").read_text())

    def failed(self, answer, items):
        return [n for n, ok, _ in vs.run_checks(answer, items) if not ok]

    def test_recorded_runs_pass(self):
        for name in self.RUNS:
            self.assertEqual(self.failed(*self.load(name)), [], name)

    def test_catches_quiet_overdue_and_lost_carryover(self):
        answer, items = self.load("day2")
        quiet = re.sub(r"overdue|was due|past due|\blate\b", "x", answer, flags=re.I)
        self.assertIn("overdue items say they're overdue", self.failed(quiet, items))
        last = items["count"]
        self.assertTrue(any("accounted for" in n for n in self.failed(answer.replace(f"[{last}]", ""), items)))


class SkillFile(unittest.TestCase):
    def test_frontmatter_is_quoted_and_short(self):
        line = next(l for l in (ROOT / "SKILL.md").read_text().split("\n") if l.startswith("description: "))
        self.assertLessEqual(len(json.loads(line[len("description: "):])), 1024)


if __name__ == "__main__":
    unittest.main()
