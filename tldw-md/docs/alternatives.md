# Alternative tools and integrations

| Need | Starting point | Difference from this workflow |
| --- | --- | --- |
| A transcript or a recap from timestamps you already know | [youtube-transcript-toolkit](https://github.com/thisis-romar/youtube-transcript-toolkit) | Claude skills, MCP and a simple PDF pipeline. TL;DW.md adds an editorial plan, process loops and cue-linked evidence. |
| Captions alone in Python | [youtube-transcript-api](https://github.com/jdepoix/youtube-transcript-api) | Useful when a subtitle track exists. Video decoding, screenshots and scene review are separate. |
| Local speech recognition | [faster-whisper](https://github.com/SYSTRAN/faster-whisper) or [Whisper](https://github.com/openai/whisper) | Provides timed speech when a track is missing. Keep the original language and review names. |
| Scene transitions at scale | [PySceneDetect](https://github.com/Breakthrough/PySceneDetect) | Specialized detection can suggest cuts. A screen recording can still contain a material change without a cut. |
| A private video library | [Tube Archivist](https://www.tubearchivist.com/) | Better suited to cataloging and retrieval than a one-file walkthrough. |

The lightest integration is a local video plus timed VTT in, then Markdown and reviewed images out. The original source URL remains the reference for all timestamps.
