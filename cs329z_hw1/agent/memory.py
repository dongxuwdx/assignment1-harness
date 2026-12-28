import json
from pathlib import Path

from cs329z_hw1.tokenizer import tokenize
from cs329z_hw1.tokens import count_tokens

FILE_NAME = "memory.json"


def load_facts(memory_dir) -> list[str]:
    path = Path(memory_dir)/FILE_NAME
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))

def add_fact(memory_dir, fact: str, lm=None)->str:
    facts = load_facts(memory_dir)
    if fact in facts:
        return "Stored."

    replaced = set()
    if facts and lm is not None:
        reply = lm([
            {"role": "system", "content": (
                "Decide which existing memory facts are superseded by the new fact. "
                "Remove an old fact only when both describe the same current, "
                "single-valued attribute and the new fact gives its replacement value. "
                "Keep facts about different attributes or uncertain relationships. "
                "Return only a JSON array of zero-based indices."
            )},
            {"role": "user", "content": json.dumps({
                "existing": facts, "new": fact
            }, ensure_ascii=False)},
        ])
        try:
            indices = json.loads(reply.strip())
            if isinstance(indices, list) and all(type(i) is int and 0 <= i < len(facts) for i in indices):
                replaced = set(indices)
        except (TypeError, ValueError):
            pass

    facts = [old for i, old in enumerate(facts) if i not in replaced]
    facts.append(fact)
    directory = Path(memory_dir)
    directory.mkdir(parents=True, exist_ok=True)
    text = json.dumps(facts, ensure_ascii=False, indent=2)
    (directory/FILE_NAME).write_text(text, encoding="utf-8")
    return "Stored."

def search_facts(memory_dir, query: str, k: int = 5) -> str:
    facts = load_facts(memory_dir)
    if not facts:
        return "No facts stored yet."
    words = set(tokenize(query))
    ranked = sorted(reversed(facts), key=lambda f: len(words & set(tokenize(f))), reverse=True)
    return "\n".join(f"- {f}" for f in ranked[:k])

def prompt_block(memory_dir, budget: int)->str:
    lines, used = [], 0
    for fact in reversed(load_facts(memory_dir)):
        line = f"- {fact}"
        used+=count_tokens(line)
        if used>=budget:
            break
        lines.append(line)
    return "\n".join(reversed(lines))
