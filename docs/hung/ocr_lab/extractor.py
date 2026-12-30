"""Page-level router, native table extractor with visual overlays, DOCX table reader,
scan red-stamp suppressor, OpenAI-compatible VLM OCR client, and QC checker.

Uses only stdlib + pre-installed packages (pymupdf, pdfplumber, pillow, numpy, markdown-it-py).
"""

from __future__ import annotations

import base64
import hashlib
import html
import io
import json
import re
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pdfplumber
import pymupdf
from markdown_it import MarkdownIt
from PIL import Image, ImageDraw

# ── Markdown renderer (allows safe inline HTML <table> for rowspan/colspan preview) ──
_MD = MarkdownIt("commonmark", {"html": True, "breaks": True}).enable("table")

# ── Legacy Vietnamese font detection (TCVN3 / .VnTime / VNI patterns) ──
# Common TCVN3 garbled glyphs mapped into Latin-1 Supplement range when decoded wrongly.
_TCVN3_SUSPECT_CHARS = set("¸µ¶·¹¨»¾¼½Æ©ÊÇÈÉË®ÌÐÎÏÑªÕÒÓÔÖ×ÝØÜÞßãáâä«åèæçé¬êíëìîïóñòôõö÷ýøûüþ¡¢£¤¥¦§")
# Valid Vietnamese Unicode letters (including full diacritics + đ/Đ).
_VN_VALID_CHARS = set(
    "aăâbcdđeêghiklmnoôơpqrstuưvxy"
    "AĂÂBCDĐEÊGHIKLMNOÔƠPQRSTUƯVXY"
    "áàảãạắằẳẵặấầẩẫậéèẻẽẹếềểễệíìỉĩịóòỏõọốồổỗộớờởỡợúùủũụứừửữựýỳỷỹỵ"
    "ÁÀẢÃẠẮẰẲẴẶẤẦẨẪẬÉÈẺẼẸẾỀỂỄỆÍÌỈĨỊÓÒỎÕỌỐỒỔỖỘỚỜỞỠỢÚÙỦŨỤỨỪỬỮỰÝỲỶỸỴ"
)
_VNI_PATTERN = re.compile(r"[a-zA-Z](?:a[89]|e[69]|o[678]|u[79]|d9|[\u00c0-\u00ff]{2})")
_LEGACY_FONT_NAME_RE = re.compile(r"(^\.?vn|tcvn|vni[-_]|abc|vps)", re.IGNORECASE)
_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}

DEFAULT_PROMPT_MARKDOWN = (
    "Bạn là công cụ OCR nguyên văn cho văn bản hành chính và pháp luật tiếng Việt.\n"
    "Hãy trích xuất TOÀN BỘ nội dung trong ảnh sang định dạng Markdown theo đúng quy tắc:\n"
    "1. Chép nguyên văn 100%, giữ nguyên dấu tiếng Việt, số ký hiệu, ngày tháng, viết hoa/viết thường.\n"
    "2. Tuyệt đối KHÔNG tóm tắt, KHÔNG giải thích, KHÔNG tự sửa lỗi chính tả, KHÔNG bịa chữ bị mờ "
    "(nếu không đọc được ghi [KHÔNG RÕ]).\n"
    "3. Giữ đúng cấu trúc phân cấp: Chương, Mục, Điều, Khoản, Điểm.\n"
    "4. Với bảng biểu, xuất đúng bảng Markdown (| cột 1 | cột 2 | ... |); không bỏ sót dòng tổng cộng hay ghi chú cuối bảng.\n"
    "5. Bỏ qua chữ ký tay và dấu mộc đỏ đè lên chữ; cố gắng đọc phần chữ in bên dưới.\n"
    "6. Chỉ xuất nội dung Markdown, không thêm lời mở đầu hay kết thúc."
)

DEFAULT_PROMPT_HTML_TABLE = (
    "Bạn là công cụ OCR nguyên văn cho văn bản hành chính và pháp luật tiếng Việt.\n"
    "Hãy trích xuất TOÀN BỘ nội dung trong ảnh theo đúng quy tắc:\n"
    "1. Chép nguyên văn 100%, giữ nguyên dấu tiếng Việt, số ký hiệu, ngày tháng, viết hoa/viết thường.\n"
    "2. Tuyệt đối KHÔNG tóm tắt, KHÔNG giải thích, KHÔNG tự sửa lỗi chính tả, KHÔNG bịa chữ bị mờ "
    "(nếu không đọc được ghi [KHÔNG RÕ]).\n"
    "3. Giữ đúng cấu trúc phân cấp (Chương, Mục, Điều, Khoản, Điểm) bằng Markdown.\n"
    "4. Với MỌI BẢNG BIỂU: BẮT BUỘC xuất bằng thẻ HTML <table><thead><tbody><tr><th><td> và GIỮ NGUYÊN "
    "mọi ô gộp bằng rowspan / colspan. TUYỆT ĐỐI KHÔNG dùng bảng Markdown kiểu | cột 1 | cột 2 | hay |---|---|. "
    "Ví dụ khung HTML cho bảng có tiêu đề 2 tầng:\n"
    "<table><thead><tr><th rowspan=\"2\">STT</th><th colspan=\"2\">Địa bàn</th></tr>"
    "<tr><th>Huyện</th><th>Tỉnh</th></tr></thead>"
    "<tbody><tr><td>1</td><td></td><td></td></tr></tbody></table>\n"
    "Giữ đầy đủ mọi dòng dữ liệu, dòng tổng cộng và ô trống <td></td>; không bỏ sót hay gộp sai cột.\n"
    "5. Bỏ qua chữ ký tay và dấu mộc đỏ đè lên chữ; cố gắng đọc phần chữ in bên dưới.\n"
    "6. Chỉ xuất nội dung Markdown/HTML sạch, không bọc trong ``` và không thêm lời giải thích."
)

CELL_OCR_PROMPT = "Read the exact text, number, or symbols in this image. Output only the literal text."

CELL_OCR_FALLBACK_PROMPT = "Output only the exact character, digit, or dots visible in this image (no explanation):"

_REFUSAL_PHRASES = (
    "không thể đọc",
    "không thể phân tích",
    "không thể cung cấp thông tin từ hình ảnh",
    "không được cung cấp",
    "không có khả năng đọc",
    "vui lòng cung cấp",
    "đây là một ví dụ",
    "trong một ô",
    "của bảng dữ liệu",
    "cách ghi chú",
    "this is an example",
    "cannot read the image",
    "no image",
    "unable to view",
    "i can't see",
)


def _is_vlm_refusal(text: str) -> bool:
    low = (text or "").strip().lower()
    if not low:
        return False
    return any(phrase in low for phrase in _REFUSAL_PHRASES)

PROSE_BAND_PROMPT = (
    "Bạn là công cụ OCR nguyên văn cho văn bản hành chính tiếng Việt. "
    "Chép nguyên văn toàn bộ chữ trong ảnh theo định dạng Markdown, giữ đúng dấu tiếng Việt, "
    "số ký hiệu, ngày tháng. Không tóm tắt, không giải thích, không bọc trong ```."
)

PADDLE_TASK_PROMPTS: dict[str, str] = {
    "ocr": "OCR:",
    "table": "Table Recognition:",
    "formula": "Formula Recognition:",
    "chart": "Chart Recognition:",
    "seal": "Seal Recognition:",
    "spotting": "Spotting:",
}


@dataclass
class ProcessOptions:
    page_range: str = ""
    mode: str = "auto"  # "auto" | "hybrid_grid_vlm" | "force_vlm"
    table_strategy: str = "lines"  # "lines" | "text"
    dpi: int = 180
    remove_red_stamp: bool = False
    vlm_table_format: str = "html_table"  # "html_table" | "markdown"
    vlm_base_url: str = ""
    vlm_api_key: str = ""
    vlm_model: str = ""
    paddle_task: str = "ocr"
    custom_prompt: str = ""

    @classmethod
    def from_dict(cls, raw: dict[str, Any] | None) -> ProcessOptions:
        raw = raw or {}
        dpi = int(raw.get("dpi", 180) or 180)
        dpi = max(100, min(300, dpi))
        mode = str(raw.get("mode", "auto"))
        if mode not in {"auto", "hybrid_grid_vlm", "force_vlm"}:
            mode = "auto"
        strategy = str(raw.get("table_strategy", "lines"))
        if strategy not in {"lines", "text"}:
            strategy = "lines"
        fmt = str(raw.get("vlm_table_format", "html_table"))
        if fmt not in {"html_table", "markdown"}:
            fmt = "html_table"
        paddle_task = str(raw.get("paddle_task", "ocr") or "ocr").strip().lower()
        if paddle_task not in PADDLE_TASK_PROMPTS:
            paddle_task = "ocr"
        return cls(
            page_range=str(raw.get("page_range", "") or "").strip(),
            mode=mode,
            table_strategy=strategy,
            dpi=dpi,
            remove_red_stamp=bool(raw.get("remove_red_stamp", False)),
            vlm_table_format=fmt,
            vlm_base_url=str(raw.get("vlm_base_url", "") or "").strip().rstrip("/"),
            vlm_api_key=str(raw.get("vlm_api_key", "") or "").strip(),
            vlm_model=str(raw.get("vlm_model", "") or "").strip(),
            paddle_task=paddle_task,
            custom_prompt=str(raw.get("custom_prompt", "") or "").strip(),
        )


def parse_page_range(spec: str, total_pages: int) -> list[int]:
    """Parse 1-based range string like '1-3, 5, 50-53' into sorted 0-based indices."""
    if total_pages <= 0:
        return []
    spec = (spec or "").strip()
    if not spec:
        return list(range(total_pages))
    selected: set[int] = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            bounds = part.split("-", 1)
            try:
                start = int(bounds[0].strip()) if bounds[0].strip() else 1
                end = int(bounds[1].strip()) if bounds[1].strip() else total_pages
            except ValueError:
                continue
            if start > end:
                start, end = end, start
            for p in range(max(1, start), min(total_pages, end) + 1):
                selected.add(p - 1)
        else:
            try:
                p = int(part)
            except ValueError:
                continue
            if 1 <= p <= total_pages:
                selected.add(p - 1)
    return sorted(selected) if selected else list(range(total_pages))


def _pil_to_data_url(img: Image.Image, fmt: str = "PNG") -> str:
    buf = io.BytesIO()
    if fmt == "JPEG":
        img.convert("RGB").save(buf, format="JPEG", quality=88, optimize=True)
        mime = "image/jpeg"
    else:
        img.save(buf, format="PNG", optimize=True)
        mime = "image/png"
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _render_pdf_page(page: pymupdf.Page, dpi: int, max_side: int = 1800) -> tuple[Image.Image, float]:
    scale = dpi / 72.0
    rect = page.rect
    est_max = max(rect.width * scale, rect.height * scale)
    if est_max > max_side and est_max > 0:
        scale *= max_side / est_max
    mat = pymupdf.Matrix(scale, scale)
    pix = page.get_pixmap(matrix=mat, colorspace=pymupdf.csRGB, alpha=False)
    img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    return img, scale


def compute_ink_density(img: Image.Image) -> float:
    """Fraction of pixels noticeably darker than near-white background (0..1)."""
    gray = np.asarray(img.convert("L"), dtype=np.uint8)
    if gray.size == 0:
        return 0.0
    return float(np.mean(gray < 210))


def suppress_red_stamp(img: Image.Image) -> Image.Image:
    """Suppress red/pink seal ink and push faint background to white while keeping dark text."""
    arr = np.asarray(img.convert("RGB"), dtype=np.int16)
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    # Detect dominant red ink (seals, red stamps, red signatures).
    is_red = (r - g > 38) & (r - b > 38) & (r > 95)
    # Dark text printed *under* the stamp has lower brightness across g/b channels.
    is_dark_under_red = is_red & (((g + b) / 2) < 95)
    is_pure_red_stamp = is_red & ~is_dark_under_red

    out = arr.copy()
    out[is_pure_red_stamp] = [255, 255, 255]
    # Strengthen dark characters caught beneath red ink.
    out[is_dark_under_red] = [28, 28, 28]

    # Mild grayscale contrast cleanup for faded scans.
    gray = (0.299 * out[:, :, 0] + 0.587 * out[:, :, 1] + 0.114 * out[:, :, 2]).astype(np.float32)
    gray = np.where(gray > 225, 255.0, np.clip((gray - 20) * 1.12, 0.0, 255.0))
    res = np.stack([gray, gray, gray], axis=-1).astype(np.uint8)
    return Image.fromarray(res, mode="RGB")


def analyze_text_font_health(text: str, font_names: list[str]) -> dict[str, Any]:
    non_ws = [c for c in text if not c.isspace()]
    total = len(non_ws)
    if total == 0:
        return {"char_count": 0, "suspect_ratio": 0.0, "vn_valid_ratio": 0.0, "legacy_font_hit": False}
    alpha_or_ext = [c for c in non_ws if c.isalpha() or ord(c) >= 128]
    denom = max(1, len(alpha_or_ext))
    suspect_count = sum(1 for c in non_ws if c in _TCVN3_SUSPECT_CHARS)
    vn_count = sum(1 for c in non_ws if c in _VN_VALID_CHARS)
    suspect_ratio = suspect_count / denom
    vn_valid_ratio = vn_count / denom
    legacy_font_hit = any(_LEGACY_FONT_NAME_RE.search(name or "") for name in font_names)
    vni_hits = len(_VNI_PATTERN.findall(text))
    return {
        "char_count": total,
        "suspect_ratio": round(suspect_ratio, 4),
        "vn_valid_ratio": round(vn_valid_ratio, 4),
        "legacy_font_hit": legacy_font_hit or (vni_hits >= 5 and suspect_ratio >= 0.01),
    }


def _clean_cell(val: Any) -> str:
    if val is None:
        return ""
    s = str(val).replace("\r\n", "\n").replace("\r", "\n")
    s = re.sub(r"[ \t]+\n", "\n", s)
    s = re.sub(r"\n+", " ", s)
    s = re.sub(r"\s{2,}", " ", s).strip()
    return s


def _normalize_table_rows(raw_rows: list[list[Any]]) -> tuple[list[list[str]], dict[str, Any]]:
    """Clean cells, drop completely empty rows, equalize column count, fill-forward header merges."""
    cleaned: list[list[str]] = []
    raw_col_counts: list[int] = []
    for row in raw_rows:
        if not row:
            continue
        raw_col_counts.append(len(row))
        vals = [_clean_cell(c) for c in row]
        if any(vals):
            cleaned.append(vals)
    if not cleaned:
        return [], {"rows": 0, "cols": 0, "col_mismatch": False, "merged_header_filled": 0}
    max_cols = max(len(r) for r in cleaned)
    col_mismatch = len(set(raw_col_counts)) > 1
    normalized = [r + [""] * (max_cols - len(r)) for r in cleaned]

    # Fill-forward merged cells in top header rows (up to 2 rows) if a cell is blank between text cells.
    merged_filled = 0
    if len(normalized) >= 2 and max_cols >= 2:
        first_row = normalized[0]
        if any(c == "" for c in first_row[1:]) and sum(1 for c in first_row if c) >= 1:
            last = first_row[0]
            for idx in range(1, max_cols):
                if first_row[idx] == "" and last:
                    first_row[idx] = last
                    merged_filled += 1
                elif first_row[idx]:
                    last = first_row[idx]

    return normalized, {
        "rows": len(normalized),
        "cols": max_cols,
        "col_mismatch": col_mismatch,
        "merged_header_filled": merged_filled,
    }


def _rows_to_markdown_table(rows: list[list[str]]) -> str:
    if not rows:
        return ""
    esc = lambda c: c.replace("|", "\\|")
    header = "| " + " | ".join(esc(c) for c in rows[0]) + " |"
    sep = "| " + " | ".join("---" for _ in rows[0]) + " |"
    body = ["| " + " | ".join(esc(c) for c in r) + " |" for r in rows[1:]]
    return "\n".join([header, sep, *body])


def _rows_to_html_table(rows: list[list[str]]) -> str:
    if not rows:
        return ""
    out = ['<table class="ocr-table">']
    out.append("<thead><tr>" + "".join(f"<th>{html.escape(c)}</th>" for c in rows[0]) + "</tr></thead>")
    if len(rows) > 1:
        out.append("<tbody>")
        for r in rows[1:]:
            out.append("<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in r) + "</tr>")
        out.append("</tbody>")
    out.append("</table>")
    return "\n".join(out)


def _draw_table_overlay(
    base_img: Image.Image,
    table_boxes: list[tuple[float, float, float, float]],
    cell_boxes: list[tuple[float, float, float, float]],
    scale: float,
) -> Image.Image:
    """Draw detected table boundaries (teal/green) and cell boxes (orange) onto page image."""
    overlay = Image.new("RGBA", base_img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for x0, y0, x1, y1 in cell_boxes:
        rect = (int(x0 * scale), int(y0 * scale), int(x1 * scale), int(y1 * scale))
        draw.rectangle(rect, fill=(191, 69, 32, 24), outline=(191, 69, 32, 180), width=1)
    for idx, (x0, y0, x1, y1) in enumerate(table_boxes, start=1):
        rect = (int(x0 * scale), int(y0 * scale), int(x1 * scale), int(y1 * scale))
        draw.rectangle(rect, outline=(15, 118, 110, 235), width=3)
        badge_x, badge_y = rect[0], max(0, rect[1] - 18)
        draw.rectangle((badge_x, badge_y, badge_x + 56, badge_y + 18), fill=(15, 118, 110, 235))
        draw.text((badge_x + 6, badge_y + 3), f"TBL {idx}", fill=(255, 255, 255, 255))
    return Image.alpha_composite(base_img.convert("RGBA"), overlay).convert("RGB")


def _extract_native_pdf_page(
    fitz_page: pymupdf.Page,
    plumber_page: pdfplumber.page.Page,
    base_img: Image.Image,
    scale: float,
    strategy: str,
) -> dict[str, Any]:
    """Extract prose + tables from a native Unicode PDF page and produce visual overlay."""
    if strategy == "text":
        t_settings = {
            "vertical_strategy": "text",
            "horizontal_strategy": "text",
            "intersection_tolerance": 6,
            "snap_tolerance": 4,
            "join_tolerance": 4,
        }
    else:
        t_settings = {
            "vertical_strategy": "lines",
            "horizontal_strategy": "lines",
            "snap_tolerance": 4,
            "join_tolerance": 4,
        }

    detected_tables = plumber_page.find_tables(table_settings=t_settings) or []
    # Fallback to PyMuPDF table finder if pdfplumber found nothing in lines mode.
    used_engine = f"pdfplumber:{strategy}"
    table_records: list[dict[str, Any]] = []
    table_boxes: list[tuple[float, float, float, float]] = []
    cell_boxes: list[tuple[float, float, float, float]] = []

    if detected_tables:
        for idx, t in enumerate(detected_tables, start=1):
            raw_rows = t.extract() or []
            norm_rows, meta = _normalize_table_rows(raw_rows)
            if not norm_rows:
                continue
            bbox = tuple(float(v) for v in t.bbox)
            table_boxes.append(bbox)  # type: ignore[arg-type]
            for c in t.cells:
                if c:
                    cell_boxes.append(tuple(float(v) for v in c))  # type: ignore[arg-type]
            table_records.append(
                {
                    "index": idx,
                    "bbox": [round(v, 1) for v in bbox],
                    "rows": norm_rows,
                    "meta": meta,
                    "markdown": _rows_to_markdown_table(norm_rows),
                    "html": _rows_to_html_table(norm_rows),
                }
            )
    else:
        try:
            ft = fitz_page.find_tables()
            if ft and ft.tables:
                used_engine = "pymupdf:find_tables"
                for idx, t in enumerate(ft.tables, start=1):
                    raw_rows = t.extract() or []
                    norm_rows, meta = _normalize_table_rows(raw_rows)
                    if not norm_rows:
                        continue
                    bbox = tuple(float(v) for v in t.bbox)
                    table_boxes.append(bbox)  # type: ignore[arg-type]
                    for r in t.rows:
                        for c in r.cells:
                            if c:
                                cell_boxes.append(tuple(float(v) for v in c))  # type: ignore[arg-type]
                    table_records.append(
                        {
                            "index": idx,
                            "bbox": [round(v, 1) for v in bbox],
                            "rows": norm_rows,
                            "meta": meta,
                            "markdown": _rows_to_markdown_table(norm_rows),
                            "html": _rows_to_html_table(norm_rows),
                        }
                    )
        except Exception:
            pass

    # Extract prose blocks outside table bboxes to avoid duplicating table text.
    prose_blocks: list[tuple[float, str]] = []
    for block in fitz_page.get_text("blocks"):
        bx0, by0, bx1, by1, btext, _bno, btype = block
        if btype != 0 or not (btext or "").strip():
            continue
        cx, cy = (bx0 + bx1) / 2.0, (by0 + by1) / 2.0
        inside_table = any(
            (tx0 - 2 <= cx <= tx1 + 2 and ty0 - 2 <= cy <= ty1 + 2)
            for tx0, ty0, tx1, ty1 in table_boxes
        )
        if not inside_table:
            cleaned = re.sub(r"[ \t]+", " ", btext).strip()
            prose_blocks.append((by0, cleaned))

    items: list[tuple[float, str]] = list(prose_blocks)
    for tbl in table_records:
        items.append((tbl["bbox"][1], tbl["markdown"]))
    items.sort(key=lambda pair: pair[0])

    markdown_text = "\n\n".join(part for _, part in items if part.strip())
    overlay_img = _draw_table_overlay(base_img, table_boxes, cell_boxes, scale) if table_boxes else None

    return {
        "markdown": markdown_text,
        "tables": table_records,
        "table_count": len(table_records),
        "engine": used_engine,
        "overlay_image": _pil_to_data_url(overlay_img, "PNG") if overlay_img else None,
    }


def _strip_code_fence(text: str) -> str:
    s = (text or "").strip()
    if s.startswith("```"):
        s = re.sub(r"^```[a-zA-Z0-9_-]*\s*\n?", "", s)
        s = re.sub(r"\n?```\s*$", "", s)
    return s.strip()


def _parse_markdown_or_html_tables_count(text: str) -> int:
    html_tables = len(re.findall(r"<table\b", text, flags=re.IGNORECASE))
    md_tables = len(re.findall(r"^\|.+\|\s*\n\|[\s:\-\|]+\|", text, flags=re.MULTILINE))
    return html_tables + md_tables


def check_vlm_health(base_url: str, api_key: str = "", timeout: int = 8) -> dict[str, Any]:
    url = base_url.rstrip("/")
    if not url:
        return {"ok": False, "error": "Chưa nhập URL endpoint VLM."}
    models_url = url if url.endswith("/models") else (f"{url}/models" if url.endswith("/v1") else f"{url}/v1/models")
    headers = {"Accept": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(models_url, headers=headers, method="GET")
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8", errors="replace"))
        ms = round((time.perf_counter() - t0) * 1000, 1)
        models = [m.get("id", "") for m in body.get("data", []) if isinstance(m, dict) and m.get("id")]
        return {"ok": True, "endpoint": models_url, "latency_ms": ms, "models": models}
    except Exception as exc:
        return {"ok": False, "endpoint": models_url, "error": f"{type(exc).__name__}: {exc}"}


def _is_paddleocr_vl(model_name: str) -> bool:
    return "paddleocr-vl" in (model_name or "").lower()


def _resolve_vlm_prompt(model_name: str, opts: ProcessOptions) -> tuple[str, bool]:
    is_paddle = _is_paddleocr_vl(model_name)
    if opts.custom_prompt:
        return opts.custom_prompt, is_paddle
    if is_paddle:
        return PADDLE_TASK_PROMPTS.get(opts.paddle_task, "OCR:"), True
    return (
        DEFAULT_PROMPT_HTML_TABLE if opts.vlm_table_format == "html_table" else DEFAULT_PROMPT_MARKDOWN,
        False,
    )


def _detect_repetition_loop(text: str) -> int | None:
    """Detect runaway trailing repetition loops (e.g. '<td></td>' x20, '||||' x20, or repeated blocks).

    Returns the trim index keeping at most 2 repetitions, or None if no loop is found.
    """
    n = len(text)
    if n < 80:
        return None
    tail_len = min(n, 1200)
    offset = n - tail_len
    tail = text[offset:]
    # Check short units (4..60 chars) repeated >= 20 consecutive times at the tail
    m_short = re.search(r"(.{4,60}?)\1{19,}$", tail, flags=re.DOTALL)
    if m_short:
        unit = m_short.group(1)
        return offset + m_short.start() + len(unit) * 2
    # Check medium blocks (40..160 chars) repeated >= 4 consecutive times at the tail
    m_block = re.search(r"(.{40,160}?)\1{3,}$", tail, flags=re.DOTALL)
    if m_block:
        unit = m_block.group(1)
        return offset + m_block.start() + len(unit) * 2
    return None


def _call_vlm_raw(
    img: Image.Image,
    opts: ProcessOptions,
    prompt: str,
    max_tokens: int = 3072,
    img_format: str = "JPEG",
) -> tuple[str, dict[str, Any]]:
    """Send an image + prompt to any OpenAI-compatible Vision endpoint (SSE streaming with loop guard)."""
    base = opts.vlm_base_url.rstrip("/")
    if not base:
        raise ValueError("Chưa cấu hình URL endpoint VLM.")
    chat_url = base if base.endswith("/chat/completions") else (
        f"{base}/chat/completions" if base.endswith("/v1") else f"{base}/v1/chat/completions"
    )
    model_id = opts.vlm_model or "Qwen/Qwen2.5-VL-7B-Instruct-AWQ"
    is_paddle = _is_paddleocr_vl(model_id)
    img_url = _pil_to_data_url(img, img_format)
    content_parts = (
        [
            {"type": "image_url", "image_url": {"url": img_url}},
            {"type": "text", "text": prompt},
        ]
        if is_paddle
        else [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": img_url}},
        ]
    )
    payload = {
        "model": model_id,
        "temperature": 0,
        "max_tokens": max_tokens,
        "stream": True,
        "messages": [
            {
                "role": "user",
                "content": content_parts,
            }
        ],
    }
    data = json.dumps(payload).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Accept": "text/event-stream, application/json",
    }
    if opts.vlm_api_key:
        headers["Authorization"] = f"Bearer {opts.vlm_api_key}"
    req = urllib.request.Request(chat_url, data=data, headers=headers, method="POST")
    t0 = time.perf_counter()
    is_sse = False
    truncated_loop = False
    resp_model = payload["model"]
    usage: Any = None
    chunks: list[str] = []
    try:
        resp = urllib.request.urlopen(req, timeout=180)
        try:
            ctype = (resp.headers.get("Content-Type", "") or "").lower()
            if "text/event-stream" in ctype:
                is_sse = True
                acc_len = 0
                chunk_count = 0
                for raw_line in resp:
                    line = raw_line.decode("utf-8", errors="replace").strip()
                    if not line or line.startswith(":"):
                        continue
                    if not line.startswith("data:"):
                        continue
                    data_str = line[5:].strip()
                    if data_str == "[DONE]":
                        break
                    try:
                        evt = json.loads(data_str)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(evt, dict):
                        if evt.get("model"):
                            resp_model = evt["model"]
                        if evt.get("usage"):
                            usage = evt["usage"]
                        choices = evt.get("choices") or []
                        if choices:
                            delta = choices[0].get("delta") or {}
                            piece = delta.get("content")
                            if isinstance(piece, list):
                                piece = "".join(p.get("text", "") for p in piece if isinstance(p, dict))
                            if piece:
                                s_piece = str(piece)
                                chunks.append(s_piece)
                                acc_len += len(s_piece)
                                chunk_count += 1
                                if chunk_count % 20 == 0 and acc_len > 200:
                                    joined = "".join(chunks)
                                    cut = _detect_repetition_loop(joined)
                                    if cut is not None:
                                        chunks = [joined[:cut]]
                                        truncated_loop = True
                                        break
                content_str = "".join(chunks)
            else:
                raw = json.loads(resp.read().decode("utf-8", errors="replace"))
                resp_model = raw.get("model", payload["model"])
                usage = raw.get("usage")
                content_obj = raw["choices"][0]["message"]["content"]
                if isinstance(content_obj, list):
                    content_obj = "\n".join(p.get("text", "") for p in content_obj if isinstance(p, dict))
                content_str = str(content_obj)
                cut = _detect_repetition_loop(content_str)
                if cut is not None:
                    content_str = content_str[:cut]
                    truncated_loop = True
        finally:
            resp.close()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:400]
        raise RuntimeError(f"HTTP {exc.code}: {detail}") from exc
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
    return _strip_code_fence(content_str), {
        "endpoint": chat_url,
        "model": resp_model,
        "prompt_used": prompt[:120],
        "latency_ms": elapsed_ms,
        "usage": usage,
        "streamed": is_sse,
        "truncated_loop": truncated_loop,
    }


def call_vlm_ocr(img: Image.Image, opts: ProcessOptions) -> tuple[str, dict[str, Any]]:
    """Send page image to any OpenAI-compatible Vision endpoint (vLLM / Ollama / API)."""
    model_id = opts.vlm_model or "Qwen/Qwen2.5-VL-7B-Instruct-AWQ"
    prompt, _ = _resolve_vlm_prompt(model_id, opts)
    return _call_vlm_raw(img, opts, prompt, max_tokens=3072)


# ── Pure-NumPy Geometric Grid Detector & Hybrid Cell OCR ─────────────────────
def _sliding_window_sum_axis1(mask: np.ndarray, k: int) -> np.ndarray:
    if k <= 1:
        return mask.astype(np.int32)
    h, _w = mask.shape
    pad_left = (k - 1) // 2
    pad_right = k // 2
    padded = np.pad(mask.astype(np.int32), ((0, 0), (pad_left, pad_right)), mode="constant", constant_values=0)
    cs = np.concatenate([np.zeros((h, 1), dtype=np.int32), np.cumsum(padded, axis=1)], axis=1)
    return cs[:, k:] - cs[:, :-k]


def _dilate_1d(mask: np.ndarray, k: int, axis: int) -> np.ndarray:
    if k <= 1:
        return mask
    if axis == 0:
        return (_sliding_window_sum_axis1(mask.T, k) > 0).T
    return _sliding_window_sum_axis1(mask, k) > 0


def _erode_1d(mask: np.ndarray, k: int, axis: int) -> np.ndarray:
    if k <= 1:
        return mask
    if axis == 0:
        return (_sliding_window_sum_axis1(mask.T, k) == k).T
    return _sliding_window_sum_axis1(mask, k) == k


def _cluster_indices(indices: np.ndarray, max_gap: int = 8) -> list[int]:
    if len(indices) == 0:
        return []
    sorted_idx = np.sort(indices)
    clusters: list[list[int]] = [[int(sorted_idx[0])]]
    for val in sorted_idx[1:]:
        v = int(val)
        if v - clusters[-1][-1] <= max_gap:
            clusters[-1].append(v)
        else:
            clusters.append([v])
    coords = [int(round(float(np.median(c)))) for c in clusters]
    merged: list[int] = [coords[0]]
    for c in coords[1:]:
        if c - merged[-1] < 14:
            merged[-1] = int(round((merged[-1] + c) / 2.0))
        else:
            merged.append(c)
    return merged


def _find_true_runs(mask_1d: np.ndarray, max_bridge_gap: int = 6) -> list[tuple[int, int]]:
    idxs = np.where(mask_1d)[0]
    if len(idxs) == 0:
        return []
    runs: list[tuple[int, int]] = []
    start = int(idxs[0])
    prev = int(idxs[0])
    for v in idxs[1:]:
        vi = int(v)
        if vi - prev <= max_bridge_gap + 1:
            prev = vi
        else:
            runs.append((start, prev + 1))
            start = vi
            prev = vi
    runs.append((start, prev + 1))
    return runs


def detect_grid_tables_from_image(img: Image.Image) -> list[dict[str, Any]]:
    """Detect ruled tables and reconstruct merged cells (rowspan/colspan) using pure NumPy."""
    gray = np.asarray(img.convert("L"))
    h_img, w_img = gray.shape
    thresh = min(218, max(185, int(np.percentile(gray, 90)) - 22))
    dark = gray < thresh

    # Horizontal & vertical line masks tolerating ~1-2 deg scan skew without bridging bold letters
    h_bridged = dark | (np.roll(dark, 1, axis=1) & np.roll(dark, -1, axis=1))
    dark_h_prep = _dilate_1d(h_bridged, 3, axis=0)
    h_kernel = max(55, int(w_img * 0.055))
    h_lines = _dilate_1d(_erode_1d(dark_h_prep, h_kernel, axis=1), h_kernel, axis=1)

    v_bridged = dark | (np.roll(dark, 1, axis=0) & np.roll(dark, -1, axis=0))
    dark_v_prep = _dilate_1d(v_bridged, 3, axis=1)
    v_kernel = max(36, int(h_img * 0.016))
    v_lines = _dilate_1d(_erode_1d(dark_v_prep, v_kernel, axis=0), v_kernel, axis=0)

    row_active = (h_lines | v_lines).sum(axis=1) >= 6
    bands = _find_true_runs(row_active, max_bridge_gap=6)
    tables: list[dict[str, Any]] = []

    for by0, by1 in bands:
        if by1 - by0 < max(60, int(h_img * 0.06)):
            continue
        col_active = (h_lines[by0:by1].sum(axis=0) >= 2) | (v_lines[by0:by1].sum(axis=0) >= 20)
        xs_active = np.where(col_active)[0]
        if len(xs_active) == 0:
            continue
        bx0 = int(xs_active[0])
        bx1 = int(xs_active[-1]) + 1
        if bx1 - bx0 < max(150, int(w_img * 0.30)):
            continue
        h_sub = h_lines[by0:by1, bx0:bx1]
        v_sub = v_lines[by0:by1, bx0:bx1]
        if int((h_sub & v_sub).sum()) < 4:
            continue

        tbl_h = by1 - by0
        tbl_w = bx1 - bx0
        ys = _cluster_indices(np.where(h_sub.sum(axis=1) >= max(25, int(tbl_w * 0.05)))[0])
        xs = _cluster_indices(np.where(v_sub.sum(axis=0) >= max(25, int(tbl_h * 0.05)))[0])
        if len(ys) < 3 or len(xs) < 3:
            continue

        n_rows = len(ys) - 1
        n_cols = len(xs) - 1

        # Union-Find over atomic grid cells (r, c)
        parent = list(range(n_rows * n_cols))

        def _find(u: int) -> int:
            while parent[u] != u:
                parent[u] = parent[parent[u]]
                u = parent[u]
            return u

        def _union(u: int, v: int) -> None:
            ru, rv = _find(u), _find(v)
            if ru != rv:
                parent[rv] = ru

        for r in range(n_rows):
            y_a = ys[r] + 4
            y_b = ys[r + 1] - 4
            if y_b <= y_a:
                y_a, y_b = ys[r], ys[r + 1]
            for c in range(n_cols - 1):
                x = xs[c + 1]
                strip = v_sub[y_a:y_b, max(0, x - 4):min(tbl_w, x + 5)]
                if strip.size == 0 or float(strip.any(axis=1).mean()) < 0.60:
                    _union(r * n_cols + c, r * n_cols + (c + 1))

        for r in range(n_rows - 1):
            y = ys[r + 1]
            for c in range(n_cols):
                x_a = xs[c] + 4
                x_b = xs[c + 1] - 4
                if x_b <= x_a:
                    x_a, x_b = xs[c], xs[c + 1]
                strip = h_sub[max(0, y - 4):min(tbl_h, y + 5), x_a:x_b]
                if strip.size == 0 or float(strip.any(axis=0).mean()) < 0.60:
                    _union(r * n_cols + c, (r + 1) * n_cols + c)

        groups: dict[int, list[tuple[int, int]]] = {}
        for r in range(n_rows):
            for c in range(n_cols):
                groups.setdefault(_find(r * n_cols + c), []).append((r, c))

        cells: list[dict[str, Any]] = []
        for members in groups.values():
            r0 = min(r for r, _ in members)
            r1 = max(r for r, _ in members)
            c0 = min(c for _, c in members)
            c1 = max(c for _, c in members)
            cells.append(
                {
                    "r0": r0,
                    "c0": c0,
                    "r1": r1,
                    "c1": c1,
                    "rowspan": r1 - r0 + 1,
                    "colspan": c1 - c0 + 1,
                    "bbox": (bx0 + xs[c0], by0 + ys[r0], bx0 + xs[c1 + 1], by0 + ys[r1 + 1]),
                }
            )
        cells.sort(key=lambda cell: (cell["r0"], cell["c0"]))
        tables.append(
            {
                "index": len(tables) + 1,
                "bbox": (bx0 + xs[0], by0 + ys[0], bx0 + xs[-1], by0 + ys[-1]),
                "rows": n_rows,
                "cols": n_cols,
                "cells": cells,
            }
        )

    tables.sort(key=lambda t: t["bbox"][1])
    for idx, t in enumerate(tables, start=1):
        t["index"] = idx
    return tables


def _draw_grid_overlay(base_img: Image.Image, grid_tables: list[dict[str, Any]]) -> Image.Image:
    overlay = Image.new("RGBA", base_img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for t in grid_tables:
        for cell in t["cells"]:
            bbox = cell["bbox"]
            is_merged = cell["rowspan"] > 1 or cell["colspan"] > 1
            if is_merged:
                draw.rectangle(bbox, fill=(217, 119, 6, 30), outline=(217, 119, 6, 220), width=3)
                tag = f"{cell['rowspan']}x{cell['colspan']}"
                tx, ty = bbox[0] + 2, bbox[1] + 2
                draw.rectangle((tx, ty, tx + 34, ty + 14), fill=(217, 119, 6, 220))
                draw.text((tx + 4, ty + 1), tag, fill=(255, 255, 255, 255))
            else:
                draw.rectangle(bbox, outline=(31, 94, 170, 175), width=2)
        tb = t["bbox"]
        draw.rectangle(tb, outline=(15, 118, 110, 235), width=4)
        bx, by = tb[0], max(0, tb[1] - 20)
        draw.rectangle((bx, by, bx + 110, by + 20), fill=(15, 118, 110, 235))
        draw.text((bx + 6, by + 3), f"GRID #{t['index']} {t['rows']}x{t['cols']}", fill=(255, 255, 255, 255))
    return Image.alpha_composite(base_img.convert("RGBA"), overlay).convert("RGB")


def _prepare_cell_crop_with_meta(
    img: Image.Image,
    bbox: tuple[int, int, int, int],
    gray: np.ndarray,
) -> tuple[Image.Image, int, int] | None:
    x0, y0, x1, y1 = bbox
    w, h = x1 - x0, y1 - y0
    if w <= 8 or h <= 8:
        return None
    pad = max(3, min(6, min(w, h) // 10))
    cx0, cy0, cx1, cy1 = x0 + pad, y0 + pad, x1 - pad, y1 - pad
    if cx1 <= cx0 + 2 or cy1 <= cy0 + 2:
        return None
    patch_gray = gray[cy0:cy1, cx0:cx1]
    ink_mask = patch_gray < 190
    if float(ink_mask.mean()) < 0.003:
        return None
    ys_ink, xs_ink = np.where(ink_mask)
    if len(ys_ink) == 0 or len(xs_ink) == 0:
        return None
    ink_w = int(xs_ink.max()) - int(xs_ink.min()) + 1
    ink_h = int(ys_ink.max()) - int(ys_ink.min()) + 1
    patch_h, patch_w = patch_gray.shape
    margin = 8
    tx0 = max(0, int(xs_ink.min()) - margin)
    ty0 = max(0, int(ys_ink.min()) - margin)
    tx1 = min(patch_w, int(xs_ink.max()) + 1 + margin)
    ty1 = min(patch_h, int(ys_ink.max()) + 1 + margin)
    crop = img.crop((cx0 + tx0, cy0 + ty0, cx0 + tx1, cy0 + ty1)).convert("RGB")
    cw, ch = crop.size
    min_dim = min(cw, ch)
    if min_dim < 96:
        scale_up = min(3.0, 110.0 / max(1, min_dim))
        max_dim = max(cw, ch)
        if max_dim * scale_up > 1200:
            scale_up = max(1.0, 1200.0 / max(1, max_dim))
        crop = crop.resize((max(1, int(round(cw * scale_up))), max(1, int(round(ch * scale_up)))), Image.Resampling.LANCZOS)
    # Gentle contrast boost so tiny/faint digits (1, 2, 3, ...) stay crisp on pure white
    c_arr = np.asarray(crop.convert("L"), dtype=np.float32)
    c_arr = np.where(c_arr > 220, 255.0, np.clip((c_arr - 25.0) * 1.25, 0.0, 255.0)).astype(np.uint8)
    crop = Image.fromarray(np.stack([c_arr, c_arr, c_arr], axis=-1), mode="RGB")
    border = 16
    canvas_w = max(112, crop.width + border * 2)
    canvas_h = max(84, crop.height + border * 2)
    canvas = Image.new("RGB", (canvas_w, canvas_h), (255, 255, 255))
    paste_x = (canvas_w - crop.width) // 2
    paste_y = (canvas_h - crop.height) // 2
    canvas.paste(crop, (paste_x, paste_y))
    return canvas, ink_w, ink_h


def _prepare_cell_crop(img: Image.Image, bbox: tuple[int, int, int, int], gray: np.ndarray) -> Image.Image | None:
    res = _prepare_cell_crop_with_meta(img, bbox, gray)
    return res[0] if res is not None else None


def _build_html_table_from_grid(table: dict[str, Any], cell_texts: dict[tuple[int, int], str]) -> str:
    n_rows = table["rows"]
    n_cols = table["cols"]
    # Fixed-point closure so no rowspan inside <thead> can ever cross into <tbody>
    header_rows = 1
    while True:
        next_end = max((c["r1"] + 1 for c in table["cells"] if c["r0"] < header_rows), default=header_rows)
        if next_end <= header_rows:
            break
        header_rows = next_end
    cell_by_origin = {(c["r0"], c["c0"]): c for c in table["cells"]}
    covered = [[False] * n_cols for _ in range(n_rows)]

    def _emit_row(r: int, is_header: bool) -> str:
        tag = "th" if is_header else "td"
        parts = ["<tr>"]
        for c in range(n_cols):
            if covered[r][c]:
                continue
            cell = cell_by_origin.get((r, c))
            if cell is None:
                covered[r][c] = True
                parts.append(f"<{tag}></{tag}>")
                continue
            rs, cs = cell["rowspan"], cell["colspan"]
            for rr in range(cell["r0"], min(n_rows, cell["r1"] + 1)):
                for cc in range(cell["c0"], min(n_cols, cell["c1"] + 1)):
                    covered[rr][cc] = True
            attrs = []
            if cs > 1:
                attrs.append(f'colspan="{cs}"')
            if rs > 1:
                attrs.append(f'rowspan="{rs}"')
            attr_str = (" " + " ".join(attrs)) if attrs else ""
            raw_txt = (cell_texts.get((r, c), "") or "").strip()
            safe_txt = html.escape(raw_txt).replace("\n", "<br>")
            parts.append(f"<{tag}{attr_str}>{safe_txt}</{tag}>")
        parts.append("</tr>")
        return "".join(parts)

    if header_rows >= n_rows:
        out = ["<table>", "<tbody>"]
        for r in range(n_rows):
            out.append(_emit_row(r, False))
        out.append("</tbody>", )
        out.append("</table>")
        return "\n".join(out)

    out = ["<table>", "<thead>"]
    for r in range(header_rows):
        out.append(_emit_row(r, True))
    out.append("</thead>")
    out.append("<tbody>")
    for r in range(header_rows, n_rows):
        out.append(_emit_row(r, False))
    out.append("</tbody>")
    out.append("</table>")
    return "\n".join(out)


def _extract_hybrid_grid_vlm(
    target_img: Image.Image,
    opts: ProcessOptions,
    grid_tables: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    if grid_tables is None:
        grid_tables = detect_grid_tables_from_image(target_img)
    overlay_img = _draw_grid_overlay(target_img, grid_tables) if grid_tables else None
    overlay_url = _pil_to_data_url(overlay_img, "PNG") if overlay_img else None

    if not grid_tables:
        md, vlm_meta = call_vlm_ocr(target_img, opts)
        return {
            "markdown": md,
            "tables": [],
            "table_count": _parse_markdown_or_html_tables_count(md),
            "overlay_image": None,
            "ocr_method": f"vlm:{vlm_meta.get('model', 'unknown')} (fallback: no grid)",
            "vlm_meta": vlm_meta,
            "extra_warnings": [
                {
                    "level": "info",
                    "code": "grid_fallback",
                    "message": "Không phát hiện bảng kẻ ô rõ nét — tự chuyển về VLM toàn trang.",
                }
            ],
        }

    gray = np.asarray(target_img.convert("L"))
    w_img, h_img = target_img.size
    model_id = opts.vlm_model or "Qwen/Qwen2.5-VL-7B-Instruct-AWQ"
    is_paddle = _is_paddleocr_vl(model_id)
    cell_prompt = "OCR:" if is_paddle else CELL_OCR_PROMPT
    band_prompt = "OCR:" if is_paddle else PROSE_BAND_PROMPT

    cell_jobs: list[tuple[int, int, int, Image.Image, int, int]] = []
    total_cells = 0
    for t in grid_tables:
        for cell in t["cells"]:
            total_cells += 1
            res = _prepare_cell_crop_with_meta(target_img, cell["bbox"], gray)
            if res is not None:
                crop, ink_w, ink_h = res
                cell_jobs.append((t["index"], cell["r0"], cell["c0"], crop, ink_w, ink_h))

    if len(cell_jobs) > 160:
        md, vlm_meta = call_vlm_ocr(target_img, opts)
        return {
            "markdown": md,
            "tables": [],
            "table_count": _parse_markdown_or_html_tables_count(md),
            "overlay_image": overlay_url,
            "ocr_method": f"vlm:{vlm_meta.get('model', 'unknown')} (fallback: >160 ô)",
            "vlm_meta": vlm_meta,
            "extra_warnings": [
                {
                    "level": "info",
                    "code": "grid_too_many_cells",
                    "message": f"Bảng có {len(cell_jobs)} ô chứa chữ (>160) — tự chuyển về VLM toàn trang để tránh quá chậm.",
                }
            ],
        }

    # Build prose bands above, between, and below detected tables (excluding borders & blank margins)
    prose_bands: list[tuple[int, int, Image.Image]] = []
    raw_ranges: list[tuple[int, int]] = []
    cursor_y = 0
    for t in grid_tables:
        ty0, ty1 = t["bbox"][1], t["bbox"][3]
        raw_ranges.append((cursor_y, ty0))
        cursor_y = max(cursor_y, ty1)
    raw_ranges.append((cursor_y, h_img))

    for raw_y0, raw_y1 in raw_ranges:
        y_a = raw_y0 + (8 if raw_y0 > 0 else 4)
        y_b = raw_y1 - (8 if raw_y1 < h_img else 4)
        if y_b - y_a < 40:
            continue
        x_a = 8
        x_b = max(9, w_img - 8)
        band_mask = gray[y_a:y_b, x_a:x_b] < 185
        dark_px = int(band_mask.sum())
        if float(band_mask.mean()) < 0.0025 or dark_px < 250:
            continue
        row_counts = band_mask.sum(axis=1)
        active_rows = np.where(row_counts >= 12)[0]
        if len(active_rows) == 0:
            continue
        crop_y0 = max(y_a, y_a + int(active_rows[0]) - 12)
        crop_y1 = min(y_b, y_a + int(active_rows[-1]) + 13)
        if crop_y1 - crop_y0 < 16:
            continue
        prose_bands.append((crop_y0, crop_y1, target_img.crop((0, crop_y0, w_img, crop_y1)).convert("RGB")))

    cell_texts_by_table: dict[int, dict[tuple[int, int], str]] = {t["index"]: {} for t in grid_tables}
    band_texts: dict[int, str] = {}
    used_model = model_id
    total_calls = 0

    def _ocr_cell(crop_img: Image.Image, ink_w: int, ink_h: int) -> tuple[str, dict[str, Any], int]:
        is_tiny = ink_w < 50 and ink_h < 30
        max_tok = 24 if is_tiny else (96 if (ink_w < 140 and ink_h < 70) else 256)
        txt, meta = _call_vlm_raw(crop_img, opts, cell_prompt, max_tok, img_format="PNG")
        txt_s = txt.strip()
        calls = 1
        suspicious = _is_vlm_refusal(txt_s) or (is_tiny and len(txt_s) > 20)
        if suspicious:
            if not is_paddle:
                txt2, meta2 = _call_vlm_raw(crop_img, opts, CELL_OCR_FALLBACK_PROMPT, 24, img_format="PNG")
                txt2_s = txt2.strip()
                calls += 1
                meta = meta2
                txt_s = "" if (_is_vlm_refusal(txt2_s) or (is_tiny and len(txt2_s) > 20)) else txt2_s
            else:
                txt_s = ""
        return txt_s, meta, calls

    with ThreadPoolExecutor(max_workers=6) as pool:
        f_cells = {
            pool.submit(_ocr_cell, crop, ink_w, ink_h): (ti, r0, c0)
            for ti, r0, c0, crop, ink_w, ink_h in cell_jobs
        }
        f_bands = {
            pool.submit(_call_vlm_raw, b_img, opts, band_prompt, 2048): by0
            for by0, _by1, b_img in prose_bands
        }
        for fut, (ti, r0, c0) in f_cells.items():
            txt, meta, calls = fut.result()
            used_model = meta.get("model", used_model)
            cell_texts_by_table[ti][(r0, c0)] = txt
            total_calls += calls
        for fut, by0 in f_bands.items():
            txt, meta = fut.result()
            used_model = meta.get("model", used_model)
            clean_band = "" if _is_vlm_refusal(txt) else txt.strip()
            band_texts[by0] = clean_band
            total_calls += 1

    # Stitch prose bands and HTML tables in top-to-bottom order
    blocks: list[tuple[int, str]] = []
    for by0, txt in band_texts.items():
        if txt:
            blocks.append((by0, txt))
    tables_meta: list[dict[str, Any]] = []
    for t in grid_tables:
        t_html = _build_html_table_from_grid(t, cell_texts_by_table[t["index"]])
        blocks.append((t["bbox"][1], t_html))
        merged_count = sum(1 for c in t["cells"] if c["rowspan"] > 1 or c["colspan"] > 1)
        non_empty_count = sum(1 for ti, _r, _c, _img, _iw, _ih in cell_jobs if ti == t["index"])
        tables_meta.append(
            {
                "index": t["index"],
                "bbox": list(t["bbox"]),
                "meta": {
                    "rows": t["rows"],
                    "cols": t["cols"],
                    "total_cells": len(t["cells"]),
                    "non_empty_cells": non_empty_count,
                    "merged_cells": merged_count,
                    "col_mismatch": False,
                },
            }
        )
    blocks.sort(key=lambda item: item[0])
    markdown_text = "\n\n".join(part for _, part in blocks if part.strip())
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
    return {
        "markdown": markdown_text,
        "tables": tables_meta,
        "table_count": len(grid_tables),
        "overlay_image": overlay_url,
        "ocr_method": f"hybrid_grid+vlm:{used_model} ({len(cell_jobs)}/{total_cells} ô)",
        "vlm_meta": {
            "model": used_model,
            "mode": "hybrid_grid_vlm",
            "vlm_calls": total_calls,
            "cell_calls": len(cell_jobs),
            "band_calls": len(prose_bands),
            "prompt_used": cell_prompt[:120],
            "latency_ms": elapsed_ms,
        },
        "extra_warnings": [],
    }


def qc_check_page(
    text: str,
    page_type: str,
    ink_density: float,
    tables: list[dict[str, Any]],
    font_health: dict[str, Any],
) -> list[dict[str, str]]:
    warnings: list[dict[str, str]] = []
    if page_type == "LEGACY_FONT_OCR":
        warnings.append(
            {
                "level": "warn",
                "code": "legacy_font",
                "message": f"Phát hiện dấu hiệu lỗi font cũ TCVN3/VNI (tỷ lệ ký tự nghi ngờ: {font_health['suspect_ratio']:.1%}).",
            }
        )
    for t in tables:
        if t.get("meta", {}).get("col_mismatch"):
            warnings.append(
                {
                    "level": "warn",
                    "code": "table_col_mismatch",
                    "message": f"Bảng #{t['index']} có số cột không đồng đều giữa các hàng — cần soi khung bảng.",
                }
            )
        if t.get("meta", {}).get("merged_header_filled", 0) > 0:
            warnings.append(
                {
                    "level": "info",
                    "code": "merged_header_filled",
                    "message": f"Bảng #{t['index']}: đã tự điền tiếp {t['meta']['merged_header_filled']} ô tiêu đề gộp ở hàng đầu.",
                }
            )
    if ink_density > 0.04 and len(text.strip()) < 120 and page_type in {"SCANNED_OCR", "LEGACY_FONT_OCR"}:
        warnings.append(
            {
                "level": "error",
                "code": "low_text_for_ink",
                "message": f"Trang dày nét mực ({ink_density:.1%}) nhưng text thu được rất ít ({len(text.strip())} ký tự).",
            }
        )
    lines = [ln.strip() for ln in text.splitlines() if len(ln.strip()) >= 12]
    if lines:
        counts = Counter(lines)
        most_common_line, freq = counts.most_common(1)[0]
        if freq > 3:
            warnings.append(
                {
                    "level": "error",
                    "code": "repeated_line",
                    "message": f"Phát hiện dòng lặp {freq} lần: “{most_common_line[:60]}” — nghi ngờ OCR lặp.",
                }
            )
    return warnings


def _render_content_html(markdown_text: str) -> str:
    if not markdown_text.strip():
        return '<p class="empty-hint">Chưa có nội dung bóc tách.</p>'
    return _MD.render(markdown_text)


def _process_pdf(data: bytes, filename: str, sha256: str, opts: ProcessOptions) -> dict[str, Any]:
    doc = pymupdf.open(stream=data, filetype="pdf")
    total_pages = len(doc)
    indices = parse_page_range(opts.page_range, total_pages)
    pages_out: list[dict[str, Any]] = []

    with pdfplumber.open(io.BytesIO(data)) as plumber_doc:
        for idx in indices:
            t_page = time.perf_counter()
            fitz_page = doc[idx]
            plumber_page = plumber_doc.pages[idx]
            page_no = idx + 1

            base_img, scale = _render_pdf_page(fitz_page, opts.dpi)
            ink_density = compute_ink_density(base_img)
            cleaned_img = suppress_red_stamp(base_img) if opts.remove_red_stamp else None

            raw_text = fitz_page.get_text("text") or ""
            font_names = [f[3] for f in (fitz_page.get_fonts() or []) if len(f) >= 4]
            font_health = analyze_text_font_health(raw_text, font_names)

            # Page-level classification
            if font_health["char_count"] < 25 or (ink_density > 0.03 and font_health["char_count"] < 60):
                page_type = "SCANNED_OCR"
            elif font_health["legacy_font_hit"] or font_health["suspect_ratio"] > 0.06:
                page_type = "LEGACY_FONT_OCR"
            else:
                page_type = "NATIVE_TEXT"

            tables: list[dict[str, Any]] = []
            overlay_image: str | None = None
            ocr_method = "none"
            markdown_text = ""
            vlm_meta: dict[str, Any] | None = None
            table_count = 0
            needs_vlm = opts.mode in {"force_vlm", "hybrid_grid_vlm"} or page_type in {"SCANNED_OCR", "LEGACY_FONT_OCR"}
            extra_warnings: list[dict[str, str]] = []

            if not needs_vlm:
                native = _extract_native_pdf_page(fitz_page, plumber_page, base_img, scale, opts.table_strategy)
                markdown_text = native["markdown"]
                tables = native["tables"]
                table_count = native["table_count"]
                overlay_image = native["overlay_image"]
                ocr_method = native["engine"]
                if table_count > 0:
                    page_type = "NATIVE_TABLE"
            elif opts.mode == "hybrid_grid_vlm":
                target_img = cleaned_img if cleaned_img is not None else base_img
                if opts.vlm_base_url:
                    try:
                        hyb = _extract_hybrid_grid_vlm(target_img, opts)
                        markdown_text = hyb["markdown"]
                        tables = hyb["tables"]
                        table_count = hyb["table_count"]
                        overlay_image = hyb["overlay_image"]
                        ocr_method = hyb["ocr_method"]
                        vlm_meta = hyb["vlm_meta"]
                        extra_warnings = hyb.get("extra_warnings", [])
                    except Exception as exc:
                        ocr_method = "vlm_error"
                        markdown_text = f"> **Lỗi gọi Hybrid Grid + VLM OCR:** {exc}"
                else:
                    grid_tables = detect_grid_tables_from_image(target_img)
                    if grid_tables:
                        overlay_image = _pil_to_data_url(_draw_grid_overlay(target_img, grid_tables), "PNG")
                        table_count = len(grid_tables)
                        tables = [
                            {
                                "index": t["index"],
                                "bbox": list(t["bbox"]),
                                "meta": {
                                    "rows": t["rows"],
                                    "cols": t["cols"],
                                    "total_cells": len(t["cells"]),
                                    "merged_cells": sum(1 for c in t["cells"] if c["rowspan"] > 1 or c["colspan"] > 1),
                                    "col_mismatch": False,
                                },
                            }
                            for t in grid_tables
                        ]
                    ocr_method = "awaiting_vlm"
                    markdown_text = ""
            elif opts.vlm_base_url:
                target_img = cleaned_img if cleaned_img is not None else base_img
                try:
                    if opts.mode == "auto":
                        grid_tables = detect_grid_tables_from_image(target_img)
                        if grid_tables:
                            hyb = _extract_hybrid_grid_vlm(target_img, opts, grid_tables=grid_tables)
                            markdown_text = hyb["markdown"]
                            tables = hyb["tables"]
                            table_count = hyb["table_count"]
                            overlay_image = hyb["overlay_image"]
                            ocr_method = hyb["ocr_method"]
                            vlm_meta = hyb["vlm_meta"]
                            extra_warnings = hyb.get("extra_warnings", [])
                        else:
                            markdown_text, vlm_meta = call_vlm_ocr(target_img, opts)
                            ocr_method = f"vlm:{vlm_meta.get('model', 'unknown')}"
                            table_count = _parse_markdown_or_html_tables_count(markdown_text)
                    else:
                        markdown_text, vlm_meta = call_vlm_ocr(target_img, opts)
                        ocr_method = f"vlm:{vlm_meta.get('model', 'unknown')}"
                        table_count = _parse_markdown_or_html_tables_count(markdown_text)
                except Exception as exc:
                    ocr_method = "vlm_error"
                    markdown_text = f"> **Lỗi gọi VLM OCR:** {exc}"
            else:
                ocr_method = "awaiting_vlm"
                markdown_text = ""

            if vlm_meta and vlm_meta.get("truncated_loop"):
                extra_warnings.append(
                    {
                        "level": "warn",
                        "code": "vlm_loop_truncated",
                        "message": "Đã phát hiện và tự cắt vòng lặp vô hạn khi VLM sinh nội dung (tránh timeout 524).",
                    }
                )
            warnings = extra_warnings + qc_check_page(markdown_text, page_type, ink_density, tables, font_health)
            if ocr_method == "awaiting_vlm":
                warnings.insert(
                    0,
                    {
                        "level": "warn",
                        "code": "vlm_not_configured",
                        "message": "Trang cần OCR (scan / lỗi font) nhưng chưa nhập URL VLM (Colab vLLM hoặc Ollama). Hãy điền endpoint ở thanh cấu hình phía trên rồi bấm chạy lại.",
                    },
                )

            pages_out.append(
                {
                    "page_number": page_no,
                    "provenance": f"{sha256[:12]}#page={page_no}",
                    "page_type": page_type,
                    "ocr_method": ocr_method,
                    "ink_density": round(ink_density, 4),
                    "font_health": font_health,
                    "table_count": table_count,
                    "tables": [
                        {"index": t["index"], "bbox": t["bbox"], "meta": t["meta"]} for t in tables
                    ],
                    "markdown": markdown_text,
                    "rendered_html": _render_content_html(markdown_text),
                    "original_image": _pil_to_data_url(base_img, "JPEG"),
                    "overlay_image": overlay_image,
                    "cleaned_image": _pil_to_data_url(cleaned_img, "JPEG") if cleaned_img is not None else None,
                    "vlm_meta": vlm_meta,
                    "warnings": warnings,
                    "elapsed_ms": round((time.perf_counter() - t_page) * 1000, 1),
                }
            )

    doc.close()
    return _build_result(filename, sha256, total_pages, pages_out)


def _extract_docx(data: bytes, filename: str, sha256: str) -> dict[str, Any]:
    """Read DOCX paragraphs and tables preserving horizontal gridSpan and vertical vMerge."""
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        xml_bytes = zf.read("word/document.xml")
    root = ET.fromstring(xml_bytes)
    body = root.find("w:body", ns)
    if body is None:
        return _build_result(filename, sha256, 1, [])

    md_parts: list[str] = []
    html_parts: list[str] = []
    tables_meta: list[dict[str, Any]] = []
    t_idx = 0

    for child in list(body):
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            text = "".join(t.text or "" for t in child.findall(".//w:t", ns)).strip()
            if text:
                md_parts.append(text)
                html_parts.append(f"<p>{html.escape(text)}</p>")
        elif tag == "tbl":
            t_idx += 1
            raw_grid: list[list[tuple[str, int, str | None]]] = []
            for tr in child.findall("w:tr", ns):
                row_cells: list[tuple[str, int, str | None]] = []
                for tc in tr.findall("w:tc", ns):
                    tc_pr = tc.find("w:tcPr", ns)
                    colspan = 1
                    vmerge: str | None = None
                    if tc_pr is not None:
                        gs = tc_pr.find("w:gridSpan", ns)
                        if gs is not None:
                            colspan = int(gs.attrib.get(f"{{{ns['w']}}}val", "1") or 1)
                        vm = tc_pr.find("w:vMerge", ns)
                        if vm is not None:
                            vmerge = vm.attrib.get(f"{{{ns['w']}}}val", "continue")
                    cell_text = " ".join(
                        "".join(t.text or "" for t in p.findall(".//w:t", ns)).strip()
                        for p in tc.findall("w:p", ns)
                    ).strip()
                    row_cells.append((cell_text, colspan, vmerge))
                if row_cells:
                    raw_grid.append(row_cells)

            # Build HTML table with exact colspan & rowspan, and a flattened Markdown version.
            n_rows = len(raw_grid)
            # Expand into column slots to compute rowspan accurately.
            slots: list[list[dict[str, Any] | None]] = []
            for r_i, r_cells in enumerate(raw_grid):
                row_slots: list[dict[str, Any] | None] = []
                c_col = 0
                for txt, cspan, vm in r_cells:
                    if vm == "continue" and r_i > 0 and c_col < len(slots[r_i - 1]):
                        anchor = slots[r_i - 1][c_col]
                        if anchor is not None:
                            anchor["rowspan"] += 1
                            for _ in range(cspan):
                                row_slots.append(anchor)
                            c_col += cspan
                            continue
                    cell_obj = {"text": txt, "colspan": cspan, "rowspan": 1, "origin": (r_i, c_col)}
                    for _ in range(cspan):
                        row_slots.append(cell_obj)
                    c_col += cspan
                slots.append(row_slots)

            t_html = ['<table class="ocr-table"><tbody>']
            flat_rows: list[list[str]] = []
            for r_i, row_slots in enumerate(slots):
                t_html.append("<tr>")
                flat_row: list[str] = []
                for c_i, cell_obj in enumerate(row_slots):
                    if cell_obj is None:
                        continue
                    flat_row.append(cell_obj["text"])
                    if cell_obj["origin"] == (r_i, c_i):
                        attrs = []
                        if cell_obj["colspan"] > 1:
                            attrs.append(f'colspan="{cell_obj["colspan"]}"')
                        if cell_obj["rowspan"] > 1:
                            attrs.append(f'rowspan="{cell_obj["rowspan"]}"')
                        attr_str = (" " + " ".join(attrs)) if attrs else ""
                        tag_name = "th" if r_i == 0 else "td"
                        t_html.append(f"<{tag_name}{attr_str}>{html.escape(cell_obj['text'])}</{tag_name}>")
                t_html.append("</tr>")
                flat_rows.append(flat_row)
            t_html.append("</tbody></table>")
            table_html_str = "\n".join(t_html)
            md_parts.append(table_html_str)
            html_parts.append(table_html_str)
            max_cols = max((len(r) for r in flat_rows), default=0)
            tables_meta.append(
                {
                    "index": t_idx,
                    "bbox": None,
                    "meta": {"rows": n_rows, "cols": max_cols, "col_mismatch": False, "merged_header_filled": 0},
                }
            )

    full_md = "\n\n".join(md_parts)
    page_obj = {
        "page_number": 1,
        "provenance": f"{sha256[:12]}#docx",
        "page_type": "NATIVE_TABLE" if t_idx > 0 else "NATIVE_TEXT",
        "ocr_method": "docx_xml_merged_cells",
        "ink_density": 0.0,
        "font_health": {"char_count": len(full_md), "suspect_ratio": 0.0, "vn_valid_ratio": 1.0, "legacy_font_hit": False},
        "table_count": t_idx,
        "tables": tables_meta,
        "markdown": full_md,
        "rendered_html": "\n".join(html_parts) if html_parts else '<p class="empty-hint">File DOCX trống.</p>',
        "original_image": None,
        "overlay_image": None,
        "cleaned_image": None,
        "vlm_meta": None,
        "warnings": [],
        "elapsed_ms": 0.0,
    }
    return _build_result(filename, sha256, 1, [page_obj])


def _process_image(data: bytes, filename: str, sha256: str, opts: ProcessOptions) -> dict[str, Any]:
    t0 = time.perf_counter()
    base_img = Image.open(io.BytesIO(data)).convert("RGB")
    ink_density = compute_ink_density(base_img)
    cleaned_img = suppress_red_stamp(base_img) if opts.remove_red_stamp else None
    markdown_text = ""
    vlm_meta: dict[str, Any] | None = None
    table_count = 0
    tables_meta: list[dict[str, Any]] = []
    overlay_image: str | None = None
    extra_warnings: list[dict[str, str]] = []
    target = cleaned_img if cleaned_img is not None else base_img

    if opts.mode == "hybrid_grid_vlm":
        if opts.vlm_base_url:
            try:
                hyb = _extract_hybrid_grid_vlm(target, opts)
                markdown_text = hyb["markdown"]
                tables_meta = hyb["tables"]
                table_count = hyb["table_count"]
                overlay_image = hyb["overlay_image"]
                ocr_method = hyb["ocr_method"]
                vlm_meta = hyb["vlm_meta"]
                extra_warnings = hyb.get("extra_warnings", [])
            except Exception as exc:
                ocr_method = "vlm_error"
                markdown_text = f"> **Lỗi gọi Hybrid Grid + VLM OCR:** {exc}"
        else:
            grid_tables = detect_grid_tables_from_image(target)
            if grid_tables:
                overlay_image = _pil_to_data_url(_draw_grid_overlay(target, grid_tables), "PNG")
                table_count = len(grid_tables)
                tables_meta = [
                    {
                        "index": t["index"],
                        "bbox": list(t["bbox"]),
                        "meta": {
                            "rows": t["rows"],
                            "cols": t["cols"],
                            "total_cells": len(t["cells"]),
                            "merged_cells": sum(1 for c in t["cells"] if c["rowspan"] > 1 or c["colspan"] > 1),
                            "col_mismatch": False,
                        },
                    }
                    for t in grid_tables
                ]
            ocr_method = "awaiting_vlm"
    elif opts.vlm_base_url:
        try:
            if opts.mode == "auto":
                grid_tables = detect_grid_tables_from_image(target)
                if grid_tables:
                    hyb = _extract_hybrid_grid_vlm(target, opts, grid_tables=grid_tables)
                    markdown_text = hyb["markdown"]
                    tables_meta = hyb["tables"]
                    table_count = hyb["table_count"]
                    overlay_image = hyb["overlay_image"]
                    ocr_method = hyb["ocr_method"]
                    vlm_meta = hyb["vlm_meta"]
                    extra_warnings = hyb.get("extra_warnings", [])
                else:
                    markdown_text, vlm_meta = call_vlm_ocr(target, opts)
                    ocr_method = f"vlm:{vlm_meta.get('model', 'unknown')}"
                    table_count = _parse_markdown_or_html_tables_count(markdown_text)
            else:
                markdown_text, vlm_meta = call_vlm_ocr(target, opts)
                ocr_method = f"vlm:{vlm_meta.get('model', 'unknown')}"
                table_count = _parse_markdown_or_html_tables_count(markdown_text)
        except Exception as exc:
            ocr_method = "vlm_error"
            markdown_text = f"> **Lỗi gọi VLM OCR:** {exc}"
    else:
        ocr_method = "awaiting_vlm"

    if vlm_meta and vlm_meta.get("truncated_loop"):
        extra_warnings.append(
            {
                "level": "warn",
                "code": "vlm_loop_truncated",
                "message": "Đã phát hiện và tự cắt vòng lặp vô hạn khi VLM sinh nội dung (tránh timeout 524).",
            }
        )
    warnings = extra_warnings + qc_check_page(markdown_text, "SCANNED_OCR", ink_density, tables_meta, {"suspect_ratio": 0.0})
    if ocr_method == "awaiting_vlm":
        warnings.insert(
            0,
            {
                "level": "warn",
                "code": "vlm_not_configured",
                "message": "Ảnh scan cần kết nối endpoint VLM (Colab vLLM / Ollama) để đọc chữ và bảng biểu.",
            },
        )
    page_obj = {
        "page_number": 1,
        "provenance": f"{sha256[:12]}#image=1",
        "page_type": "SCANNED_OCR",
        "ocr_method": ocr_method,
        "ink_density": round(ink_density, 4),
        "font_health": {"char_count": len(markdown_text), "suspect_ratio": 0.0, "vn_valid_ratio": 0.0, "legacy_font_hit": False},
        "table_count": table_count,
        "tables": tables_meta,
        "markdown": markdown_text,
        "rendered_html": _render_content_html(markdown_text),
        "original_image": _pil_to_data_url(base_img, "JPEG"),
        "overlay_image": overlay_image,
        "cleaned_image": _pil_to_data_url(cleaned_img, "JPEG") if cleaned_img is not None else None,
        "vlm_meta": vlm_meta,
        "warnings": warnings,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
    }
    return _build_result(filename, sha256, 1, [page_obj])


def _build_result(filename: str, sha256: str, total_pages: int, pages: list[dict[str, Any]]) -> dict[str, Any]:
    counts = Counter(p["page_type"] for p in pages)
    total_tables = sum(p["table_count"] for p in pages)
    total_warnings = sum(len([w for w in p["warnings"] if w["level"] in {"warn", "error"}]) for p in pages)
    combined_md = "\n\n---\n\n".join(
        f"<!-- page:{p['page_number']} provenance:{p['provenance']} method:{p['ocr_method']} -->\n\n{p['markdown']}"
        for p in pages
    )
    return {
        "filename": filename,
        "sha256": sha256,
        "total_pages_in_file": total_pages,
        "processed_pages": len(pages),
        "summary": {
            "native_text": counts.get("NATIVE_TEXT", 0),
            "native_table": counts.get("NATIVE_TABLE", 0),
            "scanned_ocr": counts.get("SCANNED_OCR", 0),
            "legacy_font_ocr": counts.get("LEGACY_FONT_OCR", 0),
            "total_tables": total_tables,
            "total_warnings": total_warnings,
        },
        "combined_markdown": combined_md,
        "pages": pages,
    }


def process_document(data: bytes, filename: str, options: ProcessOptions | dict[str, Any] | None = None) -> dict[str, Any]:
    opts = options if isinstance(options, ProcessOptions) else ProcessOptions.from_dict(options)
    sha256 = hashlib.sha256(data).hexdigest()
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        return _process_pdf(data, filename, sha256, opts)
    if ext == ".docx":
        return _extract_docx(data, filename, sha256)
    if ext in _IMAGE_EXTS:
        return _process_image(data, filename, sha256, opts)
    raise ValueError(f"Định dạng '{ext}' chưa được hỗ trợ. Hỗ trợ: .pdf, .docx, .png, .jpg, .webp.")
