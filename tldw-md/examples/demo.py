"""Produce an offline test recording with three UI states and an intentional caption gap."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]


def demo(folder, pdf=False):
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=False)
    font = ImageFont.load_default
    for i, (status, pct) in enumerate(
        [("Ready to import", 0), ("Reading rows", 62), ("12 rows imported", 100)]
    ):
        im = Image.new("RGB", (800, 450), "#f2f4f8")
        d = ImageDraw.Draw(im)
        d.rounded_rectangle(
            (65, 55, 735, 395), radius=18, fill="white", outline="#d5dfe9"
        )
        d.text(
            (107, 100),
            "DATA IMPORT    /    contacts.csv",
            font=font(size=20),
            fill="#217562",
        )
        d.text((107, 157), status, font=font(size=43), fill="#11253d")
        d.rounded_rectangle((107, 248, 691, 263), radius=7, fill="#e1ebef")
        if pct:
            d.rounded_rectangle(
                (107, 248, 107 + int(pct * 5.84), 263), radius=7, fill="#217562"
            )
        d.text((107, 295), f"{pct}% complete", font=font(size=21), fill="#526879")
        im.save(folder / f"{i}.png")
    subprocess.run(
        [
            os.getenv("FFMPEG", "ffmpeg"),
            "-v",
            "error",
            "-framerate",
            "1",
            "-i",
            str(folder / "%d.png"),
            "-r",
            "10",
            "-pix_fmt",
            "yuv420p",
            "-c:v",
            "mpeg4",
            str(folder / "demo.mp4"),
        ],
        check=True,
    )
    (folder / "demo.vtt").write_text(
        "WEBVTT\n\n00:00:00.000 --> 00:00:01.000\nChoose contacts.csv.\n\n00:00:02.000 --> 00:00:03.000\nCheck that all twelve rows arrived.\n",
        encoding="utf-8",
    )

    def run(*args):
        subprocess.run(
            [sys.executable, "-B", ROOT / "tldw.py", *args], cwd=folder, check=True
        )

    run(
        "init",
        "edit",
        "https://youtu.be/DEMO0000001?t=1",
        "demo.mp4",
        "demo.vtt",
        "--title",
        "Import a contact list",
        "--creator",
        "Synthetic example",
    )
    run("scan", "edit", "--scope", "pilot")
    run("scan", "edit", "--scope", "full")
    plan = json.loads((ROOT / "examples/plan.json").read_text())
    (folder / "edit/plan.json").write_text(json.dumps(plan))
    run("build", "edit", "dist", *(["--pdf"] if pdf else []))
    run("verify", "dist")
    run("pack", "dist", "demo.zip")
    return folder / "dist"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination")
    parser.add_argument("--pdf", action="store_true")
    args = parser.parse_args()
    demo(args.destination, args.pdf)
