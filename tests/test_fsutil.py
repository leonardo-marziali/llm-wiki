import errno
import shutil
import stat

import pytest

from llm_wiki.fsutil import copy_file


def test_copy_file_keeps_content_and_mode(tmp_path):
    src = tmp_path / "run.sh"
    src.write_text("#!/bin/sh\necho hi\n", encoding="utf-8")
    src.chmod(0o755)
    dst = tmp_path / "copy.sh"
    copy_file(src, dst)
    assert dst.read_text(encoding="utf-8") == "#!/bin/sh\necho hi\n"
    assert stat.S_IMODE(dst.stat().st_mode) == 0o755


def test_copy2_fails_on_broken_xattrs(tmp_path, broken_xattrs):
    src = tmp_path / "a.md"
    src.write_text("# A\n", encoding="utf-8")
    with pytest.raises(OSError) as exc:
        shutil.copy2(src, tmp_path / "b.md")
    assert exc.value.errno == errno.EIO


def test_copy_file_ignores_broken_xattrs(tmp_path, broken_xattrs):
    src = tmp_path / "a.md"
    src.write_text("# A\n", encoding="utf-8")
    copy_file(src, tmp_path / "b.md")
    assert (tmp_path / "b.md").read_text(encoding="utf-8") == "# A\n"


def test_move_with_copy_file_ignores_broken_xattrs(
    tmp_path, broken_xattrs, monkeypatch
):
    """A move across mounts (rename fails) copies with copy_file, not copy2."""
    src = tmp_path / "a.md"
    src.write_text("# A\n", encoding="utf-8")

    def cross_device(*args, **kwargs):
        raise OSError(errno.EXDEV, "Invalid cross-device link")

    monkeypatch.setattr("os.rename", cross_device)
    shutil.move(str(src), tmp_path / "b.md", copy_function=copy_file)
    assert (tmp_path / "b.md").read_text(encoding="utf-8") == "# A\n"
    assert not src.exists()
