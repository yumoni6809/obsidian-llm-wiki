from pathlib import Path

from openai import OpenAI

from app.config import settings
from app.prompts import SOURCE_SUMMARY_PROMPT
from app.utils import truncate_text


def _call_llm(prompt: str) -> str:
    client = OpenAI(
        base_url=settings.OPENAI_BASE_URL,
        api_key=settings.OPENAI_API_KEY,
    )
    response = client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3,
    )
    return response.choices[0].message.content


def build_wiki(parsed: dict) -> str:
    text = truncate_text(parsed["text"])
    tags_str = ", ".join(parsed["tags"]) if parsed["tags"] else "无"

    prompt = SOURCE_SUMMARY_PROMPT.format(
        title=parsed["title"],
        source_path=parsed["source_path"],
        tags=tags_str,
        text=text,
    )

    return _call_llm(prompt)


def save_wiki(relative_path: str, sha256: str, content: str) -> str:
    wiki_dir = settings.WIKI_PATH
    wiki_dir.mkdir(parents=True, exist_ok=True)

    stem = relative_path.replace("/", "__").replace("\\", "__").replace(".md", "")
    wiki_filename = f"{stem}__{sha256[:8]}.md"
    wiki_path = wiki_dir / wiki_filename

    with open(wiki_path, "w", encoding="utf-8") as f:
        f.write(content)

    return wiki_filename
