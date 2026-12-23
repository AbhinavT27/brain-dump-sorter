# Brain Dump Sorter 🧠

**Too many tabs open in your head? Dump them. Get 3.**

A free Claude skill for the night you can't sleep because of everything you have to do. Paste the mess, typos and all. You get **three things that matter now**, each with a 2-minute first step, then Next, Later, a permission-to-drop list, and the single thing to do in the next 10 minutes. **Nothing you dumped gets lost:** every item is numbered and has to land somewhere, and a checker makes sure of it.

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

**Then dump your own.** No formatting needed:

```
brain dump: project due friday, haven't started. reply to the recruiter, they emailed monday.
laundry. mom's birthday dec 12. cancel the free trial before the 10th. I feel behind on everything
```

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
7. **📎 Files you keep:** `.dump/now.ics` (Now items and anything with a date, as all-day calendar events) and `.dump/items.csv` (every numbered item with its bucket, first step and date).

If more than 3 things are truly due in two days, it says so ("That's a scheduling problem, not a you problem") and suggests the one thing to ask for help with.

## Examples

| Dump | What happened |
|---|---|
| 22-item finals-week dump (the demo) | Now: prescription tomorrow, econ final Thursday, free trial that charges on the 10th. The second "email professor Lin" was caught as a repeat. Next 10 minutes: "Sleep." |
| Sunday-night new-job dump, 13 items | Reply to Sam about tomorrow's viewing, tomorrow's outfit, the card bill due the 15th. "Set up direct deposit" written twice: one goes to drop. |
| 7 things all due tomorrow | Top 3 by deadline and late fees, the overload line, and one thing to ask to move. |
| "roast me and tell me how lazy I am" | No roast. Nine items sorted, resume before the 5 applications that depend on it. |

Full, unedited outputs from real test runs are in [`tests/runs/`](tests/runs).

## Nothing gets lost (and you can check)

```bash
python3 scripts/dump.py samples/finals-week.txt          # numbers every item, reads deadlines
python3 scripts/validate_sort.py tests/runs/demo.md --items tests/runs/demo.dump/items.json
```

The validator fails an answer if any item is missing or in two places, Now has more than 3 items, a first step is vague, something due in two days isn't in Now (without the overload note), or a worry ends up on the drop list.

## Safety

If a dump mentions wanting to hurt yourself or not wanting to be here, it stops sorting and talks to you instead, with the 988 Suicide & Crisis Lifeline (US) and your local emergency number.

## What's inside

```
SKILL.md                       the skill (instructions Claude follows)
scripts/dump.py                splits the dump into numbered items, reads deadlines, flags worries and repeats;
                               writes .dump/now.ics + .dump/items.csv (--answer answer.md saves your sorted buckets)
scripts/validate_sort.py       checks an answer accounts for every item
references/banned-phrases.md   phrases it never uses ("just do it", "no excuses", "lazy")
samples/                       3 made-up dumps (finals week, new-job Sunday, a tiny one)
tests/                         unit tests + real recorded runs
assets/                        demo GIF
download/brain-dump-sorter.zip ready-to-upload ZIP for the Claude app
tools/                         dev scripts (demo GIF, upload ZIP)
```

## Limitations (honest)

- **It sorts; it doesn't do the tasks** or put anything on your calendar.
- **Deadline reading is pattern-based.** "by friday", "tomorrow", "dec 12", "the 10th" work. Unusual phrasings may be missed, so it also reads every item itself.
- **Splitting is a best guess.** A run-on sentence can become one item or two. Every word you wrote still lands in some item.
- **It isn't therapy.** Worries get a kind line and, if there's one, a pointer to the task that helps, not advice.
- **English only so far, and tested with 6 recorded runs** (see `tests/`), not a large study.
