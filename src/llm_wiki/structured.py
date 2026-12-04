"""JSON and YAML source text to markdown: a fenced block, or one section per key."""

import json
import re
from typing import Any

import yaml

SUFFIXES = (".json", ".yaml", ".yml")
MERMAID_SUFFIXES = (".mmd", ".mermaid")
INVALID_FLAG = "invalid-structure"
_YAML_DOC = re.compile(r"^---(?:\s|$)")
_YAML_KEY = re.compile(r"^[^\s#%\-][^:\n]*:")


class _AnyTagLoader(yaml.SafeLoader):
    """SafeLoader that reads any tag (CloudFormation `!Ref`, GitLab `!reference`)."""


def _plain_node(loader: yaml.SafeLoader, _suffix: str, node: yaml.Node) -> Any:
    if isinstance(node, yaml.ScalarNode):
        return loader.construct_scalar(node)
    if isinstance(node, yaml.SequenceNode):
        return loader.construct_sequence(node, deep=True)
    if isinstance(node, yaml.MappingNode):
        return loader.construct_mapping(node, deep=True)
    return None


_AnyTagLoader.add_multi_constructor("", _plain_node)


def fence_block(text: str, lang: str) -> str:
    """``text`` in a code fence one backtick longer than any run inside it."""
    longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}{lang}\n{text.removesuffix(chr(10))}\n{fence}\n"


def _title(key: object) -> str:
    return " ".join(str(key).split()) or '""'


def _section(title: str, text: str, lang: str) -> str:
    return f"## {_title(title)}\n\n{fence_block(text, lang)}\n"


def _dump(value: Any) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False)


def _json_sections(data: Any, limit: int) -> str | None:
    if isinstance(data, dict) and data:
        return "".join(_section(k, _dump(v), "json") for k, v in data.items())
    if not isinstance(data, list) or not data:
        return None
    out: list[str] = []
    start, size = 0, 0
    for i, item in enumerate(data):
        n = len(_dump(item))
        if i > start and size + n > limit // 2:
            out.append(_section(f"[{start}..{i - 1}]", _dump(data[start:i]), "json"))
            start, size = i, 0
        size += n
    out.append(_section(f"[{start}..{len(data) - 1}]", _dump(data[start:]), "json"))
    return "".join(out)


def _yaml_sections(text: str) -> str | None:
    sections: list[tuple[str, list[str]]] = []
    lead: list[str] = []
    document = 1
    seen_content = False
    for line in text.splitlines(keepends=True):
        title = None
        if _YAML_DOC.match(line):
            if seen_content:
                document += 1
            title = f"document {document}"
        elif _YAML_KEY.match(line):
            title = line.split(":", 1)[0].strip()
        if line.strip() and not line.lstrip().startswith("#"):
            seen_content = True
        if title is not None:
            sections.append((title, [line]))
        elif sections:
            sections[-1][1].append(line)
        else:
            lead.append(line)
    if not sections:
        return None
    first_title, first_lines = sections[0]
    sections[0] = (first_title, lead + first_lines)
    return "".join(_section(t, "".join(lines), "yaml") for t, lines in sections)


def mermaid_body(text: str, limit: int) -> str:
    """A Mermaid source in one fence, or one ``## lines a-b`` fence per chunk."""
    small = fence_block(text, "mermaid")
    if len(small) <= limit:
        return small
    budget = max(limit // 2, 1)
    chunks: list[tuple[int, int, str]] = []
    first, buf = 1, ""
    lines = text.splitlines(keepends=True)
    for n, line in enumerate(lines, start=1):
        if len(line) > budget:
            if buf:
                chunks.append((first, n - 1, buf))
            chunks.extend(
                (n, n, line[i : i + budget]) for i in range(0, len(line), budget)
            )
            first, buf = n + 1, ""
            continue
        if buf and len(buf) + len(line) > budget:
            chunks.append((first, n - 1, buf))
            first, buf = n, ""
        buf += line
    if buf:
        chunks.append((first, len(lines), buf))
    return "".join(
        _section(f"lines {a}\u2013{b}", chunk, "mermaid") for a, b, chunk in chunks
    )


def _parse(text: str, lang: str) -> tuple[bool, Any]:
    try:
        if lang == "json":
            return True, json.loads(text)
        # _AnyTagLoader is a SafeLoader: unknown tags build plain data, never objects
        return True, list(yaml.load_all(text, Loader=_AnyTagLoader))
    except Exception:  # noqa: BLE001  any loader failure is a flag, never a refusal
        return False, None


def converter_for(suffix: str) -> str:
    return "json" if suffix == ".json" else "yaml"


def to_markdown(text: str, suffix: str, limit: int) -> tuple[str, str, list[str]]:
    """(converter, body, flags) for the text of a ``.json``/``.yaml``/``.yml`` file.

    A file within ``limit`` keeps its raw text in one fence. A larger one gets a
    ``## <key>`` section per top-level key, which the converted-text splitter
    cuts at. A file that does not parse is kept whole and flagged.
    """
    lang = converter_for(suffix)
    ok, data = _parse(text, lang)
    small = fence_block(text, lang)
    if not ok:
        return lang, small, [INVALID_FLAG]
    if len(small) > limit:
        body = _json_sections(data, limit) if lang == "json" else _yaml_sections(text)
        if body is not None:
            return lang, body, []
    return lang, small, []
