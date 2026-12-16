"""Portable renderer. Keep this file beside its reviewed guide data."""

import json
import sys
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image
from pypdf import PdfReader
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

FONT = Path("/System/Library/Fonts/Supplemental")
for alias, face, fallback in [
    ("A", "Arial", "Helvetica"),
    ("B", "Arial Bold", "Helvetica-Bold"),
    ("T", "Georgia", "Times-Roman"),
    ("I", "Georgia Italic", "Times-Italic"),
]:
    path = FONT / (face + ".ttf")
    if path.exists():
        fm.registerFont(TTFont(alias, str(path)))
    else:
        fm.registerFont(fm.Font(alias, fallback, "WinAnsiEncoding"))
navy = "#112A3C"
jade = "#006D67"
gray = "#425D6D"
mist = "#DFEBEB"
rust = "#92411E"


def wrap(text, font, size, width):
    lines = []
    line = ""
    for word in text.split():
        if fm.stringWidth((line + " " + word).strip(), font, size) > width and line:
            lines.append(line)
            line = ""
        while fm.stringWidth(word, font, size) > width:
            k = len(word) - 1
            while k > 1 and fm.stringWidth(word[:k], font, size) > width:
                k -= 1
            lines.append(word[:k])
            word = word[k:]
        line = (line + " " + word).strip()
    if line:
        lines.append(line)
    return lines


def pretty(t):
    return t[3:] if t.startswith("00:") else t


def render(folder):
    folder = Path(folder)
    book = json.loads((folder / "guide.json").read_text())
    r = book["pages"]
    n = len(r)
    intro = book["intro"]
    meta = book["meta"]
    dst = folder / "guide.pdf"
    page_height = 824
    cv = Canvas(str(dst), pagesize=(1000, page_height), pageCompression=1, invariant=1)
    cv.setTitle(intro["title"])
    cv.setAuthor("TL;DW.md • " + meta["id"])

    def line(x, y, x2, color=mist):
        cv.setStrokeColor(HexColor(color))
        cv.setLineWidth(1)
        cv.line(x, page_height - y, x2, page_height - y)

    def txt(x, y, s, sz=15, font="A", color=navy, right=False):
        cv.setFillColor(HexColor(color))
        cv.setFont(font, sz)
        w = fm.stringWidth(s, font, sz)
        assert (x - w if right else x) >= 20 and (x if right else x + w) <= 980, (s, w)
        (cv.drawRightString if right else cv.drawString)(x, page_height - y, s)

    def para(x, y, s, width, sz, font="A", color=navy, limit=4, depth=82):
        while sz >= 10:
            lines = wrap(s, font, sz, width)
            if len(lines) <= limit and (len(lines) - 1) * sz * 1.24 <= depth:
                break
            sz -= 0.5
        else:
            raise ValueError(
                "Text overflows. Shorten the action or review a long source cue: "
                + s[:100]
            )
        for j, ln in enumerate(lines):
            txt(x, y + j * sz * 1.24, ln, sz, font, color)

    def jump(y, label, url):
        w = fm.stringWidth(label, "B", 16)
        txt(960, y, label, 16, "B", jade, True)
        line(960 - w, y + 3, 960, jade)
        cv.linkURL(
            url, (956 - w, page_height - y - 6, 965, page_height - y + 18), relative=0
        )

    def footer(i):
        line(40, page_height - 40, 960)
        txt(
            40,
            page_height - 19,
            "YOUTUBE     /     " + meta["id"] + "     •     " + book["mode"].upper(),
            11,
            "B",
            gray,
        )
        txt(960, page_height - 19, f"{i}   /   {n + 1}", 12, "B", gray, True)
        cv.showPage()

    def picture(row, x, y, w, h):
        im = Image.open(folder / row["image_filename"]).convert("RGB")
        crop = row.get("focus")
        if crop:
            im = im.crop(crop)
        ratio = min(w / im.width, h / im.height)
        dx = im.width * ratio
        dy = im.height * ratio
        cv.setFillColor(HexColor("#EBF0F1"))
        cv.rect(x, page_height - y - h, w, h, fill=1, stroke=0)
        # Embed the decoded pixels losslessly. A second JPEG pass smears UI text.
        cv.drawImage(
            ImageReader(im),
            x + (w - dx) / 2,
            page_height - y - h + (h - dy) / 2,
            dx,
            dy,
        )

    cv.bookmarkPage("overview")
    cv.addOutlineEntry("Overview", "overview")
    txt(
        40,
        44,
        "TL;DW     /     " + ("FULL VIDEO" if book["mode"] == "full" else "PILOT"),
        14,
        "B",
        jade,
    )
    jump(44, "Watch from " + pretty(book["start"]).split(".")[0], book["source_link"])
    line(40, 61, 960)
    para(40, 122, intro["title"], 915, 43, "T", limit=1)
    txt(
        42,
        164,
        pretty(book["start"])
        + " to "
        + pretty(book["end"])
        + f"     /     {n} screens     /     "
        + format(book["cue_count"], ",")
        + " source cues",
        17,
        "B",
        gray,
    )
    para(42, 211, intro["summary"], 905, 21, "T", navy, 4, 85)
    chapters = intro["chapters"]
    items = []
    for i, row in enumerate(r):
        name = row["chapter"]
        if not items or items[-1][0] != name:
            items.append((name, i))
    if len(items) < 2:
        items = [
            (r[i]["title"], i)
            for i in sorted(
                set(
                    round(j * (n - 1) / max(min(n, 6) - 1, 1)) for j in range(min(n, 6))
                )
            )
        ]
    if len(items) > 18:
        items = [items[round(j * (len(items) - 1) / 17)] for j in range(18)]
    txt(
        42,
        329,
        "JUMP TO A SCREEN"
        if len(chapters) < 2
        else "CHAPTERS     /     OPEN A SECTION",
        13,
        "B",
        jade,
    )
    pilot = book["mode"] == "pilot"
    if pilot:
        picture(r[0], 42, 353, 462, 260)
    for j, (name, k) in enumerate(items[: 8 if pilot else 18]):
        x = 530 if pilot else 42 + 470 * (j // 9)
        y = 363 + (j % 9) * 31
        txt(x, y, pretty(r[k]["source_timestamp"]).split(".")[0], 14, "B", jade)
        para(x + 78, y, name, 301, 15, "A", navy, 1)
        txt(x + 425, y, str(k + 2), 14, "B", gray, True)
        cv.linkRect(
            "",
            str(k + 1),
            (x, page_height - y - 6, x + 428, page_height - y + 18),
            relative=0,
            thickness=0,
        )
    line(42, 641, 960)
    txt(42, 667, "ABOUT THIS GUIDE", 13, "B", jade)
    para(42, 695, intro["notes"], 910, 15, "A", gray, 2, 21)
    para(
        42,
        745,
        "Each page shows a selected frame and the English cue active at that instant. Open the time at upper right to see the source. The Markdown edition groups these checkpoints into animated figures.",
        910,
        14,
        "A",
        gray,
        2,
        20,
    )
    footer(1)
    last = None
    for i, row in enumerate(r, 1):
        # Match the reading area to each panel so tall dialogs retain their size.
        if row.get("focus"):
            x, y, right, bottom = row["focus"]
            aspect = (bottom - y) / (right - x)
        else:
            aspect = meta["height"] / meta["width"]
        panel_height = max(255, min(920, round(920 * aspect)))
        page_height = 306 + panel_height
        cv.setPageSize((1000, page_height))
        cv.bookmarkPage(str(i))
        section = row["chapter"]
        if section != last:
            cv.addOutlineEntry(section, str(i), 0)
            last = section
        cv.addOutlineEntry(f"{i:02}  " + row["title"], str(i), 1)
        para(40, 35, f"{i:02}    /    " + section.upper(), 690, 13, "B", jade, 1)
        jump(35, pretty(row["source_timestamp"]), row["youtube"])
        para(40, 78, row["title"], 918, 30, "T", navy, 1)
        picture(row, 40, 99, 920, panel_height)
        txt(
            40,
            page_height - 175,
            "ON SCREEN" + ("     /     ENLARGED DETAIL" if row.get("focus") else ""),
            12,
            "B",
            jade,
        )
        txt(
            558,
            page_height - 175,
            "ENGLISH CUE" if row["cue_id"] else "CAPTION GAP",
            12,
            "B",
            jade if row["cue_id"] else rust,
        )
        if row["cue_id"]:
            times = row["cue_time_range"].split(" / ")
            txt(
                960,
                page_height - 175,
                times[0].replace(" --> ", " – ")
                + (f"  +{len(times) - 1}" if len(times) > 1 else ""),
                12,
                "B",
                gray,
                True,
            )
        para(40, page_height - 146, row["action"], 480, 16, "A", navy, 7, 91)
        para(
            558,
            page_height - 146,
            ("“" + row["english_cue"] + "”") if row["cue_id"] else row["english_cue"],
            402,
            16,
            "I",
            navy,
            8,
            91,
        )
        footer(i + 1)
    cv.save()
    pdf = PdfReader(dst)
    doc = pdfium.PdfDocument(dst)
    assert len(pdf.pages) == len(doc) == len(r) + 1

    def norm(s):
        return "".join(s.split())

    for i, page in enumerate(pdf.pages):
        url = r[i - 1]["youtube"] if i else book["source_link"]
        assert page["/Annots"][0].get_object()["/A"]["/URI"] == url
        if i:
            images = list(page["/Resources"]["/XObject"].get_object().values())
            assert len(images) == 1
            asset = images[0].get_object()
            assert "/DCTDecode" not in str(asset["/Filter"])
            row = r[i - 1]
            with Image.open(folder / row["image_filename"]) as frame:
                crop = frame.crop(row["focus"]) if row.get("focus") else frame
                assert (asset["/Width"], asset["/Height"]) == crop.size
                assert asset.get_data() == crop.convert("RGB").tobytes()
            text = norm(page.extract_text())
            for key in ("title", "action", "english_cue"):
                assert norm(r[i - 1][key]) in text, (i, key, r[i - 1][key])
        pg = doc[i]
        bit = pg.render(scale=0.25)
        lo, hi = bit.to_pil().convert("L").getextrema()
        assert hi - lo > 25
        bit.close()
        pg.close()
    doc.close()
    print(dst, n + 1, "pages rendered and checked.")


if __name__ == "__main__":
    for folder in sys.argv[1:] or ["pilot", "full"]:
        render(folder)
