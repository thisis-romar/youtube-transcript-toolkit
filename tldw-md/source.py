"""A single public video only. Input strings never become shell programs."""

import hashlib
import html
import json
import os
import re
import shutil
import subprocess as sp
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

HERE = Path(__file__).resolve().parent
FF = os.environ.get("FFMPEG", "ffmpeg")
PROBE = os.environ.get("FFPROBE", "ffprobe")
YT = os.environ.get("YT_DLP", "yt-dlp")


def require(cond, why):
    if not cond:
        raise ValueError(why)


def dump(path, value):
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    tmp.replace(path)


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def stamp(ms):
    h, x = divmod(round(ms), 3600000)
    m, x = divmod(x, 60000)
    s, f = divmod(x, 1000)
    return f"{h:02}:{m:02}:{s:02}.{f:03}"


def millis(s):
    nums = s.replace(",", ".").split(":")
    return round(sum(float(v) * 60**i for i, v in enumerate(reversed(nums))) * 1000)


def parse(url):
    u = urlsplit(url.strip())
    require(
        u.scheme in ("https", "http")
        and u.username is None
        and u.password is None
        and u.port is None,
        "Supply a public YouTube URL.",
    )
    q = parse_qs(u.query)
    route = u.path.rstrip("/")
    if u.hostname in ("youtu.be", "www.youtu.be"):
        video = route[1:]
    elif u.hostname in (
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com",
        "music.youtube.com",
        "youtube-nocookie.com",
        "www.youtube-nocookie.com",
    ):
        if route == "/watch" and len(q.get("v", [])) == 1:
            video = q["v"][0]
        else:
            match = re.fullmatch(r"/(?:shorts|live|embed)/([\w-]{11})", route, re.ASCII)
            require(match, "Choose one finished YouTube video.")
            video = match.group(1)
    else:
        raise ValueError("Unrecognized YouTube host.")
    require(re.fullmatch("[A-Za-z0-9_-]{11}", video), "Invalid YouTube video ID.")
    raw = (q.get("t") or q.get("start") or parse_qs(u.fragment).get("t") or ["0"])[
        0
    ].lower()
    mt = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)(?:s)?)?", raw)
    require(mt and raw, "Unsupported source time. Use seconds or 1h2m3s.")
    a, b, c = (int(x or 0) for x in mt.groups())
    return video, a * 3600 + b * 60 + c


def link(vid):
    return "https://www.youtube.com/watch?v=" + vid


def vtt(text):
    out = []
    for b in re.split(r"\n\n+", text.replace("\r", "").strip()):
        lines = b.splitlines()
        if not lines or lines[0].startswith(
            ("NOTE", "STYLE", "REGION", "WEBVTT", "\ufeffWEBVTT")
        ):
            continue
        k = next((k for k, ln in enumerate(lines[:2]) if "-->" in ln), None)
        if k is None:
            continue
        a, rest = lines[k].split("-->", 1)
        start = millis(a.strip())
        end = millis(rest.split()[0])
        words = "\n".join(lines[k + 1 :])
        if not words.strip():
            continue
        require(
            start < end and (not out or start >= out[-1]["a"]), f"Invalid cue at {a}"
        )
        out.append(
            dict(id=len(out) + 1, a=start, b=end, timing=lines[k], text=words, block=b)
        )
    return out


def captions(text, rolling=False):
    """Keep authored cues verbatim in time. For YouTube roll-up, emit newly spoken lines once."""
    result = []
    last = ""
    for c in vtt(text):
        lines = [
            html.unescape(re.sub(r"<[^>]*>", "", s)).strip()
            for s in c["text"].splitlines()
        ]
        lines = [s for s in lines if s]
        if rolling:
            if len(lines) > 1 and lines[0] == last:
                lines = lines[1:]
            if c["b"] - c["a"] < 25 and " ".join(lines) == last:
                continue
        if not lines:
            continue
        last = lines[-1]
        result.append(
            dict(
                id=len(result) + 1,
                a=c["a"],
                b=c["b"],
                text=" ".join(lines).replace("\t", " "),
            )
        )
    require(result, "No usable cues")
    return result


def probe(video):
    video = Path(video).resolve(strict=True)
    info = json.loads(
        sp.check_output(
            [
                PROBE,
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=width,height,time_base,duration,start_time,avg_frame_rate:format=duration",
                "-of",
                "json",
                video,
            ]
        )
    )
    st = info["streams"][0]
    require(
        abs(float(st.get("start_time") or 0)) < 0.2,
        "Use a zero-origin source for alignment.",
    )
    return dict(
        duration=float(st.get("duration") or info["format"]["duration"]),
        video=str(video),
        fps=st["avg_frame_rate"],
        width=st["width"],
        height=st["height"],
        time_base=st["time_base"],
        video_sha256=sha(video),
    )


def init(
    folder,
    url,
    video,
    track,
    title,
    creator,
    language,
    rolling=False,
    method=None,
    chapters=(),
):
    vid, anchor = parse(url)
    m = probe(video)
    require(anchor < m["duration"], "Pilot anchor outside video")
    cues = captions(Path(track).read_text(encoding="utf-8-sig"), rolling)
    require(cues[-1]["a"] < 1000 * m["duration"], "Track overruns video. Check source.")
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    require(not any(folder.iterdir()), "Index into a new empty folder")
    shutil.copyfile(track, folder / "source.vtt")
    m.update(
        id=vid,
        url=link(vid),
        anchor=anchor,
        title=title,
        author=creator,
        language=language,
        method=method
        or ("YouTube automatic captions" if rolling else "supplied WebVTT"),
        rolling=rolling,
        track_sha256=sha(track),
        chapters=list(chapters),
    )
    dump(folder / "source.json", m)
    dump(folder / "cues.json", cues)
    (folder / "text.tsv").write_text(
        "".join(
            f"{c['id']}\t{stamp(c['a'])} --> {stamp(c['b'])}\t{c['text']}\n"
            for c in cues
        ),
        encoding="utf-8",
    )
    if language.split("-")[0] == "en":
        (folder / "english.tsv").write_text(
            "".join(f"{c['id']}\t{c['text']}\n" for c in cues), encoding="utf-8"
        )
    dump(
        folder / "plan.json",
        dict(title=title, summary="", notes="", takeaways=[], processes=[]),
    )
    print(folder, len(cues), "cues indexed")


def fetch(args):
    vid, anchor = parse(args.url)
    folder = Path(args.job).resolve()
    folder.mkdir(exist_ok=True, parents=True)
    require(not any(folder.iterdir()), "Use an empty job directory")
    raw = folder / "raw"
    raw.mkdir()

    def yt(*params):
        cmd = [
            YT,
            "--ignore-config",
            "--no-playlist",
            "--no-cache-dir",
            "--no-progress",
            "--abort-on-unavailable-fragments",
        ]
        if shutil.which("node"):
            cmd += ["--js-runtimes", "node"]
        sp.run([*cmd, *params], cwd=raw, check=True)

    yt("--skip-download", "--write-info-json", "-o", "info.%(ext)s", link(vid))
    meta = load(raw / "info.info.json")
    require(
        meta["id"] == vid
        and meta.get("live_status") not in ("is_live", "is_upcoming", "post_live"),
        "Use one finished recording",
    )
    base = ("--load-info-json", "info.info.json")
    original = next(
        (
            f.get("language")
            for f in meta["formats"]
            if f.get("language") and "original" in (f.get("format_note") or "").lower()
        ),
        None,
    )
    language = args.language or original or meta.get("language")
    require(
        language, "Source language unknown. Set --language to the source language code."
    )
    require(
        re.fullmatch("[A-Za-z]{2,3}(-[A-Za-z0-9]+)*", language),
        "Invalid source language",
    )
    lang = language.split("-")[0]
    regular = meta.get("subtitles", {})
    sub = next(
        (key for key in (language, lang) if key in regular),
        next((key for key in sorted(regular) if key.split("-")[0] == lang), None),
    )
    auto = next(
        (
            key
            for key in (lang + "-orig", language, lang)
            if key in meta.get("automatic_captions", {})
        ),
        None,
    )
    rolling = False
    if sub or auto and not args.whisper_model:
        rolling = not sub
        key = sub or auto
        yt(
            *base,
            "--skip-download",
            "--write-auto-subs" if rolling else "--write-subs",
            "--sub-langs",
            key,
            "--sub-format",
            "vtt/best",
            "--convert-subs",
            "vtt",
            "-o",
            "track.%(ext)s",
        )
        track = raw / ("track." + key + ".vtt")
        method = "YouTube automatic captions" if rolling else "YouTube subtitle track"
    else:
        require(
            args.whisper_model,
            "No matching caption track. Provide --whisper-model with a local multilingual faster-whisper model, or use init with a VTT.",
        )
        yt(
            *base,
            "-f",
            f"bestaudio[language^={lang}]/bestaudio/best",
            "-o",
            "voice.%(ext)s",
        )
        (audio,) = raw.glob("voice.*")
        result = json.loads(
            sp.check_output(
                [
                    sys.executable,
                    HERE / "whisper_local.py",
                    args.whisper_model,
                    audio,
                    lang,
                ]
            )
        )
        track = raw / "asr.vtt"
        track.write_text(
            "WEBVTT\n\n"
            + "".join(
                f"{stamp(a)} --> {stamp(b)}\n{text}\n\n"
                for a, b, text, _ in result["segments"]
                if b > a
            ),
            encoding="utf-8",
        )
        method = "local multilingual faster-whisper"
    require(args.height is None or args.height > 0, "Height cap must be positive.")
    cap = f"[height<={args.height}]" if args.height is not None else ""
    yt(
        *base,
        "-f",
        f"best*[vcodec!=none]{cap}",
        "--format-sort-force",
        "-S",
        "res,vcodec:vp9,proto:https,br",
        "-o",
        "picture.%(ext)s",
    )
    (video,) = raw.glob("picture.*")
    init(
        folder / "edit",
        args.url,
        video,
        track,
        meta["title"],
        meta.get("channel", ""),
        language,
        rolling,
        method,
        meta.get("chapters") or [],
    )
