# youtube-transcript-toolkit

Fetch and clean YouTube transcripts, make timestamped screenshot PDFs, and build
reviewed TL;DW.md guides. Choose a local Python command, connect an MCP client,
or install the Claude Code plugin.

| Start here | What it provides |
| --- | --- |
| [Local Python commands](#local-python-commands) | Transcript fetch and cleanup, and screenshot PDFs |
| [Local MCP server](#local-mcp-server) | Transcript fetch and screenshot PDFs in Codex, Claude Code or another stdio client |
| [Claude Code plugin](#claude-code-plugin-install) | Three Claude Code skills around the shared Python commands |
| [TL;DW.md toolkit](tldw-md/README.md) | Standalone Markdown, process GIFs, reviewed captions and a PDF from the local CLI |

## Build a TL;DW.md guide

The [TL;DW.md toolkit](tldw-md/README.md) makes an illustrated Markdown guide from a reviewed video plan. It includes the Python CLI, caption alignment, native frame capture, process GIFs, lossless PDF export, an offline demo and a Codex skill.

```sh
cd tldw-md
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-pdf.txt
python examples/demo.py jobs/demo --pdf
```

Install FFmpeg with ffprobe before running the demo. Open `jobs/demo/dist/README.md` with its relative GIF assets, or use `jobs/demo/dist/TL;DW.md` in a preview that supports embedded images. For a real video, follow the [capture and review workflow](tldw-md/docs/review.md).

## Claude Code plugin skills

The Claude Code plugin at **`plugins/youtube-toolkit`** exposes three skills:

| Skill | What it does |
|---|---|
| `youtube-transcript` | Fetch captions from any YouTube URL/ID (json3 → text, optional timestamps) |
| `transcript-processor` | Clean, de-dupe, segment raw transcript text (stdlib-only, offline) |
| `video-screenshots` | Capture frames at timestamps → styled recap **PDF** |

All three share one code path under `plugins/youtube-toolkit/scripts/`, including
**`ytdlp_access.py`**, the access layer described below.

---

## The access layer (why this works when naive tools 403/429)

YouTube gates content behind three independent walls. `ytdlp_access.py` wires past
all of them automatically; skills never re-solve them:

| Wall | Symptom | Cleared by |
|---|---|---|
| n-challenge / signature | `n challenge solving failed` | **deno** + yt-dlp **EJS** solver (`--remote-components ejs:npm`) |
| po_token (403 / DRM) | `HTTP 403` on media bytes | local **bgutil** provider (auto-detected on `:4416`, or auto-started via `YT_POT_PROVIDER_HOME`) |
| IP rate-limit (429) | `HTTP 429`, "Only images are available" | **cookies.txt** (`YT_COOKIES`) or a residential **`YT_PROXY`** |

Transcripts usually clear with just the first wall; **screenshots need all three**
(they download real video bytes). Full setup:
[`plugins/youtube-toolkit/resources/unblocking-youtube.md`](plugins/youtube-toolkit/resources/unblocking-youtube.md).

---

## Claude Code plugin install

**Via marketplace (shareable):**
```
/plugin marketplace add thisis-romar/youtube-transcript-toolkit
/plugin install youtube-toolkit@romar-tools
```

**Local, instant:**
```bash
cp -r plugins/youtube-toolkit ~/.claude/plugins/
```

## Local Python commands

### Prerequisites
```bash
pip install yt-dlp reportlab imageio-ffmpeg
curl -fsSL https://deno.land/install.sh | sh     # JS runtime for the EJS solver
```

### Examples
```bash
# Transcript
python3 plugins/youtube-toolkit/scripts/fetch_transcript.py \
    "https://youtu.be/DcvgPEApHT8" --timestamps

# Screenshots → recap PDF (needs cookies for the 429 wall — see the playbook)
export YT_COOKIES=/secure/path/cookies.txt
python3 plugins/youtube-toolkit/scripts/screenshot_pdf.py \
    "https://youtu.be/DcvgPEApHT8" --timestamps 0,6:00,32:30 -o recap.pdf

# Clean a raw transcript (offline, stdlib-only)
python3 plugins/youtube-toolkit/scripts/process_transcript.py raw.txt --mode clean
```

---

## The screenshot capability, three surfaces (one engine)

Screenshot capture defaults to the highest available video resolution, including
4K and higher. Native frames are saved as lossless PNGs. Pass `--height 1080`
to either screenshot CLI to cap the download height.

`screenshot_pdf.py` → `video_frames.py` (download + local frame extraction) →
`build_pdf.py` (reportlab layout) is exposed as:

1. the **video-screenshots** skill (above),
2. the MCP `generate_timestamped_pdf` tool — `mcp-server/`,
3. a distributable zip — `python3 build_zip.py` → `youtube_mcp_plugin.zip`.

## Local MCP server

The stdio server exposes `fetch_transcript` and `generate_timestamped_pdf`.
Use the [TL;DW.md CLI](tldw-md/README.md) for Markdown and GIFs.

### Prepare the server

Run this from the repository root. Install FFmpeg on the host for screenshot
extraction. Use the same Python environment for the server and its dependencies.

```sh
python3 -m venv .venv-mcp
MCP_PYTHON="$(pwd -P)/.venv-mcp/bin/python"
MCP_SCRIPT="$(pwd -P)/mcp-server/youtube_transcript_server.py"
"$MCP_PYTHON" -m pip install -r mcp-server/requirements.txt
```

For any local stdio client, set the command to the absolute path in
`MCP_PYTHON` and its only argument to the absolute path in `MCP_SCRIPT`.
Pass any required access settings in the server environment.

### Codex

In the same shell where you set those paths, register the server in your local
Codex CLI configuration. The IDE can also use this command and argument in its
MCP settings.

```sh
codex mcp add youtube-toolkit -- "$MCP_PYTHON" "$MCP_SCRIPT"
codex mcp get youtube-toolkit
```

Open a local Codex session and use `/mcp` to check discovery. The server should
offer the two tools listed above. [Codex MCP setup](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)

### Claude Code

```sh
claude mcp add youtube-toolkit -- "$MCP_PYTHON" "$MCP_SCRIPT"
claude mcp list
```

The server can advertise its tools without credentials. Fetching a real video
requires network access and may require the settings in the
[YouTube access playbook](plugins/youtube-toolkit/resources/unblocking-youtube.md).
For example, with either client's registration command, put
`--env YT_COOKIES=/secure/path/cookies.txt` before the final `--` if the
server needs cookies. Keep cookies out of tool arguments, chats and Git.
A hosted client needs a server it can reach from its own environment.

---

## Claude.ai — processor skill

The `transcript-processor` skill is stdlib-only (no network, no pip), so it runs
in the Claude.ai code-execution sandbox on any egress setting. Upload
`plugins/youtube-toolkit/skills/transcript-processor` (with the shared
`scripts/process_transcript.py`) or run it locally:
```bash
python3 plugins/youtube-toolkit/scripts/process_transcript.py raw.txt --mode clean
```
Modes: `clean` (default), `timestamped`, `sentences`, `paragraphs`.
Supported input (auto-detected): VTT · SRT · json3 · `[HH:MM:SS]` bracketed · plain text.

---

## Worker-first architecture (optional)

For restricted chat sandboxes, a GitHub Actions worker and local pipeline runner
fetch and publish artifacts under `outputs/`. See `docs/architecture.md`,
`docs/rollout.md`, `docs/operations.md`, and `docs/failure-modes.md`.

```bash
python3 tools/run_pipeline.py 'https://youtu.be/DcvgPEApHT8' --lang en --timestamps
```

---

## Repo layout
```
youtube-transcript-toolkit/
├── .claude-plugin/marketplace.json         ← romar-tools marketplace
├── plugins/
│   └── youtube-toolkit/                     ← the plugin (3 skills, shared engine)
│       ├── .claude-plugin/plugin.json
│       ├── resources/unblocking-youtube.md  ← access playbook
│       ├── scripts/                         ← shared by skills + MCP + build_zip
│       │   ├── ytdlp_access.py
│       │   ├── fetch_transcript.py
│       │   ├── process_transcript.py
│       │   ├── video_frames.py
│       │   ├── build_pdf.py
│       │   └── screenshot_pdf.py
│       └── skills/
│           ├── youtube-transcript/SKILL.md
│           ├── transcript-processor/SKILL.md
│           └── video-screenshots/SKILL.md
├── mcp-server/                              ← local stdio server (two tools)
├── tldw-md/                                 ← standalone Markdown, GIF and PDF workflow
├── build_zip.py                             ← packages the screenshot engine
├── tools/  ·  docs/  ·  outputs/  ·  .github/workflows/
```
