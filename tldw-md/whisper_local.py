"""CPU transcription using the cached multilingual model. No connector writes."""

import json
import sys

from faster_whisper import WhisperModel

model, source, language = sys.argv[1:]
if ".en" in model:
    raise SystemExit("This task needs a multilingual Whisper model.")
asr = WhisperModel(
    model, device="cpu", compute_type="int8", local_files_only=True, cpu_threads=4
)
if not asr.model.is_multilingual:
    raise SystemExit("English-only model rejected")
segments, info = asr.transcribe(
    source,
    language=None if language == "auto" else language,
    task="transcribe",
    beam_size=5,
    vad_filter=True,
    condition_on_previous_text=False,
)
out = []
for item in segments:
    if item.text.strip():
        out.append(
            [
                round(item.start * 1000),
                round(item.end * 1000),
                item.text.strip(),
                round(item.avg_logprob, 3),
            ]
        )
print(
    json.dumps(
        dict(
            language=info.language, confidence=info.language_probability, segments=out
        ),
        ensure_ascii=False,
    )
)
