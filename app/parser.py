import re
from pathlib import Path

import frontmatter


def parse_markdown(file_path: str) -> dict:
    path = Path(file_path)
    post = frontmatter.load(str(path))

    metadata = dict(post.metadata) if post.metadata else {}
    text = post.content

    title = _extract_title(metadata, text, path)
    tags = _extract_tags(metadata, text)
    text = _clean_obsidian_syntax(text)
    text = _remove_images(text)
    text = text.strip()

    return {
        "title": title,
        "text": text,
        "tags": tags,
        "metadata": metadata,
        "source_path": str(path),
    }


def _extract_title(metadata: dict, text: str, path: Path) -> str:
    if "title" in metadata:
        return str(metadata["title"])

    h1_match = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
    if h1_match:
        return h1_match.group(1).strip()

    return path.stem


def _extract_tags(metadata: dict, text: str) -> list[str]:
    tags = []

    if "tags" in metadata:
        meta_tags = metadata["tags"]
        if isinstance(meta_tags, list):
            tags.extend(str(t) for t in meta_tags)
        elif isinstance(meta_tags, str):
            tags.extend(t.strip() for t in meta_tags.split(",") if t.strip())

    inline_tags = re.findall(r"(?:^|\s)#([\w\u4e00-\u9fff][\w\u4e00-\u9fff/-]*)", text)
    tags.extend(inline_tags)

    return list(dict.fromkeys(tags))


def _clean_obsidian_syntax(text: str) -> str:
    text = re.sub(r"\[\[([^|\]]+)\|([^\]]+)\]\]", r"\2", text)
    text = re.sub(r"\[\[([^\]]+)\]\]", r"\1", text)
    return text


def _remove_images(text: str) -> str:
    text = re.sub(r"!\[\[.*?\]\]", "", text)
    text = re.sub(r"!\[.*?\]\(.*?\)", "", text)
    return text
