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

    def handle_data(self, data: str) -> None:
        if data.strip():
            self.parts.append(data.strip())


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


def _load_font() -> ImageFont.ImageFont:
    for font_path in ("arial.ttf", "C:/Windows/Fonts/arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(font_path, 16)
        except OSError:
            continue
    return ImageFont.load_default()


def _html_to_text(value: str) -> str:
    parser = _HTMLTextParser()
    parser.feed(value)
    return "\n".join(parser.parts)


def _data_to_parts(data: dict[str, Any]) -> list[tuple[str, Any]]:
    image_data = data.get("image/png")
    if image_data:
        if isinstance(image_data, list):
            image_data = "".join(image_data)
        if isinstance(image_data, str):
            image_data = base64.b64decode(image_data)
        return [("image", Image.open(io.BytesIO(image_data)).convert("RGB"))]

    text = data.get("text/plain")
    if text is None and data.get("text/html"):
        text = _html_to_text("".join(data["text/html"]))
    if text is None:
        text = data.get("text/latex")
    if text is None:
        return []
    if isinstance(text, list):
        text = "".join(text)
    return [("text", re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", str(text)).rstrip())]


def _text_image(text: str, font: ImageFont.ImageFont, width: int = 1200) -> Image.Image:
    padding = 20
    max_width = width - padding * 2
    lines: list[str] = []
    for source_line in text.splitlines() or [""]:
        words = source_line.split()
        if not words:
            lines.append("")
            continue

        current = ""
        for word in words:
            candidate = f"{current} {word}".strip()
            if current and font.getlength(candidate) > max_width:
                lines.append(current)
                current = word
            else:
                current = candidate
        lines.append(current)

    line_height = max(font.getbbox("Ag")[3] - font.getbbox("Ag")[1], 18) + 6
    image = Image.new("RGB", (width, padding * 2 + line_height * len(lines)), "white")
    draw = ImageDraw.Draw(image)
    for index, line in enumerate(lines):
        draw.text((padding, padding + index * line_height), line, fill="#202124", font=font)
    return image


def _render_fragments(fragments: list[tuple[str, Any]]) -> Image.Image | None:
    parts: list[Image.Image] = []
    font = _load_font()
    merged_fragments: list[tuple[str, Any]] = []
    for kind, value in fragments:
        if kind == "text" and merged_fragments and merged_fragments[-1][0] == "text":
            merged_fragments[-1] = ("text", merged_fragments[-1][1] + value)
        else:
            merged_fragments.append((kind, value))

    for kind, value in merged_fragments:
        if kind == "text":
            if value.strip():
                parts.append(_text_image(value, font))
        else:
            for part_kind, part_value in _data_to_parts(value):
                if part_kind == "image":
                    parts.append(part_value)
                elif part_value.strip():
                    parts.append(_text_image(part_value, font))

    if not parts:
        return None

    resized: list[Image.Image] = []
    for part in parts:
        if part.width > 1600:
            height = round(part.height * 1600 / part.width)
            part = part.resize((1600, height), Image.Resampling.LANCZOS)
        resized.append(part)

    width = max(part.width for part in resized)
    height = sum(part.height for part in resized) + 16 * (len(resized) - 1) + 32
    result = Image.new("RGB", (width, height), "white")
    top = 16
    for part in resized:
        result.paste(part, (0, top))
        top += part.height + 16
    return result


def install_output_screenshots(output_dir: str | Path) -> None:
    shell = get_ipython()
    if shell is None:
        raise RuntimeError("Output screenshots can only be enabled in an IPython/Jupyter kernel.")

    capture = getattr(shell, "_output_screenshot_capture", None)
    if capture is None:
        capture = _OutputScreenshotCapture()
        shell._output_screenshot_capture = capture
    capture.activate(shell, Path(output_dir))
