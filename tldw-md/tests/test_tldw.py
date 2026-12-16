import json
import tempfile
import unittest
import zipfile
from pathlib import Path

import book
import source
from examples.demo import demo


class Tests(unittest.TestCase):
    def test_url(self):
        self.assertEqual(
            source.parse("https://youtu.be/DEMO0000001?t=1h2m3s"), ("DEMO0000001", 3723)
        )
        for bad in [
            "https://youtu.be.bad/DEMO0000001",
            "file:///demo",
            "https://youtube.com/playlist?list=12",
            "https://youtube.com/watch?v=DEMO0000001&v=DEMO0000002",
        ]:
            with self.assertRaises(ValueError):
                source.parse(bad)

    def test_rolling(self):
        v = "WEBVTT\n\n00:00.000 --> 00:01.000\n \nGo<00:00:00.100><c> now.</c>\n\n00:01.000 --> 00:01.010\nGo now.\n \n\n00:01.010 --> 00:01.020\n \n \n\n00:01.020 --> 00:02.000\nGo now.\nContinue.\n"
        self.assertEqual(
            [(r["a"], r["b"], r["text"]) for r in source.captions(v, True)],
            [(0, 1000, "Go now."), (1020, 2000, "Continue.")],
        )

    def test_boundary(self):
        cues = [{"a": 0, "b": 1000}, {"a": 1000, "b": 1210}]
        self.assertEqual(book.at(cues, 30, 1, 30), cues[1:])
        self.assertEqual(book.at(cues, 40, 1, 30), [])

    def test_escape(self):
        self.assertNotIn("<script>", book.clean("<script>alert(1)</script>"))
        self.assertEqual(book.clean("[link](url)"), r"\[link\](url)")

    def test_bad_order(self):
        plan = json.loads(Path("examples/plan.json").read_text())
        plan["processes"][0]["steps"][1]["lead"] = [0.1]
        with self.assertRaises(ValueError):
            book.validate(plan, dict(width=800, height=450, duration=3))

    def test_gif_retains_hd_dialog_pixels(self):
        rows = [{"focus": [452, 122, 1432, 998]}, {"focus": [0, 0, 1008, 320]}]
        self.assertEqual(book.canvas_size(None, rows), (1008, 876))
        self.assertEqual(
            book.canvas_size(None, [{"focus": [0, 0, 3840, 2160]}]), (1920, 1080)
        )

    def test_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = demo(Path(tmp) / "demo")
            pages = source.load(out / "guide.json")["pages"]
            self.assertEqual([r["cue_id"] for r in pages], ["1", "", "2"])
            self.assertEqual(pages[1]["lead"][0]["cue_id"], "1")
            self.assertEqual(
                source.load(out.parent / "edit/scan-pilot/report.json")["bounds"],
                [1, 3],
            )
            self.assertEqual(
                source.load(out.parent / "edit/scan-full/report.json")["bounds"], [0, 3]
            )
            self.assertEqual(len(source.load(out / "repo-items.json")), 3)
            with zipfile.ZipFile(out.parent / "demo.zip") as arc:
                self.assertIsNone(arc.testzip())
                self.assertNotIn("guide/source.json", arc.namelist())
                self.assertIn("guide/assets/process-01.gif", arc.namelist())
            relative = (out / "README.md").read_text(encoding="utf-8")
            self.assertEqual(relative.count("[Full PNG]("), 3)
            self.assertNotIn(
                "[Full PNG](", (out / "TL;DW.md").read_text(encoding="utf-8")
            )
            for row in pages:
                self.assertIn(f"[Full PNG]({row['image_filename']})", relative)
            from PIL import Image

            with Image.open(out / pages[0]["image_filename"]) as im:
                self.assertNotEqual(im.getpixel((10, 10)), im.getpixel((40, 40)))
            (out / "assets/process-01.gif").write_bytes(b"corrupted")
            with self.assertRaises(ValueError):
                book.verify(out)
            tsv = out.parent / "edit/english.tsv"
            tsv.write_text("1\tOne\n")
            with self.assertRaises(ValueError):
                book.english(tsv.parent, source.load(tsv.parent / "source.json"))


if __name__ == "__main__":
    unittest.main()
