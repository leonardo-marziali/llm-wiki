import dataclasses
import json

import pytest

from llm_wiki import images
from llm_wiki.caps import HARD_CAPS
from llm_wiki.convert import SUPPORTED, convert
from llm_wiki.errors import RefusedSource, UnsupportedFormat

SHA = "a" * 64


@pytest.fixture
def root(tmp_path):
    (tmp_path / "raw").mkdir()
    return tmp_path


def out(root, conv, i=0):
    return (root / conv.outputs[i]).read_text(encoding="utf-8")


def test_txt_copied_with_header(root):
    p = root / "raw" / "a.txt"
    p.write_text("hello world", encoding="utf-8")
    c = convert(root, p, SHA, HARD_CAPS)
    assert c.converter == "text"
    assert c.parts == 1
    assert c.flags == []
    assert c.outputs[0] == f".wiki/converted/{SHA}.md"
    text = out(root, c)
    assert text.startswith(
        f"---\nsource: raw/a.txt\nsha256: {SHA}\nconverter: text\n---\n"
    )
    assert "hello world" in text


def test_latin1_txt_and_bom_csv(root, make_csv):
    t = root / "raw" / "l.txt"
    t.write_bytes("caf\xe9 \x81".encode("latin-1"))
    assert out(root, convert(root, t, SHA, HARD_CAPS)).startswith("---\nsource:")
    c = root / "raw" / "b.csv"
    make_csv(c, [["a", "b"], ["1", "2"]], encoding="utf-8-sig")
    text = out(root, convert(root, c, SHA, HARD_CAPS))
    assert text.startswith("---\nsource:")
    assert "| a | b |" in text


def test_docx_headings_survive(root, make_docx):
    p = make_docx(
        root / "raw" / "d.docx",
        [("h1", "Title"), ("p", "intro"), ("h2", "Section A"), ("p", "body")],
    )
    text = out(root, convert(root, p, SHA, HARD_CAPS))
    assert "# Title" in text
    assert "## Section A" in text


def test_pptx_notes_extracted(root, make_pptx):
    p = make_pptx(
        root / "raw" / "s.pptx",
        [("One", ["x"], ""), ("Two", ["y"], "remember the demo")],
    )
    c = convert(root, p, SHA, HARD_CAPS)
    assert c.converter == "markitdown+pptx-notes"
    notes = (root / ".wiki/converted" / f"{SHA}.notes.md").read_text()
    assert "Slide 2" in notes
    assert "remember the demo" in notes
    assert "Slide 1" not in notes
    assert f".wiki/converted/{SHA}.notes.md" in c.outputs


def test_pptx_without_notes_has_no_notes_file(root, make_pptx):
    p = make_pptx(root / "raw" / "s.pptx", [("One", ["x"], "")])
    c = convert(root, p, SHA, HARD_CAPS)
    assert not any(o.endswith(".notes.md") for o in c.outputs)


def test_xlsx_small_inline_large_csv_profile(root, make_xlsx):
    small = [["a", "b", "c"]] + [[str(i), str(i * 2), "x"] for i in range(4)]
    large = [["id", "kind", "n", "note"]] + [
        [str(i), "k" + str(i % 3), str(i), f"note {i}"] for i in range(299)
    ]
    p = make_xlsx(root / "raw" / "w.xlsx", {"small": small, "large": large})
    c = convert(root, p, SHA, HARD_CAPS)
    text = out(root, c)
    assert c.converter == "sheets"
    assert c.flags == ["large-sheet"]
    assert "## Sheet: small" in text
    assert "| a | b | c |" in text
    assert "## Sheet: large" in text
    assert "rows: 300" in text
    assert "kind: k0, k1, k2" in text
    assert f".wiki/converted/{SHA}.large.csv" in c.outputs
    assert (root / f".wiki/converted/{SHA}.large.csv").exists()


def test_text_pdf_no_flag(root, make_text_pdf):
    p = make_text_pdf(root / "raw" / "t.pdf", ["Quarterly report. " * 20])
    c = convert(root, p, SHA, HARD_CAPS)
    assert c.flags == []
    assert c.converter in {"markitdown", "pypdf"}
    assert "Quarterly report" in out(root, c)


def test_scanned_pdf_flagged_needs_vision(root, make_scanned_pdf):
    p = make_scanned_pdf(root / "raw" / "s.pdf")
    assert "needs-vision" in convert(root, p, SHA, HARD_CAPS).flags


def test_png_stub_and_flag(root, make_png):
    p = make_png(root / "raw" / "i.png", (64, 48))
    c = convert(root, p, SHA, HARD_CAPS)
    assert c.converter == "image"
    assert c.flags == ["needs-vision"]
    assert "64x48" in out(root, c)


def test_tiny_image_refused(root, make_png):
    p = make_png(root / "raw" / "t.png", (16, 16), rects=())
    with pytest.raises(RefusedSource, match="image too small"):
        convert(root, p, SHA, HARD_CAPS)


def test_never_ingest_refused(root):
    p = root / "raw" / "id_rsa.pem"
    p.write_text("-----BEGIN PRIVATE KEY-----")
    with pytest.raises(RefusedSource):
        convert(root, p, SHA, HARD_CAPS)


def test_unsupported_format_raises(root):
    p = root / "raw" / "x.xml"
    p.write_text("<a/>")
    with pytest.raises(
        UnsupportedFormat, match=r"\.xml is not supported; supported: .*\.pdf"
    ):
        convert(root, p, SHA, HARD_CAPS)
    assert ".pdf" in SUPPORTED


def test_uppercase_extension_routes(root, make_pptx):
    p = make_pptx(root / "raw" / "Arch Overview.PPTX", [("One", ["x"], "n")])
    assert convert(root, p, SHA, HARD_CAPS).converter == "markitdown+pptx-notes"


def test_large_text_split_into_parts(root):
    p = root / "raw" / "big.md"
    p.write_text(
        "".join(f"## Sec {i}\n\n" + ("word " * 2000) + "\n\n" for i in range(20))
    )
    c = convert(root, p, SHA, HARD_CAPS)
    assert c.chars > 200_000 - 10_000
    assert c.parts >= 3
    for n in range(1, c.parts + 1):
        assert len(out_part(root, n)) <= 80_000


def out_part(root, n):
    return (root / f".wiki/converted/{SHA}.p{n}.md").read_text()


def test_single_huge_section_hard_split(root):
    p = root / "raw" / "one.md"
    p.write_text("# T\n\n" + "\n\n".join("para " * 3000 for _ in range(15)))
    c = convert(root, p, SHA, HARD_CAPS)
    assert c.parts >= 2
    assert all(len(out_part(root, n)) <= 80_000 for n in range(1, c.parts + 1))


def test_near_duplicate_phash(tmp_path, make_png):
    a = make_png(tmp_path / "a.png", (128, 128), rects=((10, 10, 90, 90),))
    b = make_png(tmp_path / "b.png", (128, 128), rects=((10, 10, 91, 90),))
    c = make_png(
        tmp_path / "c.png",
        (128, 128),
        rects=((0, 0, 127, 20), (0, 100, 20, 127), (60, 40, 120, 70)),
    )
    ha, hb, hc = (images.triage(x).phash for x in (a, b, c))
    assert images.near_duplicate(hb, {"a": ha}) == "a"
    assert images.near_duplicate(hc, {"a": ha}, max_distance=0) is None
    assert images.triage(a).reason is None


@pytest.mark.parametrize("suffix", [".docx", ".pptx", ".xlsx", ".pdf"])
def test_corrupt_file_refused(root, suffix):
    p = root / "raw" / f"bad{suffix}"
    p.write_bytes(bytes(range(256)) * 4)
    with pytest.raises(RefusedSource, match="could not be read"):
        convert(root, p, SHA, HARD_CAPS)


def test_sheet_rows_carry_their_sheet_row_number(root, make_xlsx):
    rows = [["a", "b", "c"]] + [[str(i), "x", "y"] for i in range(3)]
    p = make_xlsx(root / "raw" / "w.xlsx", {"s": rows})
    text = out(root, convert(root, p, SHA, HARD_CAPS))
    assert "- range: A1:C4 (row 1 is the header)" in text
    assert "| (row) | a | b | c |" in text
    assert "| 2 | 0 | x | y |" in text
    assert "| 4 | 2 | x | y |" in text


def test_large_sheet_profile_numbered(root, make_xlsx):
    rows = [["id", "n"]] + [[str(i), str(i)] for i in range(250)]
    p = make_xlsx(root / "raw" / "w.xlsx", {"big": rows})
    text = out(root, convert(root, p, SHA, HARD_CAPS))
    assert "- range: A1:B251 (row 1 is the header)" in text
    assert "| (row) | id | n |" in text
    assert "| 2 | 0 | 0 |" in text


def test_blank_only_csv_is_empty(root):
    p = root / "raw" / "b.csv"
    p.write_text("\n\n,\n", encoding="utf-8")
    c = convert(root, p, SHA, HARD_CAPS)
    assert "(empty)" in out(root, c)


def test_table_below_blank_rows_numbered_from_its_header(root, make_xlsx):
    rows = [["", ""], ["", ""], ["", ""], ["h1", "h2"], ["1", "2"]]
    p = make_xlsx(root / "raw" / "w.xlsx", {"s": rows})
    text = out(root, convert(root, p, SHA, HARD_CAPS))
    assert "- range: A4:B5 (row 4 is the header)" in text
    assert "| (row) | h1 | h2 |" in text
    assert "| 5 | 1 | 2 |" in text


def test_long_cells_kept_up_to_the_cap(root):
    kept, long = "k" * 900, "z" * 1500
    p = root / "raw" / "c.csv"
    p.write_text(f"a,b\n{kept},{long}\n", encoding="utf-8")
    text = out(root, convert(root, p, SHA, HARD_CAPS))
    assert f"| {kept} |" in text
    assert f"| {'z' * 1000}… |" in text


def test_csv_quoted_newline_survives(root):
    p = root / "raw" / "q.csv"
    p.write_text('a,b\n"line1\nline2",x\n', encoding="utf-8")
    c = convert(root, p, SHA, HARD_CAPS)
    assert "line1 line2" in out(root, c)


def test_sheet_slug_collision_distinct_csvs(root, make_xlsx):
    rows = [["a", "b"]] + [[str(i), "x"] for i in range(250)]
    p = make_xlsx(root / "raw" / "w.xlsx", {"A b": rows, "A-b": rows})
    c = convert(root, p, SHA, HARD_CAPS)
    csvs = [o for o in c.outputs if o.endswith(".csv")]
    assert len(csvs) == 2
    assert len(set(csvs)) == 2


def test_xlsx_trailing_empty_trimmed(root, make_xlsx):
    import openpyxl
    from openpyxl.cell.cell import Cell

    p = make_xlsx(
        root / "raw" / "t.xlsx", {"s": [["a", "b", "c"]] + [["1", "2", "3"]] * 4}
    )
    wb = openpyxl.load_workbook(p)
    cell = wb["s"].cell(row=500, column=40)
    assert isinstance(cell, Cell)
    cell.value = ""
    cell.number_format = "0.00"
    wb.save(p)
    c = convert(root, p, SHA, HARD_CAPS)
    assert c.flags == []
    assert "| a | b | c |" in out(root, c)


def test_split_parts_carry_header_and_part_line(root):
    p = root / "raw" / "big.md"
    p.write_text(
        "".join(f"## Sec {i}\n\n" + ("word " * 2000) + "\n\n" for i in range(20))
    )
    c = convert(root, p, SHA, HARD_CAPS)
    for n in range(1, c.parts + 1):
        t = out_part(root, n)
        assert t.startswith(
            f"---\nsource: raw/big.md\nsha256: {SHA}\nconverter: text\n"
        )
        assert f"part: {n}/{c.parts}\n---" in t
        assert len(t) <= 80_000


@pytest.mark.parametrize(
    ("name", "converter"),
    [
        ("c.json", "json"),
        ("c.yaml", "yaml"),
        ("c.yml", "yaml"),
        ("C.JSON", "json"),
        ("C.YML", "yaml"),
    ],
)
def test_json_yaml_supported(root, name, converter):
    raw = '{"name": "demo"}\n' if converter == "json" else "name: demo  # note\n"
    p = root / "raw" / name
    p.write_text(raw, encoding="utf-8")
    c = convert(root, p, SHA, HARD_CAPS)
    assert (c.converter, c.parts, c.flags) == (converter, 1, [])
    assert f"```{converter}\n{raw}```\n" in out(root, c)


def test_large_json_split_on_keys(root):
    caps = dataclasses.replace(HARD_CAPS, split_chars=3000)
    keys = [f"key{i}" for i in range(6)]
    p = root / "raw" / "big.json"
    p.write_text(json.dumps({k: "v" * 1500 for k in keys}), encoding="utf-8")
    c = convert(root, p, SHA, caps)
    assert c.parts >= 2
    parts = [out_part(root, n) for n in range(1, c.parts + 1)]
    assert all(len(text) <= 3000 for text in parts)
    for k in keys:
        assert any(f"## {k}\n" in text for text in parts), k


def test_postman_environment_json_still_refused(root):
    p = root / "raw" / "x.postman_environment.json"
    p.write_text("{}")
    with pytest.raises(RefusedSource, match="never ingested"):
        convert(root, p, SHA, HARD_CAPS)


def _fences_balanced(text: str) -> bool:
    return sum(line.startswith("```") for line in text.splitlines()) % 2 == 0


def _part_files(root, conv):
    return [(root / o).read_text(encoding="utf-8") for o in conv.outputs[1:]]


def test_hard_cut_keeps_a_config_line_whole(root):
    caps = dataclasses.replace(HARD_CAPS, split_chars=3000)
    secret = "Zq9vT4mW8rK2pL7x"
    p = root / "raw" / "big.json"
    for pad in range(2800, 3000, 3):  # one of these puts a cut inside the line
        data = {"s": {"a": "v" * pad, "db": {"password": secret}, "b": "w" * 6000}}
        p.write_text(json.dumps(data), encoding="utf-8")
        c = convert(root, p, SHA, caps)
        lines = [ln for part in _part_files(root, c) for ln in part.splitlines()]
        assert any(secret in ln for ln in lines), pad
        assert not any("password" in ln and secret not in ln for ln in lines), pad


def test_column0_yaml_comments_never_cut_inside_a_fence(root):
    caps = dataclasses.replace(HARD_CAPS, split_chars=3000)
    p = root / "raw" / "values.yaml"
    for opts in range(6, 30):  # vary section sizes so a cut lands on a comment
        text = "".join(
            f"# ------ section {i} ------\nkey{i}:\n"
            + "".join(f"  opt{j}: value-{j}\n" for j in range(opts))
            for i in range(25)
        )
        p.write_text(text, encoding="utf-8")
        c = convert(root, p, SHA, caps)
        assert c.parts >= 2, opts
        assert all(_fences_balanced(part) for part in _part_files(root, c)), opts


def test_config_just_under_the_limit_splits_on_keys(root):
    caps = dataclasses.replace(HARD_CAPS, split_chars=3000)
    text = "".join(f"key{i}:\n  value: {'x' * 40}\n" for i in range(60))[:2950]
    text = text[: text.rfind("\n") + 1]
    p = root / "raw" / "near.yaml"
    p.write_text(text, encoding="utf-8")
    c = convert(root, p, SHA, caps)
    for part in _part_files(root, c):
        assert _fences_balanced(part)
        assert "\n## key" in part


def _svg(root, name, body, size="width='200' height='100'"):
    p = root / "raw" / name
    p.write_text(
        f"<svg xmlns='http://www.w3.org/2000/svg' {size}>{body}</svg>",
        encoding="utf-8",
    )
    return p


def test_svg_body_lists_labels(root):
    p = _svg(root, "a.svg", "<text x='5' y='20'>Billing</text>")
    c = convert(root, p, SHA, HARD_CAPS)
    assert c.converter == "svg"
    assert c.flags == ["needs-vision"]
    text = out(root, c)
    assert "200x100" in text
    assert "Text in the image:" in text
    assert "- Billing" in text


def test_svg_tiny_refused(root):
    p = _svg(root, "t.svg", "<rect width='5' height='5'/>", "width='16' height='16'")
    with pytest.raises(RefusedSource, match="image too small"):
        convert(root, p, SHA, HARD_CAPS)


def test_svg_without_labels(root):
    p = _svg(root, "n.svg", "<rect width='50' height='50'/>")
    text = out(root, convert(root, p, SHA, HARD_CAPS))
    assert "Text in the image: (no text labels)" in text


def test_triage_svg(root):
    p = _svg(root, "s.svg", "<rect x='10' y='10' width='80' height='40'/>")
    a = images.triage(p)
    assert (a.width, a.height) == (200, 100)
    assert a.reason is None
    assert a.phash == images.triage(p).phash


@pytest.mark.parametrize("suffix", [".mmd", ".mermaid"])
def test_mmd_and_mermaid_supported(root, suffix):
    p = root / "raw" / f"flow{suffix}"
    p.write_text("flowchart LR\n  A-->B\n", encoding="utf-8")
    c = convert(root, p, SHA, HARD_CAPS)
    assert c.converter == "mermaid"
    assert c.flags == []
    assert "```mermaid\n" in out(root, c)


def test_large_mmd_parts_keep_fences_whole(root):
    caps = dataclasses.replace(HARD_CAPS, split_chars=3000)
    p = root / "raw" / "big.mmd"
    text = "flowchart LR\n" + "".join(f"  N{i}-->N{i + 1}\n" for i in range(600))
    p.write_text(text, encoding="utf-8")
    c = convert(root, p, SHA, caps)
    assert c.parts > 1
    for part in _part_files(root, c):
        assert _fences_balanced(part)


def test_mmd_with_one_huge_line_keeps_fences_whole(root):
    caps = dataclasses.replace(HARD_CAPS, split_chars=3000)
    p = root / "raw" / "wide.mmd"
    text = "flowchart LR\n  A-->B\n" + "  C[" + "x" * 5000 + "]\n  D-->E\n"
    p.write_text(text, encoding="utf-8")
    c = convert(root, p, SHA, caps)
    assert c.parts > 1
    for part in _part_files(root, c):
        assert _fences_balanced(part)
        assert len(part) <= caps.split_chars
