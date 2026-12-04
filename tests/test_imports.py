"""The read commands must not pay for the converters' heavy imports."""

import json
import subprocess
import sys

HEAVY = ("numpy", "PIL", "imagehash", "openpyxl", "rapidfuzz")


def test_read_path_skips_heavy_imports():
    code = (
        "import json, sys\n"
        "import llm_wiki.cli, llm_wiki.status, llm_wiki.search\n"
        "print(json.dumps(sorted({m.split('.')[0] for m in sys.modules})))\n"
    )
    out = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    ).stdout
    loaded = set(json.loads(out))
    assert loaded.isdisjoint(HEAVY), sorted(loaded & set(HEAVY))
