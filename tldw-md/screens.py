"""Read original PTS, quantify localized changes, and prepare contact sheets for review."""

import math
import os
import re
import shutil
import subprocess as sp
from fractions import Fraction
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from source import FF, dump, load, require


def scope(m, mode):
    a = m["anchor"] if mode == "pilot" else 0
    return a, min(m["duration"], a + 120) if mode == "pilot" else m["duration"]


def select(m, start, end, period=0.2):
    vf = (
        "scale=960:540:force_original_aspect_ratio=decrease:flags=fast_bilinear,pad=960:540:(ow-iw)/2:(oh-ih)/2,"
        "format=yuv420p,select='gt(scene,0.045)+isnan(prev_selected_t)+gte(t-prev_selected_t,"
        + str(period - 0.000001)
        + ")',showinfo,format=gray"
    )
    cmd = [
        FF,
        "-hide_banner",
        "-nostdin",
        "-copyts",
        "-ss",
        str(start),
        "-to",
        str(end),
        "-i",
        m["video"],
        "-an",
        "-vf",
        vf,
        "-fps_mode",
        "passthrough",
        "-f",
        "rawvideo",
        "-",
    ]
    p = sp.Popen(cmd, stdout=sp.PIPE, stderr=sp.PIPE, bufsize=2**21)
    log = []
    try:
        for line in p.stderr:
            log = (log + [line])[-12:]
            unit = re.search(rb"config in time_base: (\d+)/(\d+)", line)
            if unit:
                num, den = map(int, unit.groups())
            match = re.search(rb" n:\s*(\d+) pts:\s*(-?\d+) pts_time:", line)
            if not match:
                continue
            n, pts = map(int, match.groups())
            raw = p.stdout.read(960 * 540)
            require(len(raw) == 960 * 540, "Short video read.")
            yield (
                pts * num / den,
                pts,
                num,
                den,
                np.frombuffer(raw, dtype=np.uint8).reshape(540, 960),
            )
        require(p.wait() == 0, b"".join(log).decode(errors="replace"))
    finally:
        if p.poll() is None:
            p.terminate()
            p.wait()


def ocr(root, rows, mode):
    # Optional parallel to the original Mac Vision pass. Never send frames to a service.
    if not os.getenv("TLDW_OCR"):
        return 0
    require(shutil.which("tesseract"), "TLDW_OCR requires tesseract on PATH")
    last = set()
    count = 0
    with (root / "ocr.tsv").open("w", encoding="utf-8") as out:
        for i, row in enumerate(rows):
            if row[4] < 350 and i % 25:
                continue
            raw = sp.check_output(
                [
                    "tesseract",
                    root / f"{i}.jpg",
                    "stdout",
                    "-l",
                    os.environ["TLDW_OCR"],
                ],
                text=True,
            )
            words = " ".join(raw.split())
            tokens = set(re.findall(r"[\w./:-]{3,}", words.casefold()))
            row[7] = round(len(tokens ^ last) / max(1, len(tokens | last)), 3)
            row[8] = len(tokens - last)
            last = tokens
            count += 1
            print(row[0], words, sep="\t", file=out)
    return count


def sheet(root, rows, ns, name, cols=6, width=240):
    h = round(width * 9 / 16)
    font = ImageFont.load_default(size=14)
    for k in range(0, len(ns), cols * 9):
        take = ns[k : k + cols * 9]
        im = Image.new(
            "RGB", (cols * width, math.ceil(len(take) / cols) * (h + 20)), "#142635"
        )
        draw = ImageDraw.Draw(im)
        for z, i in enumerate(take):
            x = z % cols * width
            y = z // cols * (h + 20)
            v = rows[i]
            im.paste(Image.open(root / f"{i}.jpg").resize((width, h)), (x, y))
            draw.text(
                (x + 4, y + h + 1),
                f"{v[0]:.3f}s   #{i}   +{v[8]}",
                font=font,
                fill="white",
            )
        im.save(root / f"{name}-{k // (cols * 9):03}.jpg", quality=91)


def scan(m, mode, period=0.2):
    a, b = scope(m, mode)
    root = Path("scan-" + mode)
    root.mkdir(exist_ok=True)
    if (root / "index.json").exists() and (root / "report.json").exists():
        prev = load(root / "report.json")
        require(
            prev["source"] == m["video_sha256"]
            and prev["bounds"] == [a, b]
            and prev["period"] == period
            and prev["ocr_language"] == os.getenv("TLDW_OCR"),
            "Use a fresh job directory.",
        )
        print(prev)
        return
    rows = []
    prev = None
    for t, pts, num, den, arr in select(m, a, b, period):
        require(a - 1e-6 <= t < b + 1e-6, "Presentation time outside requested range.")
        if prev is None:
            pix, tiles, delta = arr.size, 576, 255
        else:
            dif = np.abs(np.subtract(arr, prev, dtype=np.int16))
            mask = (dif > 36).reshape(18, 30, 32, 30).sum(axis=(1, 3))
            pix = int(mask.sum())
            tiles = int((mask > 20).sum())
            delta = round(float(dif.mean()), 3)
        prev = arr
        Image.fromarray(arr).save(root / f"{len(rows)}.jpg", quality=85)
        rows.append([round(t, 6), pts, num, den, pix, tiles, delta, None, 0])
        if len(rows) % 1000 == 0:
            print(mode, len(rows), round(t, 2), flush=True)
    require(len(rows) > 0, "No decoded picture in this range.")
    nocr = ocr(root, rows, mode)
    events = []
    extra = set()
    for i, (_, _, _, _, p, z, d, score, added) in enumerate(rows):
        if (
            p >= 170
            or p >= 80
            and z >= 3
            or d > 0.45
            or score
            and score > 0.32
            and added >= 3
        ):
            if not events or i - events[-1][-1] > 3:
                events.append([])
            events[-1].append(i)
        if score and score > 0.6 and added >= 5:
            extra.add(i)
    ns = {0, len(rows) - 1} | extra
    for ev in events:
        first = ev[0]
        for i in ev[1:]:
            if i - first >= 8 or (
                rows[i][4] > max(16000, rows[i - 1][4] * 1.8) and i - first > 1
            ):
                ns.add(i - 1)
                first = i
        ns.add(min(len(rows) - 1, ev[-1] + 1))
    sheet(root, rows, sorted(ns), "changes")
    if mode == "pilot":
        sheet(root, rows, list(range(len(rows))), "scrub", 8, 198)
    fps = Fraction(m["fps"]) if m["fps"] != "0/0" else 0
    tol = period + 0.01 + (1 / float(fps) if fps else 0.08)
    times = [a] + [r[0] for r in rows] + [b]
    gaps = [
        [x, y, "Scan gap", "Check the source across this interval."]
        for x, y in zip(times, times[1:])
        if y - x > tol
    ]
    report = dict(
        period=period,
        ocr_language=os.getenv("TLDW_OCR"),
        source=m["video_sha256"],
        bounds=[a, b],
        candidates=len(rows),
        review=len(ns),
        ocr=nocr,
        gaps=gaps,
    )
    dump(root / "index.json", rows)
    dump(root / "report.json", report)
    print(report)
