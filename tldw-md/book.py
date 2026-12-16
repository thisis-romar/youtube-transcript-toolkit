"""Build a portable reading copy and a relative-asset edition from the same review."""

import base64
import html
import os
import re
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from align import decode, resolve, savecsv, scan_repeats
from source import captions, dump, link, load, parse, require, sha, stamp


def clean(s):
    """Plain strings from metadata and captions must never turn into HTML or links."""
    s = html.escape(" ".join(s.split()), quote=False)
    return re.sub(r"([\\\[\]*_`|~])", r"\\\1", s)


def short(ms):
    t = stamp(ms).split(".")[0]
    return t[3:] if t.startswith("00:") else t


def clock_link(url, ms):
    return f"[{short(ms)}]({url}&t={ms // 1000}s)"


def english(job, m):
    track = job / "source.vtt"
    require(sha(track) == m["track_sha256"], "Source captions changed")
    cues = captions(track.read_text(encoding="utf-8-sig"), m["rolling"])
    rows = {}
    for row in (job / "english.tsv").read_text(encoding="utf-8").splitlines():
        key, text = row.split("\t", 1)
        key = int(key)
        require(
            key not in rows and text.strip() and "-->" not in text,
            "Duplicate or malformed English cue",
        )
        rows[key] = text.strip()
    require(
        set(rows) == set(range(1, len(cues) + 1)), "English and source cue IDs differ"
    )
    return [dict(c, text=rows[c["id"]]) for c in cues]


def at(cues, tick, num, den):
    return [c for c in cues if c["a"] * den <= tick * num * 1000 < c["b"] * den]


def validate(plan, m):
    require(
        all(plan.get(k) for k in ("title", "summary", "notes", "processes")),
        "Complete the editorial plan",
    )
    last = -1
    for group in plan["processes"]:
        require(
            all(group.get(k) for k in ("title", "figure", "lesson", "steps")),
            "Incomplete process",
        )
        require(
            len(group["steps"]) >= 2,
            "Choose at least two distinct checkpoints for a loop",
        )
        for step in group["steps"]:
            t = step["time"]
            require(
                0 <= t < m["duration"] and last < t and step["label"].strip(),
                "Missing label or unordered checkpoint",
            )
            for sec in step.get("lead", []):
                require(
                    0 <= sec < t and sec > last,
                    "Motion samples must precede the checkpoint in order",
                )
                last = sec
            last = t
            if step.get("focus"):
                x, y, r, b = step["focus"]
                require(
                    all(type(n) is int for n in (x, y, r, b))
                    and 0 <= x < r <= m["width"]
                    and 0 <= y < b <= m["height"],
                    "Invalid focus",
                )


def screen(m, step, folder):
    t = step["time"]
    row = resolve(m, t)
    actual, tick, num, den = row
    require(abs(actual - t) < 0.55, "No nearby decoded frame")
    fn = "frames/" + stamp(actual * 1000).replace(":", "-") + ".png"
    require(not (folder / fn).exists(), "Checkpoints resolve to the same frame")
    decode(m, row, step.get("mask", []), folder / fn)
    return row, fn


def read_font(size):
    for name in (
        os.getenv("TLDW_FONT"),
        "DejaVuSans-Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "arialbd.ttf",
    ):
        if name:
            try:
                return ImageFont.truetype(name, size)
            except OSError:
                pass
    return ImageFont.load_default(size=size)


def canvas_size(folder, rows):
    # Fit every selected crop at 1:1 through Full HD. Center smaller views.
    w, h = 848, 0
    for row in rows:
        if row["focus"]:
            x, y, r, b = row["focus"]
            width, height = r - x, b - y
        else:
            with Image.open(folder / row["image_filename"]) as image:
                width, height = image.size
        scale = min(1, 1920 / width, 1080 / height)
        w = max(w, round(width * scale))
        h = max(h, round(height * scale))
    return w, max(270, h)


def loop(folder, rows, number):
    path = folder / f"assets/process-{number:02}.gif"
    panels = []
    durations = []
    W, H = canvas_size(folder, rows)
    for i, r in enumerate(rows, 1):
        for sample in r["lead"] + [r]:
            with Image.open(folder / sample["image_filename"]) as source:
                view = source.convert("RGB")
            if r["focus"]:
                view = view.crop(r["focus"])
            if view.width > W or view.height > H:
                view.thumbnail((W, H), Image.Resampling.LANCZOS)
            frame = Image.new("RGB", (W, H + 56), "#09131f")
            frame.paste(view, ((W - view.width) // 2, (H - view.height) // 2))
            draw = ImageDraw.Draw(frame)
            draw.rectangle((0, H, W, H + 55), fill="#102639")
            for k in range(len(rows)):
                draw.rectangle(
                    (k * W // len(rows), H, (k + 1) * W // len(rows) - 3, H + 3),
                    fill="#59dfba" if k < i else "#35566b",
                )
            draw.text(
                (16, H + 18),
                sample["source_timestamp"][:8],
                fill="#75ecd0",
                font=read_font(18),
            )
            title = r["title"]
            available = W - 222
            size = min(26, round(20 * W / 848))
            while (
                size > 11 and draw.textlength(title, font=read_font(size)) > available
            ):
                size -= 1
            require(
                draw.textlength(title, font=read_font(size)) <= available,
                "Shorten checkpoint label",
            )
            draw.text(
                (126, H + 28), title, anchor="lm", font=read_font(size), fill="white"
            )
            draw.text(
                (W - 16, H + 28),
                f"{i}/{len(rows)}",
                anchor="rm",
                font=read_font(16),
                fill="#bed0e3",
            )
            panels.append(
                frame.quantize(
                    colors=256,
                    method=Image.Quantize.MEDIANCUT,
                    dither=Image.Dither.NONE,
                )
            )
            durations.append((3050 if i == len(rows) else 2100) if sample is r else 270)
    panels[0].save(
        path,
        save_all=True,
        append_images=panels[1:],
        loop=0,
        disposal=2,
        duration=durations,
        optimize=False,
    )
    with Image.open(path) as check:
        require(check.n_frames == len(panels), "GIF lost a checkpoint")
        for k in range(check.n_frames):
            check.seek(k)
            check.load()
    return path.relative_to(folder).as_posix()


PNG_LINK = r" · \[Full PNG\]\((frames/[0-9.-]+\.png)\)"


def reading(m, p, cues, groups, folder):
    url = m["url"]
    count = sum(len(rows) for rows, _ in groups)
    sections = [
        f'<a id="start"></a>\n\n# {clean(p["title"])}',
        f"**TL;DW.md** · {clean(m['author'])} · [{clean(m['title'])}]({url}) · {short(round(m['duration']) * 1000)}",
        clean(p["summary"]),
    ]
    if p.get("takeaways"):
        sections += [
            "## What to take away",
            "\n".join(
                f"- {clock_link(url, int(t * 1000))} **{clean(title)}** — {clean(note)}"
                for t, title, note in p["takeaways"]
            ),
        ]
    if p.get("resources"):
        for _, u in p["resources"]:
            require(
                re.fullmatch(r"https://[a-zA-Z0-9./-]+", u),
                "Use a simple HTTPS resource link",
            )
        sections += [
            " · ".join(f"[{clean(title)}]({u})" for title, u in p["resources"])
        ]
    sections += [
        '<a id="processes"></a>\n\n## Process index',
        f"{len(groups)} animated figures · {count} selected screens · [{len(cues):,} English cues](#transcript)",
        "Each loop steps through selected moments. The clock shows the source time. Select a checkpoint to open the video. Cue numbers link to speech at the selected frames, including brief movement before a hold.",
        "| Start | Process | Screens |\n| --- | --- | ---: |\n"
        + "\n".join(
            f"| {clock_link(url, round(r[0]['seconds'] * 1000))} | [{i:02} · {clean(g['title'])}](#process-{i:02}) | {len(r)} |"
            for i, (g, (r, _)) in enumerate(zip(p["processes"], groups), 1)
        ),
    ]
    refs = []
    for i, (g, (rows, path)) in enumerate(zip(p["processes"], groups), 1):
        tag = f"loop-{i:02}"
        sections.extend(
            [
                f'<a id="process-{i:02}"></a>\n\n## {i:02} · {clean(g["title"])}',
                clean(g["lesson"]),
                f"![{clean(g['title'])}][{tag}]",
                f"**Figure {i:02}.** {clean(g['figure'])}",
            ]
        )
        refs.append((tag, path))
        lines = []
        for r in rows:
            ids = list(
                dict.fromkeys(
                    j for sample in r["lead"] + [r] for j in sample["cue_id"].split()
                )
            )
            links = (
                ", ".join(f"[cue {int(j):04}](#cue-{int(j):04})" for j in ids)
                or "No overlapping cue"
            )
            lines.append(
                f"- {clock_link(url, round(r['seconds'] * 1000))} {clean(r['title'])} · {links} · [Full PNG]({r['image_filename']})"
            )
        sections.append("\n".join(lines))
        notes = [
            f"- {clock_link(url, round(r['seconds'] * 1000))} {clean(r['action'])}"
            for r in rows
            if r["action"] not in (g["lesson"], g["figure"])
        ]
        if notes:
            sections.append(
                "<details>\n<summary>Screen notes</summary>\n\n"
                + "\n".join(notes)
                + "\n\n</details>"
            )
        sections.append("[Index](#processes) · [Transcript](#transcript)")
    sections += [
        '<a id="transcript"></a>\n\n## English transcript',
        clean(p["notes"]),
        f"Caption source · {clean(m['method'])}. Each link opens the preceding whole second. Cue boundaries are shown to the millisecond.",
    ]
    chapters = m.get("chapters") or [{"start_time": 0, "title": "Full recording"}]
    if chapters[0]["start_time"] > 0:
        chapters = [dict(start_time=0, title="Opening")] + chapters
    sections += [
        "\n".join(
            f"- {clock_link(url, int(ch['start_time'] * 1000))} [{clean(ch['title'])}](#chapter-{i:02})"
            for i, ch in enumerate(chapters, 1)
        )
    ]
    k = 0
    for i, ch in enumerate(chapters, 1):
        sections.append(
            f'<a id="chapter-{i:02}"></a>\n\n### {i:02} · {clean(ch["title"])}'
        )
        end = chapters[i]["start_time"] * 1000 if i < len(chapters) else float("inf")
        lines = []
        while k < len(cues) and cues[k]["a"] < end:
            c = cues[k]
            k += 1
            lines.append(
                f'- <a id="cue-{k:04}"></a>**{k:04}** [{stamp(c["a"])}–{stamp(c["b"])}]({url}&t={c["a"] // 1000}s) {clean(c["text"])}'
            )
        sections += [
            "\n".join(lines),
            "[Chapters](#transcript) · [Processes](#processes) · [Top](#start)",
        ]
    common = "\n\n".join(sections) + "\n\n"
    # Keep the portable Markdown self-contained. The ZIP can also open the PNGs.
    portable = re.sub(PNG_LINK, "", common)
    for standalone in [False, True]:
        lines = []
        for tag, path in refs:
            target = (
                "data:image/gif;base64,"
                + base64.b64encode((folder / path).read_bytes()).decode("ascii")
                if standalone
                else path
            )
            lines.append(f"[{tag}]: {target}")
        (folder / ("TL;DW.md" if standalone else "README.md")).write_text(
            (portable if standalone else common) + "\n".join(lines) + "\n",
            encoding="utf-8",
        )


def build(job, out, pdf=False):
    job, out = Path(job).resolve(), Path(out).resolve()
    m, p = load(job / "source.json"), load(job / "plan.json")
    require(
        parse(m["url"])[0] == m["id"] and link(m["id"]) == m["url"],
        "Noncanonical source",
    )
    require(sha(m["video"]) == m["video_sha256"], "Changed source media")
    if m["height"] < 1080:
        print(
            f"Source is {m['width']}×{m['height']}. Check small type at native size before release."
        )
    validate(p, m)
    cues = english(job, m)
    out.mkdir(parents=True, exist_ok=False)
    for name in ("assets", "frames"):
        (out / name).mkdir()
    records, groups = [], []
    for i, g in enumerate(p["processes"], 1):
        rows = []
        for step in g["steps"]:
            lead = []
            for t in step.get("lead", []):
                (t0, pts, n, d), image = screen(m, dict(step, time=t), out)
                require(
                    not records or t0 > records[-1]["seconds"],
                    "Motion before previous checkpoint",
                )
                lead.append(
                    dict(
                        seconds=t0,
                        source_timestamp=stamp(t0 * 1000),
                        source_pts=pts,
                        image_filename=image,
                        cue_id=" ".join(str(c["id"]) for c in at(cues, pts, n, d)),
                    )
                )
            (actual, tick, num, den), fn = screen(m, step, out)
            require(
                not lead or actual > lead[-1]["seconds"],
                "Motion must precede checkpoint",
            )
            require(
                not records or actual > records[-1]["seconds"],
                "Non-increasing decoded PTS",
            )
            hits = at(cues, tick, num, den)
            rec = dict(
                process=i,
                lead=lead,
                chapter=g["title"],
                title=step["label"],
                source_timestamp=stamp(actual * 1000),
                seconds=actual,
                source_pts=tick,
                time_base=m["time_base"],
                image_filename=fn,
                cue_id=" ".join(str(c["id"]) for c in hits),
                cue_time_range=" / ".join(
                    stamp(c["a"]) + " --> " + stamp(c["b"]) for c in hits
                ),
                english_cue=" / ".join(c["text"] for c in hits)
                or "No overlapping caption at this instant.",
                action=step.get("action", g["figure"]),
                selection_reason=step.get("reason", step["label"]),
                masked_regions=step.get("mask", []),
                focus=step.get("focus", []),
                youtube=m["url"] + f"&t={int(actual)}s",
            )
            rows.append(rec)
            records.append(rec)
        groups.append((rows, loop(out, rows, i)))
        print(f"{i:02}  {g['title']}", flush=True)
    savecsv(out / "manifest.csv", list(records[0]), [list(r.values()) for r in records])
    repeats = scan_repeats(out, records)
    savecsv(
        out / "similar.csv",
        [
            "first",
            "later",
            "first time",
            "later time",
            "mean difference",
            "center difference",
            "review",
        ],
        repeats,
    )
    dump(out / "plan.json", p)
    # Compatibility with the existing screenshot renderer. Use the reviewed images.
    dump(
        out / "repo-items.json",
        [
            dict(
                timestamp=r["source_timestamp"],
                section=html.escape(r["chapter"]),
                text=html.escape(r["action"]),
                image_path=r["image_filename"],
            )
            for r in records
        ],
    )
    dump(
        out / "guide.json",
        dict(
            mode="full",
            meta={k: v for k, v in m.items() if k != "video"},
            intro=dict(
                title=p["title"],
                summary=p["summary"],
                notes=p.get("print_notes", p["notes"]),
                chapters=[
                    [rows[0]["seconds"], g["title"]]
                    for g, (rows, _) in zip(p["processes"], groups)
                ],
            ),
            start=stamp(0),
            end=stamp(m["duration"] * 1000),
            source_link=m["url"],
            pages=records,
            cue_count=len(cues),
        ),
    )
    (out / "en.vtt").write_text(
        "WEBVTT\n\n"
        + "".join(
            stamp(c["a"])
            + " --> "
            + stamp(c["b"])
            + "\n"
            + html.escape(c["text"], quote=False)
            + "\n\n"
            for c in cues
        ),
        encoding="utf-8",
    )
    gaps = []
    end = 0
    for c in cues:
        if c["a"] > end:
            gaps.append([stamp(end), stamp(c["a"])])
        end = max(end, c["b"])
    if end < round(m["duration"] * 1000):
        gaps.append([stamp(end), stamp(m["duration"] * 1000)])
    savecsv(out / "caption-gaps.csv", ["start", "end"], gaps)
    reading(m, p, cues, groups, out)
    if pdf:
        from layout import render

        render(out)
    verify(out)
    print(
        out,
        len(groups),
        "loops,",
        len(records),
        "screens,",
        len(cues),
        "cues,",
        len(repeats),
        "similar pairs to review",
    )


def verify(out):
    out = Path(out)
    book = load(out / "guide.json")
    cues = captions((out / "en.vtt").read_text(encoding="utf-8"))
    require(len(cues) == book["cue_count"], "Caption count changed")
    md = (out / "TL;DW.md").read_text(encoding="utf-8")
    relative = (out / "README.md").read_text(encoding="utf-8")
    clean_relative = relative
    if " · [Full PNG](" in relative:
        require(
            re.findall(PNG_LINK, relative)
            == [r["image_filename"] for r in book["pages"]],
            "Incorrect full-resolution links",
        )
        clean_relative = re.sub(PNG_LINK, "", relative)
    require(
        md.split("\n[loop-01]: ")[0] == clean_relative.split("\n[loop-01]: ")[0],
        "Reading copies disagree",
    )
    rendered = set(md.split("\n[loop-01]: ")[0].splitlines())
    for c in cues:
        tag = f"**{c['id']:04}** [{stamp(c['a'])}–{stamp(c['b'])}]({book['meta']['url']}&t={c['a'] // 1000}s) {clean(c['text'])}"
        require(
            f'- <a id="cue-{c["id"]:04}"></a>{tag}' in rendered,
            "Caption text or timing differs in Markdown",
        )
    ids = re.findall(r'<a id="([^"]+)"></a>', md)
    require(
        len(set(ids)) == len(ids)
        and set(re.findall(r"\]\(#([\w-]+)\)", md)) <= set(ids),
        "Broken or duplicate anchor",
    )
    require(
        [x for x in ids if x.startswith("cue-")]
        == [f"cue-{i:04}" for i in range(1, len(cues) + 1)],
        "Missing transcript cues",
    )
    images = re.findall(
        r"^\[loop-(\d+)\]: data:image/gif;base64,([a-zA-Z0-9+/=]+)$", md, re.M
    )
    plan = load(out / "plan.json")
    require(len(images) == len(plan["processes"]), "Wrong GIF count")
    for i, (key, data) in enumerate(images, 1):
        path = f"assets/process-{i:02}.gif"
        require(
            key == f"{i:02}"
            and f"[loop-{key}]: {path}" in relative
            and f"][loop-{key}]" in md,
            "Missing figure",
        )
        require(
            base64.b64decode(data, validate=True) == (out / path).read_bytes(),
            "Embedded asset mismatch",
        )
        with Image.open(out / path) as im:
            require(
                im.n_frames
                == sum(
                    1 + len(st.get("lead", []))
                    for st in plan["processes"][i - 1]["steps"]
                ),
                "Wrong loop length",
            )
            for n in range(im.n_frames):
                im.seek(n)
                im.load()
    require(
        sum(len(g["steps"]) for g in plan["processes"]) == len(book["pages"]),
        "Missing checkpoint",
    )
    previous = -1
    for r in book["pages"]:
        for sample in r["lead"] + [r]:
            require(sample["seconds"] > previous, "Time reversal")
            previous = sample["seconds"]
        num, den = map(int, r["time_base"].split("/"))
        for sample in r["lead"] + [r]:
            active = at(cues, sample["source_pts"], num, den)
            require(
                sample["cue_id"] == " ".join(str(c["id"]) for c in active),
                "Incorrect cue link",
            )
            require(
                (out / sample["image_filename"])
                .resolve()
                .is_relative_to(out.resolve()),
                "External path",
            )
            with Image.open(out / sample["image_filename"]) as im:
                require(
                    im.size == (book["meta"]["width"], book["meta"]["height"]),
                    "Screenshot size differs from source",
                )
                im.verify()


def pack(out, dest):
    """Allowlist only. Keep source media, metadata with signed URLs and raw OCR local."""
    out = Path(out)
    verify(out)
    names = [
        "README.md",
        "repo-items.json",
        "manifest.csv",
        "plan.json",
        "guide.json",
        "caption-gaps.csv",
        "en.vtt",
        "similar.csv",
    ]
    if (out / "guide.pdf").exists():
        names.append("guide.pdf")
    pages = load(out / "guide.json")["pages"]
    names += sorted({f"assets/process-{r['process']:02}.gif" for r in pages})
    images = [s["image_filename"] for r in pages for s in r["lead"] + [r]]
    require(
        all(re.fullmatch(r"frames/[0-9.-]+\.png", item) for item in images),
        "Unexpected frame name",
    )
    names += images
    with zipfile.ZipFile(dest, "x", zipfile.ZIP_DEFLATED) as arc:
        for f in names:
            require(
                not (out / f).is_symlink()
                and (out / f).resolve().is_relative_to(out.resolve()),
                "Unsafe asset",
            )
            arc.write(out / f, "guide/" + f)
    with zipfile.ZipFile(dest) as arc:
        require(arc.testzip() is None, "Invalid archive")
    print(dest, sha(dest))
