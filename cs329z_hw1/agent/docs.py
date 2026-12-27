import re

from cs329z_hw1.tokenizer import tokenize
from cs329z_hw1.tokens import count_tokens

CHUNK_CHARS = 800
EXCERPT_CHARS = 420


def build_index(docs: list[dict]) -> dict:
    from cs329z_hw1 import adapters

    lines_by_doc, chunks = {}, []
    for doc in docs:
        lines = doc["text"].splitlines()
        lines_by_doc[doc["doc_id"]] = lines
        heading, current = "", None
        for number, line in enumerate(lines, start=1):
            if line.startswith("#"):
                heading, current = line.lstrip("# "), None
            elif line.strip():
                if current and len(current["text"]) + len(line) <= CHUNK_CHARS:
                    current["text"] += "\n" + line
                else:
                    current = {
                        "doc_id": doc["doc_id"],
                        "title": doc["title"],
                        "heading": heading,
                        "line": number,
                        "text": line,
                    }
                    chunks.append(current)
    bm25 = adapters.run_bm25_build(
        [f'{c["title"]}\n{c["heading"]}\n{c["text"]}' for c in chunks]
    )
    return {"lines": lines_by_doc, "chunks": chunks, "bm25": bm25}


def _excerpt(text: str, terms: list[str]) -> str:
    if len(text) <= EXCERPT_CHARS:
        return text
    hit = 0
    for term in terms:
        found = re.search(rf"\b{re.escape(term)}\b", text, re.IGNORECASE)
        if found:
            hit = found.start()
            break
    start = max(0, min(hit - EXCERPT_CHARS // 3, len(text) - EXCERPT_CHARS))
    if start > 0:
        start = text.rfind(" ", 0, start) + 1
    piece = text[start : start + EXCERPT_CHARS]
    if start + EXCERPT_CHARS < len(text):
        piece = piece.rsplit(" ", 1)[0]
    return piece


"""
[
    {
        "doc_id": "d1",
        "title": "Leave Policy",
        "snippet": "Leave Policy > Vacation\nEmployees receive 10 vacation days per year.\nRequests must be submitted in advance.",
        "line": 12,
    },
    {
        "doc_id": "d1",
        "title": "Leave Policy",
        "snippet": "Leave Policy > Carryover\nUp to 5 unused days carry over.",
        "line": 20,
    },
]
"""


def search(index: dict, query: str, k: int = 5) -> list[dict]:
    from cs329z_hw1 import adapters

    posting = index["bm25"]["index"]
    terms = sorted(set(tokenize(query)), key=lambda t: (len(posting.get(t, ())), t))
    results = []
    for i, _ in adapters.run_bm25_search(index["bm25"], query, k):
        c = index["chunks"][i]
        where = (
            c["title"]
            if c["heading"] == c["title"]
            else f'{c["title"]} > {c["heading"]}'
        )
        snippet = f'{where}\n{_excerpt(c["text"], terms)}'
        results.append(
            {
                "doc_id": c["doc_id"],
                "title": c["title"],
                "snippet": snippet,
                "line": c["line"],
            }
        )
    return results


"""
{
    "doc_id": "d1",
    "start_line": 1,
    "end_line": 80,
    "total_lines": 200,
    "text": "# Leave Policy\n...",
}
"""


def read(index: dict, doc_id: str, start_line: int = 1, max_tokens: int = 1500) -> dict:
    if doc_id not in index["lines"]:
        raise ValueError(f"Unknown doc_id {doc_id!r}. Use search_docs to find one.")
    lines = index["lines"][doc_id]
    if not 1 <= start_line <= len(lines):
        raise ValueError(f"start_line must be between 1 and {len(lines)}.")
    end = start_line
    while (
        end < len(lines)
        and count_tokens("\n".join(lines[start_line - 1 : end + 1])) <= max_tokens
    ):
        end += 1
    return {
        "doc_id": doc_id,
        "start_line": start_line,
        "end_line": end,
        "total_lines": len(lines),
        "text": "\n".join(lines[start_line - 1 : end]),
    }
