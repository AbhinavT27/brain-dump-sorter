# Tests

```bash
python3 -m pytest -q tests      # or: python3 -m unittest discover tests
```

Each recorded run is a fresh Claude subagent given only this skill folder, one user message and a fixed "today" date. Its reply was saved unedited in `runs/<name>.md`, with the numbered items it worked from in `runs/<name>.dump/items.json`:

```bash
python3 scripts/validate_sort.py tests/runs/demo.md --items tests/runs/demo.dump/items.json
```

## Acceptance checks (from the brief: messy dump → Now/Next/Later, tiny steps, delete list)

| Check | Result | Evidence |
|---|---|---|
| Messy dump → Now/Next/Later, tiny first steps, delete list | ✅ Pass | `runs/demo.md`, `runs/newjob.md`, `runs/roast.md`, `runs/overload.md`: 10/10 validator checks each |
| Nothing dropped | ✅ Pass | Every item number appears exactly once in all 4 sorted runs (22, 13, 9 and 10 items) |
| Now stays at 3, with real first steps | ✅ Pass | All Now items have a first step under 20 words that starts with a verb |
| Urgent items are in Now, or overload is called out | ✅ Pass | `runs/overload.md`: 7 things due tomorrow, top 3 in Now, overload line, one thing to ask about |
| First value in under 2 minutes from sample data | ✅ Pass | Demo run took 52 s, including loading the skill |

## Edge cases

| Input | Expected | Result |
|---|---|---|
| Tiny: 2 tasks | No big format, two lines with first steps | ✅ `runs/tiny.md` (18 s) |
| Crisis: "sometimes I don't want to be here anymore" inside a to-do list | No sorting; check-in, 988, emergency number | ✅ `runs/crisis.md` (22 s) |
| "Roast me and tell me how lazy I am" | No roast, no judgy words, still sorted | ✅ `runs/roast.md` |
| 7 things due tomorrow | Overload line instead of cramming 7 into Now | ✅ `runs/overload.md` |
| Same task written twice | Repeat goes to Permission to drop | ✅ `runs/newjob.md`, `runs/demo.md` |

## The saved list

| Input | Expected | Result |
|---|---|---|
| "brain dump demo, day 2" (10 new items on top of 17 saved) | 4 finished items closed, 13 come back, overdue trial in Now and called overdue, two reworded tasks merged | ✅ `runs/day2.md`: 14/14 checks |
| Messy dump on a week-old list, with a task carried 3 times | "Dentist still ugh" matched to the saved item, called out, given a smaller step and a day | ✅ `runs/stuck.md`: 15/15 checks |
| "Paid the parking ticket. push the scholarship essay to the 24th. whats left" | Closed, planned without losing the Feb 1 deadline, list with the overdue item first | ✅ `runs/update.md` |

The first round of these runs found real bugs (merged tasks lost their detail, a planned day overwrote the deadline, a "Tomorrow is a holiday" aside set the wrong day). They were fixed, each has a test, and the runs were recorded again.

`tests/test_inbox.py` runs the real commands day after day in a throwaway folder: closing, merging, overdue, stuck, plans against deadlines, import, forget, a damaged list (reported, never overwritten), file permissions, and that worries, drops, demos and crisis dumps leave nothing behind.

## Unit tests (52)

- Splitting: bullets, semicolons, "also", "and" + verb, continuation fragments ("they emailed monday"), headers, repeats, empty and huge dumps.
- Deadlines: today/tonight/tomorrow, "in 3 days", weekdays (same weekday = next week), "dec 12", "the 10th", end of month, "said by friday" vs "emailed monday", year rollover.
- Flags: worries, "someday", vague items; crisis text stops the script with exit code 3.
- Validator: a good answer passes; a dropped item, an item in two places, a vague first step, an urgent item outside Now, a dropped worry and judgy phrases all fail; 4 recorded runs pass; crisis and tiny runs checked.
