"""Replay the downloader boundary offline. Real frames are exercised by test_tldw."""

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import source


class FetchTest(unittest.TestCase):
    def test_track_priority(self):
        for manual, height in [(True, None), (False, 480)]:
            with (
                self.subTest(manual=manual, height=height),
                tempfile.TemporaryDirectory() as td,
            ):
                flags = []

                def fake(cmd, cwd, check):
                    flags.extend(cmd)
                    self.assertTrue(check)
                    if "--write-info-json" in cmd:
                        meta = dict(
                            id="DEMO0000001",
                            formats=[],
                            title="Example",
                            language="en",
                            subtitles={"en-US": []} if manual else {},
                            automatic_captions={"en-orig": []},
                        )
                        (cwd / "info.info.json").write_text(json.dumps(meta))
                    elif "--sub-langs" in cmd:
                        key = cmd[cmd.index("--sub-langs") + 1]
                        (cwd / f"track.{key}.vtt").write_text(
                            "WEBVTT\n\n00:00.100 --> 00:01.300\nStart.\n"
                        )
                    else:
                        (cwd / "picture.mp4").write_bytes(b"fixture")

                args = SimpleNamespace(
                    url="https://youtu.be/DEMO0000001",
                    job=td,
                    language=None,
                    whisper_model=None,
                    height=height,
                )
                with (
                    patch.object(source.sp, "run", side_effect=fake),
                    patch.object(source, "probe", return_value={"duration": 3}),
                ):
                    source.fetch(args)
                self.assertIn("--write-subs" if manual else "--write-auto-subs", flags)
                self.assertIn("--no-playlist", flags)
                self.assertEqual(
                    flags[flags.index("-S") + 1], "res,vcodec:vp9,proto:https,br"
                )
                self.assertIn("--format-sort-force", flags)
                cap = "[height<=480]" if height else ""
                self.assertEqual(
                    flags[flags.index("-f") + 1], f"best*[vcodec!=none]{cap}"
                )
                self.assertEqual(
                    source.load(Path(td) / "edit/source.json")["rolling"], not manual
                )
                self.assertEqual(
                    (Path(td) / "edit/english.tsv").read_text(), "1\tStart.\n"
                )
