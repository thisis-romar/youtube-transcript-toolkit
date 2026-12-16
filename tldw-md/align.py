"""Extract points on the original time base and compare non-adjacent screens."""

import csv
import re
import subprocess as sp

import numpy as np
from PIL import Image

from source import FF, require


def resolve(m, t):
    num, den = map(int, m["time_base"].split("/"))
    # Read the actual first frame at/after the requested time. Never invent the clock.
    vf = f"select='gte(t,{max(0, t - 0.000001)})',showinfo"
    p = sp.run(
        [
            FF,
            "-nostdin",
            "-hide_banner",
            "-copyts",
            "-ss",
            str(max(t - 0.6, 0)),
            "-i",
            m["video"],
            "-vf",
            vf,
            "-an",
            "-frames:v",
            "1",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        check=True,
    )
    pts = re.search(rb" n:\s*0 pts:\s*(-?\d+)", p.stderr)
    require(
        pts and f"config in time_base: {num}/{den}".encode() in p.stderr,
        "No accurate frame for " + str(t),
    )
    tick = int(pts[1])
    return [tick * num / den, tick, num, den]


def decode(m, row, boxes, out):
    _, pts, num, den = row[:4]
    bf = []
    for box in boxes:
        x, y, x2, y2 = box
        require(
            all(type(v) is int for v in box)
            and 0 <= x < x2 <= m["width"]
            and 0 <= y < y2 <= m["height"],
            "Invalid redaction rectangle.",
        )
        bf.append(f"drawbox=x={x}:y={y}:w={x2 - x}:h={y2 - y}:color=0x315460:t=fill")
    vf = ",".join([f"select='eq(pts,{pts})'", "showinfo", *bf])
    result = sp.run(
        [
            FF,
            "-hide_banner",
            "-nostdin",
            "-y",
            "-copyts",
            "-ss",
            str(max(pts * num / den - 0.6, 0)),
            "-i",
            m["video"],
            "-an",
            "-vf",
            vf,
            "-frames:v",
            "1",
            "-fps_mode",
            "passthrough",
            out,
        ],
        stderr=sp.PIPE,
        check=True,
    )
    require(
        re.search(rb" n:\s*0 pts:\s*" + str(pts).encode() + rb" ", result.stderr)
        and f"config in time_base: {num}/{den}".encode() in result.stderr,
        "Decoded PTS did not match.",
    )
    with Image.open(out) as im:
        require(im.size == (m["width"], m["height"]), "Native size mismatch.")


def scan_repeats(folder, records):
    mats = []
    out = []
    for r in records:
        with Image.open(folder / r["image_filename"]) as im:
            x = np.asarray(im.convert("L").resize((128, 72)), dtype=np.int16)
        mats.append(x)
    stack = np.stack(mats)
    for i, x in enumerate(stack):
        if not i:
            continue
        diff = np.abs(stack[:i] - x)
        full = diff.mean(axis=(1, 2))
        center = diff[:, 13:60, 28:100].mean(axis=(1, 2))
        for j in set([int(full.argmin()), int(center.argmin())]):
            if full[j] < 1.25 or center[j] < 0.48 and np.std(x[13:60, 28:100]) > 20:
                out.append(
                    [
                        j + 1,
                        i + 1,
                        records[j]["source_timestamp"],
                        records[i]["source_timestamp"],
                        round(full[j], 3),
                        round(center[j], 3),
                        records[i]["title"],
                    ]
                )
    return out


def savecsv(path, header, items):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        for item in items:
            w.writerow(
                [
                    "'" + x
                    if isinstance(x, str)
                    and x.lstrip().startswith(("=", "+", "-", "@"))
                    else x
                    for x in item
                ]
            )
