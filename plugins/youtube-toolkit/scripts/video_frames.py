#!/usr/bin/env python3
"""Download a YouTube video and extract frames at exact timestamps.

Method (validated against the current YouTube gating):
  1. Use yt-dlp and the shared access layer to download the highest-resolution
     available video. At the same resolution, prefer VP9 and direct HTTPS.
     Use a recent FFmpeg build with the source codec's decoder.
  2. Extract one frame per timestamp from the LOCAL file (ffmpeg never touches
     the network here, so it never segfaults).

Usage:
    python3 video_frames.py <url> --timestamps 0,6:00,32:30 --out-dir DIR [options]

Options:
    --timestamps LIST   Comma list of SS | MM:SS | HH:MM:SS marks (required).
    --out-dir DIR       Where frames land (default: ./frames).
    --height N          Optional height cap in pixels. Default: highest available.
    --keep-video        Keep the downloaded file (default: delete after extract).
    --proxy / --cookies / --no-check-certs   Access overrides (see ytdlp_access).

Prints, one per line: `<timestamp_seconds>\t<frame_path>` for each captured frame.
Exit codes: 0 ok | 3 no video formats (blocked IP) | 4 yt-dlp/ffmpeg missing | 5 network/other
"""
import argparse, os, shutil, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ytdlp_access as access  # noqa: E402


def ffmpeg_exe() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        print("ffmpeg not found (install ffmpeg or `pip install imageio-ffmpeg`)", file=sys.stderr)
        sys.exit(4)


def parse_ts(s: str) -> int:
    parts = [int(p) for p in s.strip().split(":")]
    if len(parts) == 1:
        return parts[0]
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    if len(parts) == 3:
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    raise ValueError(f"bad timestamp: {s}")


def download(url, out_dir, height, proxy, cookies, ncc) -> str:
    access.require_ytdlp()
    tmpl = os.path.abspath(os.path.join(out_dir, "source-%(id)s-%(format_id)s.%(ext)s"))
    cap = f"[height<={height}]" if height is not None else ""
    cmd = access.ytdlp_cli() + [
        "--ignore-config", "-f", f"best*[vcodec!=none]{cap}",
        "--format-sort-force", "-S", "res,vcodec:vp9,proto:https,br",
        "--abort-on-unavailable-fragments", "--no-playlist",
        "--print", "after_move:filepath", "--no-simulate", "-o", tmpl,
    ]
    cmd += access.common_cli_flags(proxy, cookies, ncc, player_client="web")
    cmd.append(url)
    with access.pot_provider():
        proc = subprocess.run(cmd, capture_output=True, text=True)
    paths = proc.stdout.splitlines()
    if proc.returncode != 0 or len(paths) != 1 or not os.path.isfile(paths[0]):
        err = proc.stderr
        if "Only images are available" in err or "Requested format is not available" in err:
            print("No video formats offered — the IP is rate-limited (429). Add cookies "
                  "($YT_COOKIES) or a residential --proxy. See resources/unblocking-youtube.md.",
                  file=sys.stderr)
            sys.exit(3)
        sys.stderr.write(err)
        sys.exit(5)
    return paths[0]


def grab_frames(ff, video, timestamps, out_dir):
    results = []
    for i, sec in enumerate(timestamps, 1):
        out = os.path.join(out_dir, f"frame_{i:02d}_t{sec}.png")
        proc = subprocess.run([ff, "-y", "-loglevel", "error", "-ss", str(sec),
                               "-i", video, "-map", "0:v:0", "-frames:v", "1", "-update", "1", out],
                       stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if proc.returncode == 0 and os.path.isfile(out) and os.path.getsize(out) > 0:
            results.append((sec, out))
        else:
            print(f"[frames] miss at t={sec}s", file=sys.stderr)
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--timestamps", required=True)
    ap.add_argument("--out-dir", default="frames")
    ap.add_argument("--height", type=int, help="Cap capture height in pixels. Default: highest available.")
    ap.add_argument("--keep-video", action="store_true")
    ap.add_argument("--proxy")
    ap.add_argument("--cookies")
    ap.add_argument("--no-check-certs", action="store_true")
    a = ap.parse_args()
    if a.height is not None and a.height < 1:
        ap.error("--height must be positive")

    timestamps = [parse_ts(s) for s in a.timestamps.split(",") if s.strip()]
    if not timestamps:
        print("no timestamps given", file=sys.stderr); sys.exit(2)

    os.makedirs(a.out_dir, exist_ok=True)
    ff = ffmpeg_exe()
    proxy, cookies, ncc = access.resolve_credentials(a.proxy, a.cookies, a.no_check_certs)

    video = download(a.url, a.out_dir, a.height, proxy, cookies, ncc)
    frames = grab_frames(ff, video, timestamps, a.out_dir)
    if not a.keep_video:
        with __import__("contextlib").suppress(Exception):
            os.remove(video)

    if not frames:
        print("no frames captured", file=sys.stderr); sys.exit(5)
    for sec, path in frames:
        print(f"{sec}\t{path}")


if __name__ == "__main__":
    main()
