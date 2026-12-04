"""Raw source files to cached markdown under .wiki/converted/."""

import csv
import importlib.util
import io
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from . import images, sheets, structured, svg
from .caps import Caps
from .errors import RefusedSource, UnsupportedFormat, WikiError

_XLSX = ".xlsx"
_PPTX_CONVERTER = "markitdown+pptx-notes"
SUPPORTED = {
    ".md",
    ".txt",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".svg",
    ".pptx",
    _XLSX,
    ".csv",
    ".docx",
    ".pdf",
    *structured.SUFFIXES,
    *structured.MERMAID_SUFFIXES,
}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}
NEVER_INGEST_SUFFIXES = (
    ".publishsettings",
    ".postman_environment.json",
    ".pem",
    ".key",
    ".pfx",
    ".p12",
    ".jks",
    ".keystore",
    ".env",
    ".kdbx",
    ".ppk",
)
MIN_PDF_CHARS_PER_PAGE = 200
CONVERTED_DIR = Path(".wiki") / "converted"
Splitter = Callable[[str, int], list[str]]  # (body, char limit) -> parts


def never_ingest(filename: str) -> bool:
    return filename.lower().endswith(NEVER_INGEST_SUFFIXES)


@dataclass
class Conversion:
    converter: str
    outputs: list[str]
    chars: int
    parts: int
    flags: list[str] = field(default_factory=list)


def _header(source: str, sha: str, converter: str, part: str | None = None) -> str:
    part_line = f"part: {part}\n" if part else ""
    return (
        f"---\nsource: {source}\nsha256: {sha}\nconverter: {converter}\n"
        f"{part_line}---\n\n"
    )


def read_text(path: Path) -> str:
    data = path.read_bytes()
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("latin-1", errors="replace")


def _markitdown(path: Path) -> str:
    from markitdown import MarkItDown

    return MarkItDown().convert(str(path)).text_content


def _pptx_notes(path: Path) -> str:
    from pptx import Presentation

    prs = Presentation(str(path))
    blocks = []
    for i, slide in enumerate(prs.slides, 1):
        title = ""
        if slide.shapes.title is not None and slide.shapes.title.has_text_frame:
            title = slide.shapes.title.text.strip()
        frame = slide.notes_slide.notes_text_frame if slide.has_notes_slide else None
        notes = frame.text.strip() if frame is not None else ""
        if notes:
            blocks.append(f"## Slide {i}: {title}\n\n{notes}\n")
    return "\n".join(blocks)


def _trim(rows: list[list[str]]) -> list[list[str]]:
    """Drop trailing all-empty rows and columns (formatted-but-empty cells)."""
    while rows and not any(c.strip() for c in rows[-1]):
        rows.pop()
    width = 0
    for row in rows:
        for i in range(len(row) - 1, -1, -1):
            if row[i].strip():
                width = max(width, i + 1)
                break
    return [r[:width] + [""] * (width - len(r)) for r in rows]


def _xlsx_rows(path: Path) -> dict[str, list[list[str]]]:
    from openpyxl import load_workbook

    wb = load_workbook(path, read_only=True, data_only=True)
    try:
        return {
            ws.title: _trim(
                [
                    ["" if c is None else str(c) for c in row]
                    for row in ws.iter_rows(values_only=True)
                ]
            )
            for ws in wb.worksheets
        }
    finally:
        wb.close()


def _csv_rows(path: Path) -> dict[str, list[list[str]]]:
    text = read_text(path)
    return {path.stem: [list(r) for r in csv.reader(io.StringIO(text, newline=""))]}


def _pdf_pages(path: Path) -> int:
    from pypdf import PdfReader

    return max(len(PdfReader(str(path)).pages), 1)


def _pypdf_text(path: Path) -> str:
    from pypdf import PdfReader

    return "\n\n".join((p.extract_text() or "") for p in PdfReader(str(path)).pages)


def _docling_text(path: Path) -> str:
    # optional extra (`llm-wiki[docling]`); only called when it is installed
    from docling.document_converter import (  # pyright: ignore[reportMissingImports]
        DocumentConverter,
    )

    return DocumentConverter().convert(str(path)).document.export_to_markdown()


def _pdf(path: Path) -> tuple[str, str, list[str]]:
    pages = _pdf_pages(path)
    best_name, best_text = "markitdown", ""
    attempts = [("markitdown", _markitdown), ("pypdf", _pypdf_text)]
    if importlib.util.find_spec("docling") is not None:
        attempts.append(("docling", _docling_text))
    failed = 0
    for name, fn in attempts:
        try:
            text = fn(path)
        # Any converter may fail on a bad PDF; try the next one.
        except Exception:  # noqa: BLE001
            failed += 1
            continue
        if len(text.strip()) > len(best_text.strip()):
            best_name, best_text = name, text
        if len(text.strip()) / pages >= MIN_PDF_CHARS_PER_PAGE:
            return name, text, []
    if failed == len(attempts):
        raise RefusedSource(
            f"{path.name}: could not be read (all PDF extractors failed)"
        )
    flags = (
        ["needs-vision"]
        if len(best_text.strip()) / pages < MIN_PDF_CHARS_PER_PAGE
        else []
    )
    return best_name, best_text, flags


def _split_section(section: str, limit: int) -> list[str]:
    if len(section) <= limit:
        return [section]
    out: list[str] = []
    cur = ""
    for para in section.split("\n\n"):
        piece = para + "\n\n"
        while len(piece) > limit:  # a single paragraph over the limit: hard cut
            if cur:
                out.append(cur)
                cur = ""
            cut = piece.rfind("\n", 0, limit) + 1 or limit  # keep lines whole
            out.append(piece[:cut])
            piece = piece[cut:]
        if len(cur) + len(piece) > limit:
            out.append(cur)
            cur = ""
        cur += piece
    if cur:
        out.append(cur)
    return out


def _fence_marker(line: str) -> str:
    """The backtick run that opens or closes a code fence on ``line``, else ""."""
    run = line[: len(line) - len(line.lstrip("`"))]
    return run if len(run) >= 3 else ""


def _sections(text: str) -> list[str]:
    """Cut ``text`` before each `# `/`## ` heading that is not inside a code fence."""
    sections: list[str] = []
    cur: list[str] = []
    fence = ""  # the open fence's marker; a `# ` line inside a fence is code
    for line in text.splitlines(keepends=True):
        marker = _fence_marker(line)
        if not fence and marker:
            fence = marker
        elif fence and marker.startswith(fence) and not line.strip("`\n\r "):
            fence = ""
        elif not fence and line.startswith(("# ", "## ")) and cur:
            sections.append("".join(cur))
            cur = []
        cur.append(line)
    if cur:
        sections.append("".join(cur))
    return sections


def _split(text: str, limit: int) -> list[str]:
    parts: list[str] = []
    cur_part = ""
    for section in _sections(text):
        for piece in _split_section(section, limit):
            if cur_part and len(cur_part) + len(piece) > limit:
                parts.append(cur_part)
                cur_part = ""
            cur_part += piece
    if cur_part:
        parts.append(cur_part)
    return parts


def _check_ingestable(raw_path: Path, suffix: str) -> None:
    if never_ingest(raw_path.name):
        raise RefusedSource(
            f"{raw_path.name} looks like a secret/credential file and is never ingested"
        )
    if suffix not in SUPPORTED:
        raise UnsupportedFormat(
            f"{suffix or raw_path.name} is not supported; "
            f"supported: {', '.join(sorted(SUPPORTED))}"
        )


def _source_rel(root: Path, raw_path: Path) -> str:
    try:
        rel = raw_path.resolve().relative_to((root / "raw").resolve())
    except ValueError:
        return "raw/" + raw_path.name
    return "raw/" + rel.as_posix()


def _pptx(
    raw_path: Path, source: str, sha: str, out_dir: Path
) -> tuple[str, list[Path]]:
    """Slide text, plus a separate notes file when the deck has speaker notes."""
    body = _markitdown(raw_path)
    notes = _pptx_notes(raw_path)
    if not notes:
        return body, []
    notes_path = out_dir / f"{sha}.notes.md"
    notes_path.write_text(
        _header(source, sha, _PPTX_CONVERTER) + notes, encoding="utf-8"
    )
    return body, [notes_path]


def _image_body(raw_path: Path) -> str:
    info = images.triage(raw_path)
    if info.reason:
        raise RefusedSource(info.reason)
    return (
        f"Image: {info.width}x{info.height} px. Content not extracted; needs vision.\n"
    )


def _svg_labels_block(raw_path: Path) -> str:
    found = svg.labels(raw_path)
    if not found:
        return "\nText in the image: (no text labels)\n"
    return "\nText in the image:\n\n" + "".join(f"- {t}\n" for t in found)


def _convert_body(
    raw_path: Path, suffix: str, source: str, sha: str, out_dir: Path, caps: Caps
) -> tuple[str, str, list[str], list[Path]]:
    """(converter, body, flags, extra output files) for one supported source."""
    if suffix in (".md", ".txt"):
        return "text", read_text(raw_path), [], []
    if suffix == ".docx":
        return "markitdown", _markitdown(raw_path), [], []
    if suffix == ".pptx":
        body, extra = _pptx(raw_path, source, sha, out_dir)
        return _PPTX_CONVERTER, body, [], extra
    if suffix in (_XLSX, ".csv"):
        rows = _xlsx_rows(raw_path) if suffix == _XLSX else _csv_rows(raw_path)
        body, csvs = sheets.convert_sheets(rows, out_dir, sha)
        return "sheets", body, ["large-sheet"] if csvs else [], csvs
    if suffix == ".pdf":
        converter, body, flags = _pdf(raw_path)
        return converter, body, flags, []
    if suffix in structured.SUFFIXES:
        head = _header(source, sha, structured.converter_for(suffix))
        converter, body, flags = structured.to_markdown(
            read_text(raw_path), suffix, _part_limit(head, caps)
        )
        return converter, body, flags, []
    if suffix in structured.MERMAID_SUFFIXES:
        head = _header(source, sha, "mermaid")
        body = structured.mermaid_body(read_text(raw_path), _part_limit(head, caps))
        return "mermaid", body, [], []
    if suffix == ".svg":
        body = _image_body(raw_path) + _svg_labels_block(raw_path)
        return "svg", body, ["needs-vision"], []
    return "image", _image_body(raw_path), ["needs-vision"], []


def _part_limit(head: str, caps: Caps) -> int:
    """Room for a part's body: split_chars less its header and the part line."""
    return max(caps.split_chars - len(head) - 32, 1)


def _write_outputs(
    out_dir: Path,
    source: str,
    sha: str,
    converter: str,
    body: str,
    caps: Caps,
    split: Splitter | None = None,
) -> tuple[list[Path], str, int]:
    """Write the primary file, plus parts when it exceeds split_chars or ``split``
    cuts it (a page with too many images to send at once).

    Returns the written paths, the primary text and the number of parts.
    """
    head = _header(source, sha, converter)
    text = head + body
    primary = out_dir / f"{sha}.md"
    primary.write_text(text, encoding="utf-8")
    outputs = [primary]
    limit = _part_limit(head, caps)
    chunks = split(body, limit) if split else []
    if len(chunks) <= 1 and len(text) <= caps.split_chars:
        return outputs, text, 1
    chunks = chunks or _split(body, limit)
    for n, chunk in enumerate(chunks, 1):
        p = out_dir / f"{sha}.p{n}.md"
        p.write_text(
            _header(source, sha, converter, f"{n}/{len(chunks)}") + chunk,
            encoding="utf-8",
        )
        outputs.append(p)
    return outputs, text, len(chunks)


def convert(
    root: Path, raw_path: Path, sha: str, caps: Caps, split: Splitter | None = None
) -> Conversion:
    suffix = raw_path.suffix.lower()
    _check_ingestable(raw_path, suffix)
    out_dir = root / CONVERTED_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    source = _source_rel(root, raw_path)
    try:
        converter, body, flags, extra = _convert_body(
            raw_path, suffix, source, sha, out_dir, caps
        )
    except WikiError:
        raise
    except Exception as exc:
        raise RefusedSource(
            f"{raw_path.name}: could not be read ({type(exc).__name__})"
        ) from exc
    outputs, text, parts = _write_outputs(
        out_dir, source, sha, converter, body, caps, split
    )
    return Conversion(
        converter=converter,
        outputs=[p.relative_to(root).as_posix() for p in [*outputs, *extra]],
        chars=len(text),
        parts=parts,
        flags=flags,
    )
