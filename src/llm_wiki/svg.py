"""Render SVG files to pixels and list their text labels.

Nothing is fetched while rendering: only `data:` URLs resolve. cairosvg is
imported inside the functions because importing it loads libcairo, which may
be missing. PIL is imported there too, to keep numpy out of commands that never
render.
"""

from __future__ import annotations

import io
import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING

from llm_wiki.errors import RefusedSource

if TYPE_CHECKING:
    from PIL import Image

_PROBE = b'<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40"/>'


def _refuse(url, *args, **kwargs):
    """Fetch a `data:` URL; answer every other URL with an empty SVG, no I/O.

    cairosvg does not skip an image whose fetch raises: the whole render
    fails. So a refusal returns the placeholder cairosvg's own safe_fetch uses.
    """
    from cairosvg.url import fetch

    if isinstance(url, str) and url.startswith("data:"):
        return fetch(url, *args, **kwargs)
    return b'<svg width="1" height="1"></svg>'


def _tree(data: bytes):
    from cairosvg.parser import Tree

    return Tree(bytestring=data, url_fetcher=_refuse, unsafe=False)


def _natural_size(tree) -> tuple[float, float]:
    from cairosvg.helpers import node_format

    # Stand-in for a surface: percentages resolve to 0, so a viewBox decides.
    surface = SimpleNamespace(dpi=96, font_size=16, context_width=0, context_height=0)
    width, height, _ = node_format(surface, tree)
    if not width or not height or width < 0 or height < 0:
        raise ValueError("the SVG size is undefined")
    return width, height


def _render_bytes(data: bytes) -> Image.Image:
    from cairosvg import surface

    from llm_wiki.images import VISION_MAX_SIDE, pil  # lazy: images imports svg

    # cairosvg.svg2png takes no url_fetcher, so build the tree and surface here.
    tree = _tree(data)
    width, height = _natural_size(tree)
    scale = min(1.0, VISION_MAX_SIDE / max(width, height))
    out = io.BytesIO()
    # cairosvg's stub says int; a float scale works.
    inst = surface.PNGSurface(
        tree,
        out,
        96,
        scale=scale,  # pyright: ignore[reportArgumentType]
        background_color="white",
    )
    inst.finish()
    img = pil().open(io.BytesIO(out.getvalue())).convert("RGBA")
    img.load()
    return img


def _render(data: bytes, name: str) -> Image.Image:
    try:
        return _render_bytes(data)
    except OSError as e:
        if "cairo" in str(e).lower():
            raise RefusedSource(
                f"{name}: SVG needs libcairo, which is not installed"
            ) from e
        raise RefusedSource(f"unreadable image: {name}") from e
    except Exception as e:
        raise RefusedSource(f"unreadable image: {name}") from e


def render(path: Path) -> Image.Image:
    """Render an SVG to RGBA on white, long side at most 1568 px."""
    try:
        data = path.read_bytes()
    except OSError as e:
        raise RefusedSource(f"unreadable image: {path.name}") from e
    return _render(data, path.name)


def _text(el: ET.Element) -> str:
    return " ".join(" ".join(el.itertext()).split())


def labels(path: Path) -> list[str]:
    """Text labels in document order, without empty strings or duplicates."""
    try:
        root = ET.fromstring(path.read_bytes())
    except (ET.ParseError, ValueError, OSError):
        return []
    found: list[str] = []

    def walk(el: ET.Element) -> None:
        tag = el.tag.rsplit("}", 1)[-1] if isinstance(el.tag, str) else ""
        if tag in ("title", "desc", "text", "foreignObject"):
            found.append(_text(el))
            return
        for child in el:
            walk(child)

    walk(root)
    return list(dict.fromkeys(t for t in found if t))


def unavailable() -> str | None:
    """None when a tiny SVG renders, else a one-line reason."""
    try:
        _render(_PROBE, "probe.svg")
    except RefusedSource as e:
        return str(e)
    return None
