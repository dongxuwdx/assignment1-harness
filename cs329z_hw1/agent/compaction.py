import re

from cs329z_hw1.tokens import count_message_tokens, count_tokens

SUMMARY_PROMPT = (
    "Summarize the earlier part of a conversation between a user and an assistant, "
    "in under 150 words. Keep every constraint, preference, number, name and decision "
    "the user stated, and any file names or ids still needed."
)


def item_limit(budget: int) -> int:
    return min(2000, budget // 6)


def clip(text: str, limit: int) -> str:
    if count_tokens(text) <= limit:
        return text
    note = "\n[... truncated ...]\n"
    half = max(0, (limit * 4 - len(note)) // 2)
    return text[:half] + note + (text[-half:] if half else "")


def _stub(message: dict) -> None:
    first_line = message["content"].split("\n", 1)[0]
    files = sorted(set(re.findall(r"output_\d+\.txt", message["content"])))
    saved = f" Full output: {', '.join(files)}." if files else ""
    message["content"] = f"{first_line}\n[old result removed.{saved}]\n</tool_result>"


def _summarize(messages: list[dict], budget: int, lm) -> dict:
    text = "\n\n".join(f'{m["kind"]}: {clip(m["content"], 200)}' for m in messages)
    reply = lm(
        [
            {"role": "system", "content": SUMMARY_PROMPT},
            {"role": "user", "content": clip(text, 6000)},
        ]
    )
    content = "Summary of earlier conversation:\n" + clip(reply, budget // 8)
    return {"role": "user", "content": content, "kind": "summary"}


def compact(history: list[dict], budget: int, lm) -> list[dict]:
    if count_message_tokens(history) <= budget:
        return history

    history = [dict(m) for m in history]
    target = budget * 7 // 10
    current = max(i for i, m in enumerate(history) if m["kind"] == "user")
    newest = len(history) - 1

    while history[newest]["kind"] == "steer":
        newest -= 1

    for i in range(1, newest):
        if count_message_tokens(history) <= target:
            return history
        if history[i]["kind"] == "tool":
            _stub(history[i])
        elif history[i]["kind"] == "assistant":
            history[i]["content"] = clip(history[i]["content"], 60)

    if count_message_tokens(history) <= target:
        return history

    keep = {0, current, newest}
    if newest > 1 and history[newest - 1]["kind"] == "assistant":
        keep.add(newest - 1)

    keep.update(
        i for i, m in enumerate(history) if m["kind"] == "steer" and i > current
    )

    room = budget // 5
    users = [
        i
        for i, m in enumerate(history)
        if m["kind"] in ("user", "steer") and i != current and i not in keep
    ]
    for i in users[:1] + users[:0:-1]:
        cost = count_tokens(history[i]["content"])
        if cost <= room:
            keep.add(i)
            room -= cost

    dropped = [m for i, m in enumerate(history) if i not in keep]
    kept = [history[i] for i in sorted(keep)]
    if dropped:
        kept.insert(1, _summarize(dropped, budget, lm))

    while count_message_tokens(kept) > budget:
        largest = max(kept[1:], key=lambda m: len(m["content"]))
        size = count_tokens(largest["content"])
        if size <= 50:
            break
        largest["content"] = clip(largest["content"], size // 2)
    return kept
