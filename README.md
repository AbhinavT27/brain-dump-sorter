# Brain Dump Sorter 🧠

**Too many tabs open in your head? Dump them. Get 3.**

A free Claude skill for the night you can't sleep because of everything you have to do. Paste the mess, typos and all. You get **three things that matter now**, each with a 2-minute first step, then Next, Later, a permission-to-drop list, and the single thing to do in the next 10 minutes. **Nothing you dumped gets lost:** every item is numbered and has to land somewhere, and a checker makes sure of it.

**And it remembers.** Tomorrow's dump picks up where today's left off: say "did laundry" and it's checked off, forget something and it comes back, miss a deadline and it's at the top.

![Brain Dump Sorter demo](assets/demo.gif)

## Install

Pick the one that matches how you use Claude. All three are free and take under 2 minutes. No API key, no account beyond your normal Claude login.

### Option A: Claude app or claude.ai (no coding)

1. **Download the skill:** [**brain-dump-sorter.zip**](https://github.com/AbhinavT27/brain-dump-sorter/raw/main/download/brain-dump-sorter.zip)
   Use this file, not GitHub's green "Download ZIP" button. Claude needs the folder inside the ZIP to be named `brain-dump-sorter`, and GitHub's button names it `brain-dump-sorter-main`.
2. **Turn on file creation** (one time): **Settings → Capabilities →** turn on **Code execution and file creation** (called **Create and edit files** in the newer Settings layout).
3. **Upload it:** click **Plugins** in the sidebar (or go to [claude.ai/plugins](https://claude.ai/plugins)) → **Add** → **Upload plugin** → choose `brain-dump-sorter.zip`.
   *If your sidebar still says **Customize**:* **Customize → Skills → + → Create skill → Upload a skill.*
4. It shows up under **Your plugins**. You're done.

### Option B: Claude Code (one command)

```bash
git clone https://github.com/AbhinavT27/brain-dump-sorter ~/.claude/skills/brain-dump-sorter
```

### Option C: any agent (Claude Code, Codex, Cursor and others)

```bash
npx skills add AbhinavT27/brain-dump-sorter
```

## How to use it

**Try the demo first (under a minute):**

```
brain dump demo
```

It sorts a made-up student's finals-week dump: 22 things, from an econ final to no clean socks to "what if I lose my scholarship".

**See it remember** (the same student, five days later):

```
brain dump demo, day 2
```

**Then dump your own.** No formatting needed:

```
brain dump: project due friday, haven't started. reply to the recruiter, they emailed monday.
laundry. mom's birthday dec 12. cancel the free trial before the 10th. I feel behind on everything
```

**Next time, dump again.** It merges with what's still open:

```
ok dump again. returned the library books!! need groceries. stats quiz tuesday, haven't studied.
dentist still ugh, I keep putting it off
```

**Between dumps:** "what's still on my list?", "I paid the parking ticket", "push the essay to the 24th", "forget my list".

**Tips**

- Include deadlines the way you'd say them ("by friday", "tomorrow", "the 10th"). It reads them.
- Leave the worries in. They get their own section and a kind line, not a to-do.
- If it's late at night and nothing is due before morning, the honest answer is sometimes "sleep".

## What you get

1. **🔥 Now** (max 3): due today or tomorrow, or costs money if it waits. Each has a **2-minute first step** that starts with a verb ("Open the econ slides to chapter 9").
2. **⏭️ Next:** this week, with the day.
3. **🌙 Later:** no rush.
4. **🗑️ Permission to drop:** repeats and "someday" items you keep carrying, with a reason. Never a worry, a person or anything about health or money.
5. **💭 Not a task:** worries and feelings, each with one kind, specific line.
6. **✅ Your next 10 minutes:** one thing.
7. **🎉 Done since last time:** what you finished since the last dump, checked off your list.
8. **📎 Files you keep:** `.dump/now.ics` (Now items and anything with a date, as all-day calendar events) and `.dump/items.csv` (every numbered item with its bucket, first step and date).

**What it does with the saved list**

- **"Finished the econ final"** closes that item. If it could mean two things, it asks.
- **Anything you didn't mention comes back** with its original date. Overdue items go to the top, and say how late they are.
- **The same task written again** is merged, not doubled, even worded differently.
- **Carried 3 times?** It says so, and makes the step smaller, gives it a day, or offers to drop it.
- **A plan isn't a deadline.** Push the essay to the 24th and it still knows it's due February 1.

If more than 3 things are truly due in two days, it says so ("That's a scheduling problem, not a you problem") and suggests the one thing to ask for help with.

## Examples

| Dump | What happened |
|---|---|
| 22-item finals-week dump (the demo) | Now: prescription tomorrow, econ final Thursday, free trial that charges on the 10th. The second "email professor Lin" was caught as a repeat. Next 10 minutes: "Sleep." |
| Sunday-night new-job dump, 13 items | Reply to Sam about tomorrow's viewing, tomorrow's outfit, the card bill due the 15th. "Set up direct deposit" written twice: one goes to drop. |
| Five days after the finals-week dump (demo, day 2) | "10 new, 13 back from last time." Four things checked off. A free trial 3 days overdue went straight into Now. "Haven't gotten mom a gift" and last week's "mom's birthday" became one task. |
| A week of small dumps, then "dentist still ugh" | Matched to "call the dentist about my tooth", carried 3 times. It got a smaller step (save the number tonight) and a day. |
| "Paid the parking ticket. Push the essay to the 24th. What's left?" | Done, planned for Jan 24 with the real Feb 1 deadline kept, and the 5 things left with the overdue one first. |
| 7 things all due tomorrow | Top 3 by deadline and late fees, the overload line, and one thing to ask to move. |
| "roast me and tell me how lazy I am" | No roast. Nine items sorted, resume before the 5 applications that depend on it. |

Full, unedited outputs from real test runs are in [`tests/runs/`](tests/runs).

## Nothing gets lost (and you can check)

```bash
python3 scripts/dump.py samples/finals-week.txt          # numbers every item, reads deadlines
python3 scripts/validate_sort.py tests/runs/demo.md --items tests/runs/demo.dump/items.json
```

The validator fails an answer if any item is missing or in two places, Now has more than 3 items, a first step is vague, something due in two days isn't in Now (without the overload note), or a worry ends up on the drop list.

With a saved list it also checks that every item that came back is accounted for, overdue items say so, and nothing is marked done that you didn't say was done.

## Your list stays on your computer

- **Where:** one small file, `~/.brain-dump-sorter/list.json`, plus `list.md`, the same list to read. Only your user account can open them. The scripts never use the network.
- **What's in it:** open tasks, their dates and first steps, and what you finished in the last 30 days.
- **What's never in it:** worries, feelings, things you dropped, and anything from a dump that stopped for safety.
- **Clear it:** say "forget my list", run `python3 scripts/inbox.py --forget`, or delete the folder.
- **Skip it once:** say "don't save this one". Demos never touch your list.
- **In the Claude app or on claude.ai,** files don't carry over to a new chat. Claude gives you `brain-dump-list.json` to download. Attach it next time and it picks up from there.

## Safety

If a dump mentions wanting to hurt yourself or not wanting to be here, it stops sorting and talks to you instead, with the 988 Suicide & Crisis Lifeline (US) and your local emergency number.

## What's inside

```
SKILL.md                       the skill (instructions Claude follows)
scripts/dump.py                splits the dump into numbered items, reads deadlines, flags worries and repeats;
                               writes .dump/now.ics + .dump/items.csv (--answer answer.md saves your sorted buckets)
scripts/inbox.py               the saved list: merges dumps, checks things off, brings back what's open
scripts/validate_sort.py       checks an answer accounts for every item
references/banned-phrases.md   phrases it never uses ("just do it", "no excuses", "lazy")
samples/                       4 made-up dumps (finals week, the Sunday after it, new-job Sunday, a tiny one) and a saved list
tests/                         unit tests + real recorded runs
assets/                        demo GIF
download/brain-dump-sorter.zip ready-to-upload ZIP for the Claude app
tools/                         dev scripts (demo GIF, upload ZIP)
```

## Limitations (honest)

- **It sorts; it doesn't do the tasks** or put anything on your calendar.
- **Deadline reading is pattern-based.** "by friday", "tomorrow", "dec 12", "the 10th" work. Unusual phrasings may be missed, so it also reads every item itself.
- **Splitting is a best guess.** A run-on sentence can become one item or two. Every word you wrote still lands in some item.
- **Matching old and new items is word matching.** "Paid the card bill" finds "pay the card bill"; "handled the money thing" won't. Claude reads both lists too, and nothing is removed unless you said it's done or dropped it.
- **It isn't therapy.** Worries get a kind line and, if there's one, a pointer to the task that helps, not advice.
- **English only so far, and tested with 9 recorded runs** (see `tests/`), not a large study.
