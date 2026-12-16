# TL;DW.md

Turn a recorded walkthrough into a guide you can check against the source. Each process has one looping figure, an explanation and links to the exact English cues. Keep one Markdown file offline or use relative assets for Git hosting. A print edition is optional.

![Offline demo showing an import from selection to verification](examples/import.gif)

The demo uses a generated recording. Every build runs locally. A reviewer chooses the actions, writes the summary, checks the captions and masks sensitive areas. The CLI handles frame extraction, cue alignment, GIFs, links, verification and packaging.

## Try it offline

Use Python 3.11 or 3.12 and FFmpeg with ffprobe on PATH. Commands below use a POSIX shell from the project root.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-pdf.txt
python examples/demo.py jobs/demo --pdf
python -m unittest discover -s tests -v
```

Open `jobs/demo/dist/TL;DW.md` in a preview that permits embedded GIFs. If that preview hides images, open `jobs/demo/dist/README.md` beside its assets. The demo's YouTube ID is a fixture. Its links are deliberately offline. Use a fresh destination for each run.

## Make a guide

For a public YouTube source, install [yt-dlp](https://github.com/yt-dlp/yt-dlp) with its default extras and use a compatible JavaScript runtime such as Node. Substitute a real URL. The time in the URL starts a two-minute pilot. The full scan always starts at zero.

```sh
python -m pip install 'yt-dlp[default]'
python tldw.py fetch "$URL" jobs/session --language en
python tldw.py scan jobs/session/edit --scope pilot
python tldw.py scan jobs/session/edit --scope full --period 1
```

For screen recordings, check the smallest labels at actual size. Capture defaults to the highest available video resolution, including 4K and higher when offered. Pass `--height 1080` to cap download height. The downloader sorts by resolution first and prefers VP9 at the same resolution. Scans can use thumbnails. The build always extracts the selected frames from the source.

For an existing zero-origin video and WebVTT, skip the fetch. Pass `--rolling` only for raw YouTube rolling captions.

```sh
python tldw.py init jobs/session/edit "$URL" /path/video.mp4 /path/source.vtt --title 'Video title' --creator 'Channel name' --language en
```

Review the scan sheets and text. Complete `edit/plan.json` following [the sample](examples/plan.json) and [review guide](docs/review.md). For another source language, supply one English line per ID in `edit/english.tsv`. For a coding agent, [SKILL.md](SKILL.md) explains the editorial steps. No subscription, hosted model or API key is required by the renderer.

```sh
python tldw.py build jobs/session/edit dist/session --pdf
python tldw.py verify dist/session
python tldw.py pack dist/session dist/session.zip
```

For Markdown alone, install `requirements.txt` and omit `--pdf`. Keep the semicolon in the file name quoted in shell commands.

| Artifact | Use |
| --- | --- |
| `TL;DW.md` | One file with embedded GIFs, transcript and navigation |
| `README.md` and `assets/` | Reading copy with relative GIFs and a Full PNG link for every checkpoint |
| `guide.pdf` | One overview and a linked, lossless crop per checkpoint. Page height follows the crop. |
| `manifest.csv`, `guide.json`, `frames/` | Source presentation timestamps, cues, selection notes, crops, masks and native images |
| `en.vtt`, `caption-gaps.csv`, `similar.csv` | English cue timings, uncovered caption intervals and possible duplicate views |
| `repo-items.json` | Input for the existing [screenshot renderer](https://github.com/thisis-romar/youtube-transcript-toolkit/tree/716c8726910bb4d3ab8c56e2a7e66055b9f2ccea/plugins/youtube-toolkit/scripts) |
| ZIP | Relative reading copy plus the reviewed evidence and optional PDF. The standalone Markdown stays outside to avoid duplicating all GIFs. |

The original WebVTT stays in the private edit folder. Keep recordings, signed download metadata, credentials and work directories out of the repository. Check the entire native frame and transcript before sharing. A focus crop only affects the preview. Share only material you have permission to distribute.

## Development and funding

[Compare alternative tools](docs/alternatives.md) for transcript-only work, scene detection and archiving. The project is designed to stand on its own or work alongside an existing transcript provider. The [integration notes](docs/review.md#reuse-the-frames) describe the file handoff. [Sponsorship options](docs/sponsorship.md) cover maintainer support, organization support and alternatives. The funding file is a local proposal. No payment setup is included in this distribution.
