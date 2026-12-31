"""Run PDFium in a short-lived process. Never serve a submitted PDF to a browser."""

import base64
import json
import math
import re
import subprocess
import sys
from io import BytesIO
from typing import Any

from fastapi import HTTPException

HEADING = re.compile(
    r"^(?:(Chương)\s+([IVXLCDM]+|\d+)\b|(Điều)\s+(\d+[a-z]?)\b|(\d+)[.)]\s+|([a-zđ])\)\s+)",
    re.IGNORECASE,
)
KINDS = ("Chapter", "Article", "Clause", "Point")
LABELS = ("Chương", "Điều", "Khoản", "Điểm")


def parse(data: bytes, page: int = 0, bounds: list[float] | None = None) -> Any:
    if not data.startswith(b"%PDF-") or len(data) > 10_000_000:
        raise HTTPException(422, "Chọn tệp PDF có lớp chữ, tối đa 10 MB.")
    try:
        result = subprocess.run(
            [sys.executable, __file__, str(page), json.dumps(bounds)],
            input=data,
            capture_output=True,
            timeout=25,
            check=True,
            env={"PYTHONUTF8": "1"} if sys.platform == "linux" else None,
        )
        return json.loads(result.stdout)
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        raise HTTPException(
            422,
            "Không đọc được PDF. Dùng bản có chữ trên từng trang, không khóa, tối đa 100 trang.",
        ) from exc


def extract(pdf: Any) -> list[dict[str, Any]]:
    units: list[dict[str, Any]] = []
    count = 0
    for index, page in enumerate(pdf):
        text = page.get_textpage()
        count += text.count_chars()
        if count > 300_000 or page.get_rotation() or page.get_bbox() != (0, 0, *page.get_size()):
            raise ValueError
        width, height = page.get_size()
        if not (0 < width <= 3000 and 0 < height <= 3000):
            raise ValueError
        chars: list[str] = []
        boxes: list[tuple[float, ...]] = []
        before = len(units)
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
            if not line:
                continue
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
            heading = HEADING.match(line)
            if heading or len(units) == before:
                location = f"Trang {index + 1}"
                if heading:
                    chapter, ch, article, art, clause, point = heading.groups()
                    level = 0 if chapter else 1 if article else 2 if clause else 3
                    location = f"{LABELS[level]} {ch or art or clause or point}"
                units.append(
                    {"page": index + 1, "location": location, "text": line, "bounds": rect}
                )
            else:
                unit = units[-1]
                unit["text"] += "\n" + line
                x, y, r, b = unit["bounds"]
                unit["bounds"] = [
                    min(x, rect[0]),
                    min(y, rect[1]),
                    max(r, rect[2]),
                    max(b, rect[3]),
                ]
        if len(units) == before or len(units) > 3000:
            raise ValueError
        page.close()
    return units


if __name__ == "__main__":
    if sys.platform == "linux":
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (768 * 1024**2, 768 * 1024**2))
        resource.setrlimit(resource.RLIMIT_CPU, (20, 20))
    import pypdfium2 as pdfium  # type: ignore[import-untyped]

    with pdfium.PdfDocument(sys.stdin.buffer.read()) as pdf:
        if not 0 < len(pdf) <= 100:
            raise ValueError
        num = int(sys.argv[1])
        if num:
            current = pdf[num - 1]
            image = current.render(scale=min(2, 1800 / max(current.get_size()))).to_pil()
            crop = json.loads(sys.argv[2])
            if crop:
                w, h = image.size
                image = image.crop(
                    (
                        max(0, int(w * crop[0]) - 4),
                        max(0, int(h * crop[1]) - 4),
                        min(w, int(w * crop[2]) + 5),
                        min(h, int(h * crop[3]) + 5),
                    )
                )
            buffer = BytesIO()
            image.save(buffer, "PNG")
            print(json.dumps(base64.b64encode(buffer.getvalue()).decode()))
        else:
            print(json.dumps(extract(pdf)))
