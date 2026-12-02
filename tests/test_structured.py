import itertools
import json
import re

import pytest

from llm_wiki.structured import to_markdown


def headings(body: str) -> list[str]:
    return [line[3:] for line in body.splitlines() if line.startswith("## ")]


def test_small_json_is_raw_in_one_fence():
    assert to_markdown('{"a": 1}\n', ".json", 1000) == (
        "json",
        '```json\n{"a": 1}\n```\n',
        [],
    )


@pytest.mark.parametrize("suffix", [".yaml", ".yml"])
def test_small_yaml_and_yml(suffix):
    text = "# settings\nname: demo  # inline\nport: 8080\n"
    converter, body, flags = to_markdown(text, suffix, 1000)
    assert converter == "yaml"
    assert flags == []
    assert body.startswith("```yaml\n")
    assert text.rstrip("\n") in body


def test_fence_longer_than_inner_backticks():
    text = "doc: |\n  ```sh\n  make\n  ```\n"
    _, body, _ = to_markdown(text, ".yaml", 1000)
    assert body.startswith("````yaml\n")
    assert body.endswith("\n````\n")


def test_large_json_object_sections():
    obj = {
        "info": {"title": "x" * 100},
        "paths": {"/users": {"get": {"summary": "y" * 100}}},
        "components": {"schemas": {"User": {"type": "object"}}},
    }
    _, body, flags = to_markdown(json.dumps(obj), ".json", 200)
    assert flags == []
    assert headings(body) == ["info", "paths", "components"]
    for name in obj:
        assert f"## {name}\n\n```json\n" in body


def test_large_json_list_chunks():
    items = [{"id": i, "name": f"item-{i}"} for i in range(50)]
    _, body, _ = to_markdown(json.dumps(items), ".json", 400)
    titles = headings(body)
    assert all(re.fullmatch(r"\[\d+\.\.\d+\]", t) for t in titles)
    ranges = [tuple(map(int, re.findall(r"\d+", t))) for t in titles]
    assert len(ranges) >= 2
    assert ranges[0][0] == 0
    assert ranges[-1][1] == 49
    for (_, end), (start, _) in itertools.pairwise(ranges):
        assert start == end + 1


def test_large_yaml_splits_at_keys_and_documents():
    text = "# top comment\na: 1\nb:\n  c: 2\n---\nd: 3\n"
    _, body, flags = to_markdown(text, ".yaml", 10)
    assert flags == []
    assert headings(body) == ["a", "b", "document 2", "d"]
    a_section = body.split("## b")[0]
    assert "# top comment" in a_section


def test_custom_tags_are_valid():
    assert to_markdown("Value: !Ref Bucket\n", ".yaml", 1000)[2] == []


@pytest.mark.parametrize(
    ("text", "suffix"), [('{"a": ', ".json"), ("a: [1, 2\n", ".yaml")]
)
def test_invalid_json_and_yaml_flagged_not_refused(text, suffix):
    _, body, flags = to_markdown(text, suffix, 1)
    assert flags == ["invalid-structure"]
    assert headings(body) == []
    assert text.rstrip("\n") in body


@pytest.mark.parametrize(
    ("text", "suffix", "limit"),
    [("", ".yaml", 1000), ("{}", ".json", 1000), ('"' + "x" * 50 + '"', ".json", 10)],
)
def test_empty_and_scalar_inputs(text, suffix, limit):
    _, body, flags = to_markdown(text, suffix, limit)
    assert flags == []
    assert headings(body) == []
    assert body.count("```") == 2


def test_heading_collapses_newlines():
    obj = {"a\nb": "v" * 50, "c": "w" * 50}
    _, body, _ = to_markdown(json.dumps(obj), ".json", 20)
    assert "## a b\n" in body.splitlines(keepends=True)


def test_any_loader_error_is_flagged_not_raised():
    assert to_markdown("a: !!timestamp foo\n", ".yaml", 1000)[2] == [
        "invalid-structure"
    ]
