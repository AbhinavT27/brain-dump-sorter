#!/usr/bin/env python3
"""Build assets/demo.gif from the real demo runs: finals week (tests/runs/demo.md), then five days later with the
first list saved (tests/runs/day2.md). Needs Pillow."""
import re
import textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
W, H, PAD = 900, 560, 26
BG, INK, HEAD, ACC, MUTED = (246, 244, 250), (34, 32, 40), (70, 52, 120), (36, 120, 88), (120, 116, 128)
SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
f, fb, fh, fs = (ImageFont.truetype(SANS, 16), ImageFont.truetype(BOLD, 16),
                 ImageFont.truetype(BOLD, 24), ImageFont.truetype(SANS, 14))
PILL = "Brain Dump Sorter  |  messy head in, 3 actions out"


def clean(s):
    return re.sub(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]", "", s.replace("**", "")).strip()


def frame(title, lines, foot="Made-up sample dump. Real run of the skill."):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 46], fill=HEAD)
    d.text((PAD, 12), PILL, font=fb, fill=(255, 255, 255))
    d.text((PAD, 60), title, font=fh, fill=HEAD)
    y = 102
    for color, bold, text in lines:
        for i, part in enumerate(textwrap.wrap(clean(text), 88) or [""]):
            if y > H - 50:
                break
            d.text((PAD, y), part, font=fb if bold and i == 0 else f, fill=color)
            y += 21
        y += 4
    d.text((PAD, H - 28), foot, font=fs, fill=MUTED)
    return im


def sec(text, emoji):
    m = re.search(rf"^#+[^\n]*{emoji}[^\n]*\n(.*?)(?=^#+|\Z)", text, re.S | re.M)
    return [l for l in m.group(1).strip().splitlines() if l.strip()] if m else []


def main():
    dump = (ROOT / "samples" / "finals-week.txt").read_text().splitlines()[1:]
    run = (ROOT / "tests" / "runs" / "demo.md").read_text()
    frames, dur = [], []
    frames.append(frame("The dump (11:40pm, can't sleep)", [(INK, False, l) for l in dump])); dur.append(5000)
    now = sec(run, "🔥")
    frames.append(frame("Now: only 3 things, each with a 2-minute first step",
                        [(ACC if "First step" in l else INK, "First step" not in l, l.strip()) for l in now])); dur.append(7000)
    rest = [(HEAD, True, "Next")] + [(INK, False, l[2:]) for l in sec(run, "⏭️")[:5]]
    rest += [(HEAD, True, "Permission to drop")] + [(INK, False, l[2:]) for l in sec(run, "🗑️")]
    frames.append(frame("Everything else has a place", rest)); dur.append(6500)
    ten = sec(run, "✅")
    nt = sec(run, "💭")
    frames.append(frame("22 in. 22 accounted for.", [(INK, False, l[2:]) for l in nt] + [(HEAD, True, "Your next 10 minutes")]
                        + [(ACC, True, l) for l in ten[:1]])); dur.append(6000)
    again = (ROOT / "samples" / "finals-week-sunday.txt").read_text().splitlines()[1:]
    run2 = (ROOT / "tests" / "runs" / "day2.md").read_text()
    head = re.search(r"^\d+ new[^\n]*", run2, re.M).group(0)
    frames.append(frame("Five days later: dump again", [(INK, False, l) for l in again])); dur.append(5000)
    frames.append(frame("It remembers", [(ACC, True, head), (HEAD, True, "Done since last time")] + [(INK, False, l[2:]) for l in sec(run2, "🎉")]
                        + [(HEAD, True, "Now")] + [(INK, True, l.strip()) for l in sec(run2, "🔥") if re.match(r"\s*\d\.", l)])); dur.append(7000)
    out = ROOT / "assets" / "demo.gif"
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=dur, loop=0, optimize=True)
    frames[1].save(ROOT / "assets" / "demo-now-frame.png")
    frames[-1].save(ROOT / "assets" / "demo-remembers-frame.png")
    print(out, out.stat().st_size)


if __name__ == "__main__":
    main()
