# From recording to a reviewed guide

## Source and timing

The input is one YouTube URL. Local import still requires the source URL for links. The program handles web, mobile, short, embed and shortened URLs. FFmpeg and ffprobe must agree on the source time base. Use the zero-origin original at the same resolution throughout. A crop, a trim or a re-encode can invalidate a plan. The metadata file records the original video and subtitle hashes.

`fetch` prefers a matching regular track. If absent, it uses the original automatic track where possible. For speech recognition instead of automatic captions, install [faster-whisper](https://github.com/SYSTRAN/faster-whisper) and supply `--whisper-model /path/to/local/multilingual-model`. Regular tracks retain priority. The model must already be local. Confirm the actual audio language before trusting an inferred or translated subtitle track. If a provider does not return usable tracks, import a local file with `init`.

`text.tsv` lists cue number, start/end and source text. `english.tsv` contains only cue number, a tab and English text. Each ID appears once. Rolling mode suppresses repeated display rows, empty refreshes and very short carryover lines. It keeps each retained cue’s own bounds. Check short utterances, repeated words, ASR errors, identifiers and gaps. English translations are editorial work. A missing cue is left uncaptioned. A screen at an exact boundary belongs to the new cue.

## Screen selection

The scanner combines scene thresholds with periodic sampling, tile differences and optional OCR. The default interval is 0.2 seconds. A larger interval speeds up the review and can miss small changes. Set `TLDW_OCR=eng` to use an installed Tesseract CLI and language data. The scanner creates grayscale contact sheets. Inspect the native color picture before relying on a small label. Keep each scan configuration in a separate job.

Use the pilot to check caption alignment and visual density before scanning the full recording. An explainer can have a long stretch without a new picture. Include meaningful state changes, skip cursor movement and avoid showing credentials. Check candidate times against the actual video. OCR and scene thresholds are review aids.

## Keep interface text readable

Inspect a text-heavy page early. A small preview or compressed copy can remove thin strokes. When possible, compare two available encodes at the same time and zoom. Use the sharpest available source for the build. With a resolution change, regenerate the native focus and mask coordinates, then review each crop again. Recheck every timestamp if the frame rate changed.

The GIF canvas fits the largest selected details per process, up to 1920 × 1080 plus the legend. Smaller crops stay at their original pixel size. GIF palettes can still simplify colors. For inspection, use **Full PNG** in the packaged README or zoom in the PDF. The PDF check compares every screenshot's decoded RGB pixels against its native crop. PDF pages adapt to the aspect ratio of the selected area.

## Editorial plan

Start with [the fixture](../examples/plan.json). Times are absolute seconds and must increase. Required top-level fields are title, summary, notes and processes. Optional fields include takeaways as triples of seconds, heading and text, resources as pairs of label and HTTPS URL, and print_notes. Within each process, write a title, a practical lesson, a figure explanation and ordered steps.

| Step field | Meaning |
| --- | --- |
| time | Main hold. The program verifies the presentation timestamp of the first decoded frame at or after this time. |
| label | Short text displayed inside the GIF |
| action and reason | What changed and why this screenshot belongs in the guide |
| lead | Optional list of earlier sample times after the previous hold. Keep only meaningful changes. |
| focus | Optional native rectangle [left, top, right, bottom] for display |
| mask | Optional list of native rectangles. Opaque masks cover the entire sample sequence before export. |

Keep a second view of the same panel only if the result, state or action differs. Each group becomes one GIF. Short movement samples play for 270 ms each. Checkpoints hold for 2.1 seconds, with 3.05 seconds at the end. These loops are condensed evidence. The timestamps show their positions in the recording.

## Release check

The renderer validates PTS, order, frame dimensions, captions, GIF frames, internal anchors and the two reading copies. It flags likely repeated checkpoint views in similar.csv. A reviewer still checks meaning, attribution, privacy and legibility. Inspect the original-sized images because exported PNGs retain content outside the focus crop. Verify and pack only a fresh build. The package excludes the original recording, raw VTT, OCR, downloader logs, local paths and voice models. It includes the edited English transcript and native redacted screenshots, so keep real guides separate from the code release.

## Reuse the frames

The sibling YouTube toolkit uses an items list. From the built output directory run its existing renderer against `repo-items.json` and keep `frames/` alongside it.

```sh
python /path/to/youtube-transcript-toolkit/plugins/youtube-toolkit/scripts/build_pdf.py repo-items.json -o recap.pdf
```

This handoff reads saved images. Its timestamps are labels with millisecond precision. The URL-based screenshot command downloads and extracts again and accepts whole seconds. Re-extracting would lose reviewed redactions. A file handoff does not synchronize repositories.

All rendering tools are independent of private queues. No settings, remotes, webhooks, background workers or cloud storage are configured by this release.
