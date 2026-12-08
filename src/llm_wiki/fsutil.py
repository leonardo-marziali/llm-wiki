"""File copies that keep only what the tool needs: the content and the mode."""

import shutil
from pathlib import Path


def copy_file(src: str | Path, dst: str | Path) -> None:
    """Copy ``src`` to ``dst`` with its content and mode, never its xattrs.

    ``shutil.copy2`` copies xattrs too, and ``getxattr`` can fail with EIO on a
    virtiofs mount of a file a macOS agent has tagged. Nothing reads the mtime.
    """
    shutil.copyfile(src, dst)
    shutil.copymode(src, dst)
