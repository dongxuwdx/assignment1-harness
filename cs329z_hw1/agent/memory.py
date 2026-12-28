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

def add_fact(memory_dir, fact: str)->str:
    facts = load_facts(memory_dir)
    if fact not in facts:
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
