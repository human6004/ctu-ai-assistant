"""Read originals in a bounded subprocess. Keep ordered text blocks and page-relative bounds; do not interpret legal structure."""

import base64
import json
import math
import os
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from hashlib import sha256
from html import escape
from io import BytesIO
from pathlib import Path
from typing import Any
from xml.etree import ElementTree
from zipfile import ZipFile

from pyvips import Image  # type: ignore[import-untyped]

MAX_SOURCE_BYTES = 20_000_000

type Line = tuple[str, list[float]]


def parse(
    data: bytes,
    page: int = 0,
    bounds: list[float] | None = None,
    *,
    cache: Path | None = None,
    active: Callable[[], bool] | None = None,
    ocr_options: tuple[str, int] | None = None,
) -> Any:
    if not 0 < len(data) <= MAX_SOURCE_BYTES:
        raise ValueError
    env = {
        k: os.environ[k]
        for k in (
            "PATH",
            "SystemRoot",
            "WINDIR",
            "TEMP",
            "TMP",
            "TESSDATA_PREFIX",
            "OCR_LANGUAGE",
            "OCR_PSM",
        )
        if k in os.environ
    }
    if ocr_options:
        env.update(OCR_LANGUAGE=ocr_options[0], OCR_PSM=str(ocr_options[1]))
    with subprocess.Popen(
        [sys.executable, __file__, str(page), json.dumps(bounds), str(cache or "")],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env={**env, "VIPS_CONCURRENCY": "1", "OMP_THREAD_LIMIT": "1", "PYTHONUTF8": "1"},
    ) as process:
        deadline = time.monotonic() + (35 if page else 600)
        payload: bytes | None = data
        try:
            while True:
                try:
                    out, _ = process.communicate(payload, timeout=1)
                    if process.returncode:
                        raise ValueError
                    return json.loads(out)
                except subprocess.TimeoutExpired:
                    if time.monotonic() >= deadline or (active and not active()):
                        raise
                    payload = None
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate()


def render(page: Any, scale: float) -> Image:
    bitmap = page.render(scale=scale, rev_byteorder=True)
    if bitmap.mode != "RGB" or bitmap.stride != 3 * bitmap.width:
        raise ValueError
    return Image.new_from_memory(bytes(bitmap.buffer), bitmap.width, bitmap.height, 3, "uchar")


def shrink(image: Image, limit: int) -> Image:
    size = max(image.width, image.height)
    return image.resize(limit / size) if size > limit else image


def ocr(image: Image, cache: Path | None) -> list[Line]:
    language, mode = os.getenv("OCR_LANGUAGE", "vie"), os.getenv("OCR_PSM", "6")
    data = image.pngsave_buffer(strip=True)
    key = sha256(f"tsv1:{language}:{mode}:".encode() + data).hexdigest()
    cached = cache / ("ocr-" + key) if cache else None
    if cached and cached.is_file():
        return [(s, r) for s, r in json.loads(cached.read_bytes())]
    result = subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", language, "--psm", mode, "tsv"],
        input=data,
        capture_output=True,
        check=True,
        timeout=45,
    )
    lines: list[Line] = []
    w, h = image.width, image.height
    last = ""
    for row in result.stdout.decode().splitlines()[1:]:
        fields = row.split("\t", 11)
        if len(fields) != 12 or fields[0] != "5" or not fields[11].strip():
            continue
        x, y, width, height = map(int, fields[6:10])
        rect = [x / w, y / h, (x + width) / w, (y + height) / h]
        word = fields[11].strip()
        current = ".".join(fields[1:5])
        if current == last:
            text, box = lines.pop()
            word = text + ("\t" if rect[0] - box[2] > 2 * height / w else " ") + word
            rect = union(box, rect)
        lines.append((word, rect))
        last = current
    if cached and lines:
        temp = cached.with_suffix(".tmp")
        temp.write_text(json.dumps(lines), encoding="utf8")
        temp.replace(cached)
    return lines


def union(a: list[float], b: list[float]) -> list[float]:
    return [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]


def direct(page: Any) -> Iterator[Line]:
    text = page.get_textpage()
    width, height = page.get_size()
    if text.count_chars() > 300_000:
        raise ValueError
    chars: list[str] = []
    boxes: list[tuple[float, ...]] = []
    for pos in range(text.count_chars() + 1):
        char = text.get_text_range(pos, 1) if pos < text.count_chars() else "\n"
        if char not in ("\r", "\n"):
            if char and char.isprintable():
                chars.append(char)
                if char.strip():
                    boxes.append(text.get_charbox(pos))
            continue
        line = "".join(chars).strip()
        chars.clear()
        if line:
            left, bottom, right, top = zip(*boxes)
            boxes.clear()
            rect = [
                min(left) / width,
                1 - max(top) / height,
                max(right) / width,
                1 - min(bottom) / height,
            ]
            if not all(math.isfinite(n) for n in rect):
                raise ValueError
            yield line, [min(1, max(0, v)) for v in rect]


def word_pages(data: bytes, render: int) -> Iterator[tuple[list[Line], Image | None]]:
    with ZipFile(BytesIO(data)) as archive:
        info = archive.getinfo("word/document.xml")
        if info.file_size > 8_000_000 or len(archive.infolist()) > 5000:
            raise ValueError
        xml = archive.read(info)
    if b"<!DOCTYPE" in xml.upper() or b"\0" in xml:
        raise ValueError
    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    body = ElementTree.fromstring(xml).find(ns + "body")
    if body is None:
        raise ValueError

    def line_image(text: str) -> Image:
        return Image.text(escape(text.strip() or "."), font="DejaVu Sans 26", dpi=72)

    lines: list[str] = []
    blocks: list[Line] = []
    num = 1

    def preview() -> Image | None:
        if render != num:
            return None
        image = Image.black(1300, 1800).new_from_image(255)
        for i, text in enumerate(lines):
            if text.strip():
                image = image.insert(line_image(text).invert(), 50, 50 + i * 40)
        return image

    for element in body:
        if element.tag == ns + "p":
            rows = [[element]]
        elif element.tag == ns + "tbl":
            rows = [list(row.findall(ns + "tc")) for row in element.findall(ns + "tr")]
        else:
            continue
        start_page, start_block = num, len(blocks)
        table = []
        for cells in rows:
            values = [
                " ".join(
                    "".join(t.text or "" for t in para.iter(ns + "t"))
                    for para in cell.iter(ns + "p")
                )
                for cell in cells
            ]
            value = "   |   ".join(values)
            table.append(values)
            if len(value) > 300_000:
                raise ValueError
            first = len(lines)
            while value.strip():
                length = min(76, len(value))
                while length > 1 and line_image(value[:length]).width > 1190:
                    length -= 1
                if length < len(value):
                    length = max(value.rfind(" ", 0, length) + 1, 0) or length
                line, value = value[:length], value[length:]
                lines.append(line)
                if not value.strip() or len(lines) == 42:
                    # Wrapping is presentation only. A block ends at a paragraph, row or page.
                    blocks.append(
                        (
                            "".join(lines[first:]).rstrip(),
                            [
                                50 / 1300,
                                (50 + 40 * first) / 1800,
                                1250 / 1300,
                                (50 + 40 * len(lines)) / 1800,
                            ],
                        )
                    )
                if len(lines) == 42:
                    yield blocks, preview()
                    lines, blocks, first = [], [], 0
                    num += 1
        # Keep a rectangular Word table together when it fits on this rendered page.
        if (
            num == start_page
            and len(rows) > 1
            and len(rows[0]) > 1
            and all(len(row) == len(rows[0]) for row in rows)
            and len(blocks) - start_block == len(rows)
        ):
            text = "\n".join("\t".join(row) for row in table)
            blocks[start_block:] = [(text, union(blocks[start_block][1], blocks[-1][1]))]
    if lines:
        yield blocks, preview()


def read(data: bytes, num: int, crop: list[float] | None, cache: Path | None) -> Any:
    units: list[dict[str, Any]] = []
    supplied = num < 0
    count = 0
    scanned = False

    def add(lines: list[Line], page: int) -> None:
        nonlocal count
        if not lines or page > 100:
            raise ValueError
        for line, rect in lines:
            count += len(line) + 1
            if count > 300_000:
                raise ValueError
            units.append({"page": page, "text": line, "bounds": rect})

    def show(image: Image) -> str:
        image = shrink(image, 1800)
        if crop:
            w, h = image.width, image.height
            x, y = max(0, int(w * crop[0]) - 4), max(0, int(h * crop[1]) - 4)
            image = image.crop(
                x, y, min(w, int(w * crop[2]) + 5) - x, min(h, int(h * crop[3]) + 5) - y
            )
        return base64.b64encode(image.pngsave_buffer(strip=True)).decode()

    if data.startswith(b"%PDF-"):
        import pypdfium2 as pdfium  # type: ignore[import-untyped]

        with pdfium.PdfDocument(data) as doc:
            total = len(doc)
            if not 0 < total <= 100:
                raise ValueError
            for i in range(total):
                if num > 0 and num != i + 1:
                    continue
                page = doc[i]
                w, h = page.get_size()
                if not (0 < w <= 3000 and 0 < h <= 3000):
                    raise ValueError
                if num > 0:
                    return show(render(page, min(2, 1800 / max(w, h))))
                if not supplied:
                    lines = (
                        []
                        if page.get_rotation() or page.get_bbox() != (0, 0, w, h)
                        else list(direct(page))
                    )
                    scale = min(3, 3000 / max(w, h))
                    if not lines:
                        image = render(page, scale)
                        # Keep the physical page count, but don't invent a block for a white tail.
                        if units and i == total - 1 and image.min() == 255:
                            page.close()
                            continue
                        scanned = True
                        lines = ocr(image, cache)
                    else:
                        # Retain the text layer, even when an annex on the same page is a scan.
                        bitmap = None
                        for obj in page.get_objects(filter=[pdfium.raw.FPDF_PAGEOBJ_IMAGE]):
                            l, b, r, t = obj.get_bounds()
                            x, y, end, bottom = (
                                max(0, l / w),
                                max(0, 1 - t / h),
                                min(1, r / w),
                                min(1, 1 - b / h),
                            )
                            if (
                                end <= x
                                or bottom <= y
                                or (end - x) * (bottom - y) < 0.12
                                or any(
                                    x < (a + c) / 2 < end and y < (top + d) / 2 < bottom
                                    for _, (a, top, c, d) in lines
                                )
                            ):
                                continue
                            if bitmap is None:
                                bitmap = render(page, scale)
                            left, top_px = int(x * bitmap.width), int(y * bitmap.height)
                            region = bitmap.crop(
                                left,
                                top_px,
                                math.ceil(end * bitmap.width) - left,
                                math.ceil(bottom * bitmap.height) - top_px,
                            )
                            for value, (a, top, c, d) in ocr(region, cache):
                                scanned = True
                                lines.append(
                                    (
                                        value,
                                        [
                                            x + a * (end - x),
                                            y + top * (bottom - y),
                                            x + c * (end - x),
                                            y + d * (bottom - y),
                                        ],
                                    )
                                )
                        if bitmap is not None:
                            lines.sort(key=lambda line: line[1][1])
                    add(lines, i + 1)
                page.close()
    elif data.startswith(b"PK"):
        total = 0
        for total, (lines, preview) in enumerate(word_pages(data, num), 1):
            if preview is not None:
                return show(preview)
            if not supplied:
                add(lines, total)
    else:
        total = 1
        if data.startswith(b"\xff\xd8\xff"):
            original = Image.jpegload_buffer(data)
        elif data.startswith(b"\x89PNG"):
            original = Image.pngload_buffer(data)
        else:
            raise ValueError
        if original.width * original.height > 25_000_000:
            raise ValueError
        image = original.autorot().colourspace("srgb")
        if image.hasalpha():
            image = image.flatten(background=[255, 255, 255])
        if num == 1:
            return show(image)
        if not supplied:
            add(ocr(shrink(image, 3000), cache), 1)
            scanned = True
    if num > 0 or not 0 < total <= 100:
        raise ValueError
    return [total, units, scanned]


if __name__ == "__main__":
    if sys.platform == "linux":
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (768 * 1024**2, 768 * 1024**2))
        resource.setrlimit(resource.RLIMIT_CPU, (45, 45))
    number = int(sys.argv[1])
    print(
        json.dumps(
            read(
                sys.stdin.buffer.read(),
                number,
                json.loads(sys.argv[2]),
                Path(sys.argv[3]) if sys.argv[3] else None,
            )
        )
    )
