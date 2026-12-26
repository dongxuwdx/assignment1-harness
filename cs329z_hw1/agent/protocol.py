import json

from cs329z_hw1.types import ParsedResponse, ToolCall

OPEN, CLOSE = "<tool_call>", "</tool_call>"


def render_tools(schemas: list[dict]) -> str:
    lines = [
        "# Tools",
        "To call a tool, write one call in exactly this format:",
        f'{OPEN}{{"name": "tool_name", "arguments": {{"param": "value"}}}}{CLOSE}',
        "",
        "Rules:",
        "- At most one tool call per reply. After the call, stop and wait for the result.",
        "- The content between the tags must be valid JSON. Escape quotes and backslashes in strings.",
        "- Argument types must match the tool's parameter schema. Use only the parameters it lists.",
        "- When the user gives exact text, copy it unchanged.",
        "- Do not put the call inside a code block.",
        "- If no tool is needed, answer in plain text.",
        "",
        "Available tools:",
    ]

    for s in schemas:
        lines.append("")
        lines.append(f"## {s['name']}")
        lines.append(s["description"])
        lines.append(f"Parameters (JSON Schema): {json.dumps(s['parameters'])}")

    return "\n".join(lines)


def parse_response(text: str) -> ParsedResponse:
    start = text.find(OPEN)
    if start == -1:
        return ParsedResponse(text=text.strip())

    before = text[:start]

    pos = start + len(OPEN)
    while pos < len(text) and text[pos].isspace():
        pos += 1

    try:
        obj, end = json.JSONDecoder().raw_decode(text, pos)
    except (ValueError, RecursionError) as e:
        return ParsedResponse(
            text=before.strip(), error=f"Invalid JSON in tool call: {e}"
        )

    if (
        not isinstance(obj, dict)
        or not isinstance(obj.get("name"), str)
        or not isinstance(obj.get("arguments"), dict)
    ):
        return ParsedResponse(
            text=before.strip(),
            error='A tool call needs a string "name" and an object "arguments".',
        )

    after = text[end:].lstrip().removeprefix(CLOSE)

    if OPEN in after:
        return ParsedResponse(
            text=before.strip(), error="Only one tool call is allowed per reply."
        )

    return ParsedResponse(
        text=(before + after).strip(),
        tool_call=ToolCall(name=obj["name"], args=obj["arguments"]),
    )


def format_tool_call(text: str, call: ToolCall) -> str:
    payload = json.dumps({"name": call.name, "arguments": call.args})
    return f"{text}\n{OPEN}{payload}{CLOSE}"
