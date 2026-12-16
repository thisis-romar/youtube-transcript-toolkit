"""Turn reviewed video checkpoints into one animated Markdown figure per process."""

import argparse
import os

import book
import source


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    subs = cli.add_subparsers(dest="command", required=True)
    p = subs.add_parser("fetch", help="Capture one finished YouTube recording")
    p.add_argument("url")
    p.add_argument("job")
    p.add_argument("--language")
    p.add_argument(
        "--height",
        type=int,
        help="Cap capture height in pixels. Default: highest available.",
    )
    p.add_argument(
        "--whisper-model", help="Path to a cached multilingual faster-whisper model"
    )
    p = subs.add_parser("init", help="Index a local video and VTT")
    for name in ("job", "url", "video", "track"):
        p.add_argument(name)
    p.add_argument("--title", required=True)
    p.add_argument("--creator", required=True)
    p.add_argument("--language", default="en")
    p.add_argument(
        "--rolling", action="store_true", help="YouTube automatic roll-up captions only"
    )
    p = subs.add_parser(
        "scan", help="Find candidate changes and generate contact sheets"
    )
    p.add_argument("job")
    p.add_argument("--scope", choices=["pilot", "full"], default="pilot")
    p.add_argument("--period", type=float, default=0.2)
    p = subs.add_parser("build", help="Render reviewed plan, GIFs and Markdown")
    p.add_argument("job")
    p.add_argument("out")
    p.add_argument("--pdf", action="store_true")
    p = subs.add_parser("verify", help="Verify alignment, anchors and asset integrity")
    p.add_argument("out")
    p = subs.add_parser("pack", help="Pack the relative-asset edition after review")
    p.add_argument("out")
    p.add_argument("zip")
    a = cli.parse_args()
    if a.command == "fetch":
        source.fetch(a)
    elif a.command == "init":
        source.init(
            a.job, a.url, a.video, a.track, a.title, a.creator, a.language, a.rolling
        )
    elif a.command == "scan":
        from screens import scan

        source.require(
            0.04 <= a.period <= 60, "Choose an interval between .04 and 60 seconds"
        )
        os.chdir(a.job)
        meta = source.load("source.json")
        source.require(
            source.sha(meta["video"]) == meta["video_sha256"], "Media has changed"
        )
        scan(meta, a.scope, a.period)
    elif a.command == "build":
        book.build(a.job, a.out, a.pdf)
    elif a.command == "verify":
        book.verify(a.out)
        print("Verified", a.out)
    elif a.command == "pack":
        book.pack(a.out, a.zip)


if __name__ == "__main__":
    main()
