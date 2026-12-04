import base64
import io
import urllib.request
from pathlib import Path

import cairosvg
import cairosvg.url
import pytest
from PIL import Image

from llm_wiki import svg
from llm_wiki.errors import RefusedSource

NS = 'xmlns="http://www.w3.org/2000/svg"'


def _write(tmp_path: Path, body: bytes | str, name: str = "a.svg") -> Path:
    path = tmp_path / name
    path.write_bytes(body.encode() if isinstance(body, str) else body)
    return path


def _red_png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (20, 20), (255, 0, 0)).save(buf, "PNG")
    return buf.getvalue()


def _has_red(img: Image.Image) -> bool:
    d = img.convert("RGB").tobytes()
    return any(
        r > 200 and g < 60 and b < 60
        for r, g, b in zip(d[0::3], d[1::3], d[2::3], strict=True)
    )


def test_render_size(tmp_path):
    path = _write(
        tmp_path,
        f'<svg {NS} width="200" height="100"><rect width="50" height="50"/></svg>',
    )
    img = svg.render(path)
    assert img.size == (200, 100)
    assert img.mode == "RGBA"


def test_render_viewbox_only(tmp_path):
    path = _write(tmp_path, f'<svg {NS} width="100%" viewBox="0 0 400 200"/>')
    w, h = svg.render(path).size
    assert w > 0 and h > 0
    assert w / h == pytest.approx(2, rel=0.02)


def test_render_caps_long_side(tmp_path):
    path = _write(tmp_path, f'<svg {NS} width="100000" height="50000"/>')
    w, h = svg.render(path).size
    assert max(w, h) <= 1568
    assert w / h == pytest.approx(2, rel=0.02)


def test_render_fetches_nothing(tmp_path, monkeypatch):
    (tmp_path / "secret.png").write_bytes(_red_png())

    def boom(*args, **kwargs):
        raise AssertionError("network or file fetch attempted")

    monkeypatch.chdir(tmp_path)  # so "secret.png" would resolve if fetched
    monkeypatch.setattr(cairosvg.url, "urlopen", boom)
    monkeypatch.setattr(urllib.request, "urlopen", boom)
    path = _write(
        tmp_path,
        f'<svg {NS} xmlns:xlink="http://www.w3.org/1999/xlink" '
        'width="100" height="100">'
        f'<image href="file://{tmp_path}/secret.png" width="20" height="20"/>'
        '<image href="http://127.0.0.1:9/x.png" x="30" width="20" height="20"/>'
        '<image href="secret.png" x="60" width="20" height="20"/>'
        "</svg>",
    )
    img = svg.render(path)
    assert img.size == (100, 100)
    assert not _has_red(img)


def test_render_data_uri_allowed(tmp_path):
    b64 = base64.b64encode(_red_png()).decode()
    path = _write(
        tmp_path,
        f'<svg {NS} width="40" height="40">'
        f'<image href="data:image/png;base64,{b64}" width="40" height="40"/></svg>',
    )
    assert _has_red(svg.render(path))


def test_render_broken_raises(tmp_path):
    path = _write(tmp_path, b"<svg")
    with pytest.raises(RefusedSource, match="unreadable image"):
        svg.render(path)


def test_render_without_libcairo(tmp_path, monkeypatch):
    def no_cairo(*args, **kwargs):
        raise OSError("no library called cairo")

    monkeypatch.setattr(cairosvg.surface, "PNGSurface", no_cairo)
    path = _write(tmp_path, f'<svg {NS} width="10" height="10"/>')
    with pytest.raises(RefusedSource, match="libcairo"):
        svg.render(path)


def test_labels(tmp_path):
    path = _write(
        tmp_path,
        f"<svg {NS}><title>Order flow</title>"
        "<text>API <tspan>Gateway</tspan></text>"
        "<foreignObject><div><span><p>Orders  DB</p></span></div></foreignObject>"
        "<switch><foreignObject><div>Queue</div></foreignObject>"
        "<text>Queue</text></switch></svg>",
    )
    assert svg.labels(path) == ["Order flow", "API Gateway", "Orders DB", "Queue"]


def test_labels_break_and_siblings_keep_words_apart(tmp_path):
    path = _write(
        tmp_path,
        f"<svg {NS}><foreignObject><div><p>Order<br/>Service</p></div>"
        "</foreignObject><foreignObject><div><span>A</span><span>B</span></div>"
        "</foreignObject></svg>",
    )
    assert svg.labels(path) == ["Order Service", "A B"]


def test_labels_parse_error_is_empty(tmp_path):
    assert svg.labels(_write(tmp_path, b"<svg")) == []


def test_unavailable_none_when_installed():
    assert svg.unavailable() is None
