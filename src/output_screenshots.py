from __future__ import annotations

import base64
import io
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont


class _HTMLTextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.tables: list[list[list[str]]] = []
        self.table: list[list[str]] = []
        self.row: list[str] | None = None
        self.cell: list[str] | None = None
        self.table_depth = 0
        self.ignored_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"style", "script"}:
            self.ignored_depth += 1
        elif self.ignored_depth:
            return
        elif tag == "table":
            self.table_depth += 1
        elif self.table_depth and tag == "tr":
            self.row = []
        elif self.table_depth and tag in {"th", "td"}:
            self.cell = []

    def handle_data(self, data: str) -> None:
        if self.ignored_depth:
            return
        if self.cell is not None:
            self.cell.append(data)
        elif not self.table_depth and data.strip():
            self.parts.append(data.strip())

    def handle_endtag(self, tag: str) -> None:
        if tag in {"style", "script"} and self.ignored_depth:
            self.ignored_depth -= 1
        elif self.ignored_depth:
            return
        elif tag in {"th", "td"} and self.cell is not None and self.row is not None:
            self.row.append(re.sub(r"\s+", " ", "".join(self.cell)).strip())
            self.cell = None
        elif tag == "tr" and self.row:
            self.table.append(self.row)
            self.row = None
        elif tag == "table" and self.table_depth:
            self.table_depth -= 1
            if not self.table_depth and self.table:
                self.tables.append(self.table)
                self.table = []


class _TeeStream:
    def __init__(self, original: Any, fragments: list[tuple[str, Any]]) -> None:
        self.original = original
        self.fragments = fragments

    @property
    def encoding(self) -> str | None:
        return getattr(self.original, "encoding", None)

    def write(self, text: str) -> int:
        if text:
            self.fragments.append(("text", text))
        return self.original.write(text)

    def flush(self) -> None:
        self.original.flush()

    def isatty(self) -> bool:
        return self.original.isatty()

    def __getattr__(self, name: str) -> Any:
        return getattr(self.original, name)


class _OutputScreenshotCapture:
    def __init__(self) -> None:
        self.output_dir: Path | None = None
        self.fragments: list[tuple[str, Any]] = []
        self.counter = 0
        self.original_stdout: Any = None
        self.original_stderr: Any = None
        self.publisher: Any = None
        self.original_publish: Any = None
        self.shell: Any = None
        self.active = False

    def activate(self, shell: Any, output_dir: Path) -> None:
        output_dir.mkdir(parents=True, exist_ok=True)
        for screenshot in output_dir.glob("output-[0-9][0-9][0-9].png"):
            screenshot.unlink()
        self.output_dir = output_dir
        self.counter = 0
        if self.shell is shell:
            return

        if self.shell is not None:
            self.shell.events.unregister("pre_run_cell", self.before_cell)
            self.shell.events.unregister("post_run_cell", self.after_cell)

        self.shell = shell
        shell.events.register("pre_run_cell", self.before_cell)
        shell.events.register("post_run_cell", self.after_cell)

    def before_cell(self, *args: Any, **kwargs: Any) -> None:
        self.fragments = []
        self.active = True
        self.original_stdout = sys.stdout
        self.original_stderr = sys.stderr
        sys.stdout = _TeeStream(self.original_stdout, self.fragments)
        sys.stderr = _TeeStream(self.original_stderr, self.fragments)

        self.publisher = self.shell.display_pub
        self.original_publish = self.publisher.publish

        def capture_publish(*publish_args: Any, **publish_kwargs: Any) -> Any:
            data = publish_kwargs.get("data")
            if data is None and publish_args:
                data = publish_args[0]
            if isinstance(data, dict):
                self.fragments.append(("display", data.copy()))
            return self.original_publish(*publish_args, **publish_kwargs)

        self.publisher.publish = capture_publish

    def after_cell(self, result: Any, *args: Any, **kwargs: Any) -> None:
        if not self.active:
            return
        self.active = False
        sys.stdout = self.original_stdout
        sys.stderr = self.original_stderr
        self.publisher.publish = self.original_publish

        image = _render_fragments(self.fragments)
        if image is None or self.output_dir is None:
            return

        self.counter += 1
        image.save(self.output_dir / f"output-{self.counter:03}.png", format="PNG")


def _load_font(
    size: int = 22, *, bold: bool = False, monospace: bool = False
) -> ImageFont.ImageFont:
    if monospace:
        font_paths = (
            "/System/Library/Fonts/Menlo.ttc",
            "C:/Windows/Fonts/consola.ttf",
            "DejaVuSansMono.ttf",
        )
    elif bold:
        font_paths = (
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "DejaVuSans-Bold.ttf",
        )
    else:
        font_paths = (
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "DejaVuSans.ttf",
        )
    for font_path in font_paths:
        try:
            return ImageFont.truetype(font_path, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def _html_to_parts(value: str) -> list[tuple[str, Any]]:
    parser = _HTMLTextParser()
    parser.feed(value)
    parts: list[tuple[str, Any]] = [("table", table) for table in parser.tables]
    if parser.parts:
        parts.append(("text", "\n".join(parser.parts)))
    return parts


def _data_to_parts(data: dict[str, Any]) -> list[tuple[str, Any]]:
    image_data = data.get("image/png")
    if image_data:
        if isinstance(image_data, list):
            image_data = "".join(image_data)
        if isinstance(image_data, str):
            image_data = base64.b64decode(image_data)
        return [("image", Image.open(io.BytesIO(image_data)).convert("RGB"))]

    html = data.get("text/html")
    if html:
        if isinstance(html, list):
            html = "".join(html)
        parts = _html_to_parts(str(html))
        if parts:
            return parts

    text = data.get("text/plain")
    if text is None:
        text = data.get("text/latex")
    if text is None:
        return []
    if isinstance(text, list):
        text = "".join(text)
    return [("text", re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", str(text)).rstrip())]


def _wrap_line(text: str, font: ImageFont.ImageFont, max_width: int) -> list[str]:
    lines: list[str] = []
    current = ""
    for word in text.split():
        if font.getlength(word) > max_width:
            for character in word:
                candidate = current + character
                if current and font.getlength(candidate) > max_width:
                    lines.append(current)
                    current = character
                else:
                    current = candidate
            continue
        candidate = f"{current} {word}".strip()
        if current and font.getlength(candidate) > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current or not lines:
        lines.append(current)
    return lines


def _text_image(text: str, font: ImageFont.ImageFont) -> Image.Image:
    padding = 24
    max_width = 1552
    lines: list[str] = []
    for source_line in text.splitlines() or [""]:
        if not source_line.strip():
            lines.append("")
        else:
            lines.extend(_wrap_line(source_line, font, max_width))

    content_width = max((font.getlength(line) for line in lines), default=0)
    width = max(720, min(1600, int(content_width + padding * 2 + 1)))
    line_height = max(font.getbbox("Ag")[3] - font.getbbox("Ag")[1], 24) + 10
    image = Image.new("RGB", (width, padding * 2 + line_height * len(lines)), "white")
    draw = ImageDraw.Draw(image)
    for index, line in enumerate(lines):
        draw.text((padding, padding + index * line_height), line, fill="#202124", font=font)
    return image


def _table_image(rows: list[list[str]]) -> Image.Image:
    columns = max(map(len, rows), default=0)
    if not columns:
        return Image.new("RGB", (1, 1), "white")

    font_size = 21 if columns <= 5 else 18 if columns <= 8 else 15
    font = _load_font(font_size)
    bold_font = _load_font(font_size, bold=True)
    padding_x, padding_y, max_col_width = 12, 9, 300
    rows = [row + [""] * (columns - len(row)) for row in rows]
    widths = [
        min(
            max_col_width,
            max(int(font.getlength(row[index]) + padding_x * 2) for row in rows),
        )
        for index in range(columns)
    ]
    max_total_width = 1800
    if sum(widths) > max_total_width:
        font_size = max(12, int(font_size * max_total_width / sum(widths)))
        font = _load_font(font_size)
        bold_font = _load_font(font_size, bold=True)
        padding_x = max(7, round(font_size * 0.55))
        widths = [
            min(
                max_col_width,
                max(int(font.getlength(row[index]) + padding_x * 2) for row in rows),
            )
            for index in range(columns)
        ]

    line_height = max(font.getbbox("Ag")[3] - font.getbbox("Ag")[1], 18) + 5
    wrapped_rows: list[list[list[str]]] = []
    row_heights: list[int] = []
    for row in rows:
        wrapped = [
            _wrap_line(value, font, widths[index] - padding_x * 2)
            for index, value in enumerate(row)
        ]
        wrapped_rows.append(wrapped)
        row_heights.append(max(map(len, wrapped), default=1) * line_height + padding_y * 2)

    width = sum(widths) + 1
    image = Image.new("RGB", (width, sum(row_heights) + 1), "white")
    draw = ImageDraw.Draw(image)
    top = 0
    for row_index, (row, row_height) in enumerate(zip(wrapped_rows, row_heights)):
        fill = "#E8EEF5" if row_index == 0 else ("#FFFFFF" if row_index % 2 else "#F6F8FA")
        draw.rectangle((0, top, width - 1, top + row_height), fill=fill)
        left = 0
        for column, cell_lines in enumerate(row):
            cell_font = bold_font if row_index == 0 else font
            for line_index, line in enumerate(cell_lines):
                draw.text(
                    (left + padding_x, top + padding_y + line_index * line_height),
                    line,
                    fill="#17212B",
                    font=cell_font,
                )
            left += widths[column]
            draw.line((left, top, left, top + row_height), fill="#D0D7DE")
        draw.line((0, top + row_height, width, top + row_height), fill="#D0D7DE")
        top += row_height
    return image


def _render_fragments(fragments: list[tuple[str, Any]]) -> Image.Image | None:
    parts: list[Image.Image] = []
    font = _load_font(monospace=True)
    merged_fragments: list[tuple[str, Any]] = []
    for kind, value in fragments:
        if kind == "text" and merged_fragments and merged_fragments[-1][0] == "text":
            merged_fragments[-1] = ("text", merged_fragments[-1][1] + value)
        else:
            merged_fragments.append((kind, value))

    for kind, value in merged_fragments:
        if kind == "text":
            if value.strip():
                clean_text = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", value)
                parts.append(_text_image(clean_text, font))
        elif kind == "table":
            parts.append(_table_image(value))
        else:
            for part_kind, part_value in _data_to_parts(value):
                if part_kind == "image":
                    parts.append(part_value)
                elif part_kind == "table":
                    parts.append(_table_image(part_value))
                elif part_value.strip():
                    parts.append(_text_image(part_value, font))

    if not parts:
        return None

    resized: list[Image.Image] = []
    for part in parts:
        if part.width > 1800:
            height = round(part.height * 1800 / part.width)
            part = part.resize((1800, height), Image.Resampling.LANCZOS)
        resized.append(part)

    width = max(part.width for part in resized)
    height = sum(part.height for part in resized) + 20 * (len(resized) - 1) + 40
    result = Image.new("RGB", (width, height), "white")
    top = 20
    for part in resized:
        result.paste(part, (0, top))
        top += part.height + 20
    return result


def install_output_screenshots(output_dir: str | Path) -> None:
    shell = get_ipython()
    if shell is None:
        raise RuntimeError("Output screenshots can only be enabled in an IPython/Jupyter kernel.")

    from matplotlib import rcParams

    rcParams.update({"figure.dpi": 160, "savefig.dpi": 180})

    capture = getattr(shell, "_output_screenshot_capture", None)
    if capture is None:
        capture = _OutputScreenshotCapture()
        shell._output_screenshot_capture = capture
    capture.activate(shell, Path(output_dir))
