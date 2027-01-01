"""Verify documentation navigation, metadata and repository-local links."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

import yaml

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
LINK = re.compile(r"""\]\(([^)\s]+)\)|<(?:img|source)\b[^>]*?\bsrc(?:set)?=["']([^"']+)["']""")
RESERVED = {DOCS / "log.md"}


def check_page(page: Path) -> None:
    text = page.read_text(encoding="utf-8")
    if page.is_relative_to(DOCS) and page.name != "index.md" and page not in RESERVED:
        if not text.startswith("---\n") or "\n---\n" not in text[4:]:
            raise ValueError(f"{page} lacks frontmatter")
        meta = yaml.safe_load(text[4:].split("\n---\n", maxsplit=1)[0])
        for field in ("type", "title", "description", "timestamp"):
            if not meta.get(field):
                raise ValueError(f"{page} lacks {field}")
        if datetime.fromisoformat(str(meta["timestamp"])).utcoffset() is None:
            raise ValueError(f"{page} needs a timestamp with a time zone")
    links = set()
    for match in LINK.finditer(text):
        href = match[1] or match[2]
        url = urlsplit(href)
        if url.scheme or url.netloc or not url.path:
            continue
        target = (page.parent / unquote(url.path)).resolve()
        if not target.is_relative_to(ROOT) or not target.exists():
            raise ValueError(f"Broken local link in {page.relative_to(ROOT)}: {href}")
        links.add(target)
    if page.is_relative_to(DOCS) and page.name == "index.md":
        children = {
            child / "index.md" if child.is_dir() else child
            for child in page.parent.iterdir()
            if child != page and (child.is_dir() or child.suffix == ".md")
        }
        if children - links:
            raise ValueError(f"{page} misses {sorted(children - links)}")


def main() -> None:
    for folder in [DOCS, *(p for p in DOCS.rglob("*") if p.is_dir())]:
        if not (folder / "index.md").is_file():
            raise ValueError(f"Missing index in {folder}")
    pages = [*ROOT.glob("*.md"), *DOCS.rglob("*.md")]
    for page in pages:
        check_page(page)
    print(f"Checked {len(pages)} documentation pages")


if __name__ == "__main__":
    main()
