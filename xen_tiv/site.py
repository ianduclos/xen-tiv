"""Building the page as plain files, to be put on any web host: the Python then runs in the visitor's browser.

The site is the page as it is, plus the package's Python files in one zip,
and a mark in index.html that tells the page to run them itself.
"""

import shutil
import zipfile
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
MARK = '<html lang="en"', '<html lang="en" data-python="browser"'


def build(folder: Path) -> None:
    """Writes the site into `folder`, which must be new or empty."""
    if folder.exists() and any(folder.iterdir()):
        raise ValueError(f"{folder} is not empty")
    shutil.copytree(PACKAGE / "page", folder, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".*"))
    index = folder / "index.html"
    text = index.read_text(encoding="utf-8")
    if text.count(MARK[0]) != 1:
        raise ValueError("index.html does not begin as expected")
    index.write_text(text.replace(*MARK), encoding="utf-8")
    with zipfile.ZipFile(folder / "xen_tiv.zip", "w", zipfile.ZIP_DEFLATED) as package:
        for file in sorted(PACKAGE.glob("*.py")):
            package.write(file, f"xen_tiv/{file.name}")
    (folder / ".nojekyll").touch()              # tells GitHub Pages to leave the files as they are
