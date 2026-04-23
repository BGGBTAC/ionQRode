"""Core QR code generation for ionQRode / ETIscan.

Generates A6 labels (PDF or PNG) containing a GS1 /F99 QR code on top and the
human-readable text below.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Optional

import qrcode
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A6
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as pdf_canvas
from reportlab.lib.utils import ImageReader

GS1_PREFIX = "/F99 "

A6_WIDTH_MM = 105.0
A6_HEIGHT_MM = 148.0

PNG_DPI = 300
PNG_WIDTH_PX = int(round(A6_WIDTH_MM / 25.4 * PNG_DPI))
PNG_HEIGHT_PX = int(round(A6_HEIGHT_MM / 25.4 * PNG_DPI))

_FILENAME_SAFE = re.compile(r"[^A-Za-z0-9._-]+")


@dataclass(frozen=True)
class LabelJob:
    prefix: str
    start: int
    end: int
    date_text: str
    output_dir: Path
    output_format: str  # "pdf" or "png"
    pad_width: int = 0  # 0 = no padding

    def item_count(self) -> int:
        return max(0, self.end - self.start + 1)

    def iter_numbers(self) -> Iterable[int]:
        if self.end < self.start:
            return iter(())
        return range(self.start, self.end + 1)


def format_number(n: int, pad_width: int) -> str:
    if pad_width > 0:
        return str(n).zfill(pad_width)
    return str(n)


def human_text(prefix: str, number_str: str, date_text: str) -> str:
    parts = [p for p in [prefix.strip(), number_str, date_text.strip()] if p]
    return " ".join(parts)


def qr_payload(human: str) -> str:
    return f"{GS1_PREFIX}{human}"


def safe_filename(stem: str, extension: str) -> str:
    cleaned = _FILENAME_SAFE.sub("_", stem).strip("_")
    if not cleaned:
        cleaned = "label"
    return f"{cleaned}.{extension.lower()}"


def _make_qr_image(payload: str, box_size: int = 10, border: int = 2) -> Image.Image:
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=box_size,
        border=border,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    return qr.make_image(fill_color="black", back_color="white").convert("RGB")


def _load_font(size: int) -> ImageFont.ImageFont:
    candidates = [
        "arial.ttf",
        "Arial.ttf",
        "DejaVuSans-Bold.ttf",
        "DejaVuSans.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/Library/Fonts/Arial.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ]
    for name in candidates:
        try:
            return ImageFont.truetype(name, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def render_png(payload: str, human: str, out_path: Path) -> None:
    page = Image.new("RGB", (PNG_WIDTH_PX, PNG_HEIGHT_PX), "white")
    margin = int(PNG_WIDTH_PX * 0.06)

    qr_img = _make_qr_image(payload, box_size=14, border=2)
    max_qr_size = min(PNG_WIDTH_PX - 2 * margin, int(PNG_HEIGHT_PX * 0.70))
    qr_img = qr_img.resize((max_qr_size, max_qr_size), Image.NEAREST)

    qr_x = (PNG_WIDTH_PX - max_qr_size) // 2
    qr_y = margin
    page.paste(qr_img, (qr_x, qr_y))

    draw = ImageDraw.Draw(page)
    font_size = max(36, int(PNG_WIDTH_PX * 0.05))
    font = _load_font(font_size)

    text_lines = _wrap_text(draw, human, font, PNG_WIDTH_PX - 2 * margin)
    line_height = int(font_size * 1.25)
    text_block_height = line_height * len(text_lines)
    text_y_start = qr_y + max_qr_size + margin
    available_below = PNG_HEIGHT_PX - text_y_start - margin
    if text_block_height < available_below:
        text_y_start += (available_below - text_block_height) // 2

    for i, line in enumerate(text_lines):
        bbox = draw.textbbox((0, 0), line, font=font)
        text_width = bbox[2] - bbox[0]
        x = (PNG_WIDTH_PX - text_width) // 2
        y = text_y_start + i * line_height
        draw.text((x, y), line, fill="black", font=font)

    page.save(out_path, "PNG", dpi=(PNG_DPI, PNG_DPI))


def _wrap_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.ImageFont,
    max_width: int,
) -> list[str]:
    words = text.split()
    if not words:
        return [""]
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        bbox = draw.textbbox((0, 0), candidate, font=font)
        if bbox[2] - bbox[0] <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def render_pdf(payload: str, human: str, out_path: Path) -> None:
    page_w, page_h = A6  # points

    qr_img = _make_qr_image(payload, box_size=20, border=2)
    buf = io.BytesIO()
    qr_img.save(buf, format="PNG")
    buf.seek(0)

    c = pdf_canvas.Canvas(str(out_path), pagesize=A6)

    margin = 6 * mm
    qr_max = min(page_w - 2 * margin, page_h * 0.68)
    qr_x = (page_w - qr_max) / 2
    qr_y = page_h - margin - qr_max
    c.drawImage(ImageReader(buf), qr_x, qr_y, width=qr_max, height=qr_max,
                preserveAspectRatio=True, mask="auto")

    font_name = "Helvetica-Bold"
    font_size = 16
    c.setFont(font_name, font_size)

    text_lines = _wrap_for_pdf(c, human, font_name, font_size, page_w - 2 * margin)
    line_height = font_size * 1.25
    total_text_height = line_height * len(text_lines)

    text_area_top = qr_y - margin
    text_area_bottom = margin
    available = text_area_top - text_area_bottom
    y_cursor = text_area_bottom + (available + total_text_height) / 2 - font_size

    for line in text_lines:
        c.drawCentredString(page_w / 2, y_cursor, line)
        y_cursor -= line_height

    c.showPage()
    c.save()


def _wrap_for_pdf(
    c: pdf_canvas.Canvas,
    text: str,
    font_name: str,
    font_size: int,
    max_width: float,
) -> list[str]:
    words = text.split()
    if not words:
        return [""]
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        if c.stringWidth(candidate, font_name, font_size) <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def generate_labels(
    job: LabelJob,
    progress: Optional[Callable[[int, int, Path], None]] = None,
) -> list[Path]:
    if job.item_count() == 0:
        return []
    if job.output_format not in {"pdf", "png"}:
        raise ValueError(f"Unsupported format: {job.output_format}")

    job.output_dir.mkdir(parents=True, exist_ok=True)

    produced: list[Path] = []
    total = job.item_count()
    for idx, n in enumerate(job.iter_numbers(), start=1):
        number_str = format_number(n, job.pad_width)
        human = human_text(job.prefix, number_str, job.date_text)
        payload = qr_payload(human)

        stem = f"{job.prefix.strip()}_{number_str}" if job.prefix.strip() else number_str
        filename = safe_filename(stem, job.output_format)
        out_path = job.output_dir / filename

        if job.output_format == "pdf":
            render_pdf(payload, human, out_path)
        else:
            render_png(payload, human, out_path)

        produced.append(out_path)
        if progress:
            progress(idx, total, out_path)

    return produced
