import copy

from cs329z_hw1.agent.protocol import parse_response, render_tools
from cs329z_hw1.agent.registry import ToolRegistry
from cs329z_hw1.llm import OutputTruncated
from cs329z_hw1.tokens import count_message_tokens, count_tokens
from cs329z_hw1.types import AgentResult
from cs329z_hw1.agent.compaction import clip, compact, item_limit
from cs329z_hw1.agent.memory import prompt_block

SYSTEM_PROMPT = (
    "You are a helpful assistant for Cardinal Energy employees. "
    "Use tools when you need information. Answer directly when you have enough."
)

MEMORY_PROMPT = (
    "You have a memory that lasts across sessions. When the user tells you something about "
    "themselves, their team, their preferences or what their words refer to, call remember "
    "before answering."
)


class AgentSession:
    def __init__(self, lm, tools, config):
        self.lm = lm
        self.config = config
        self.registry = ToolRegistry(tools)
        system = SYSTEM_PROMPT + "\n\n" + render_tools(self.registry.schemas())
        if config.memory_dir is not None:
            system += "\n\n" + MEMORY_PROMPT
            facts = prompt_block(config.memory_dir, config.context_budget // 8)
            if facts:
                system += "\nFacts saved in earlier sessions:\n" + facts
        self.messages = [{"role": "system", "kind": "system", "content": system}]
        self.transcript = []

    def set_mode(self, mode):
        self.config.mode = mode

    def send(self, user_message: str) -> AgentResult:
        self.messages.append({"role": "user", "kind": "user", "content": user_message})
        self.transcript.append({"type": "user", "content": user_message})

        turns = 0
        tokens = 0
        bad = 0

        while True:
            if turns >= self.config.max_turns:
                return self._finish(
                    "I reached the turn limit before finishing.", "max_turns"
                )
            if tokens >= self.config.token_budget:
                return self._finish(
                    "I ran out of token budget before finishing.", "token_budget"
                )

            turns += 1
            aux = self.config.aux_lm or self.lm
            self.messages = compact(self.messages, self.config.context_budget, aux)
            sent = [{"role": m["role"], "content": m["content"]} for m in self.messages]
            tokens += count_message_tokens(sent)

            try:
                reply = self.lm(sent)
            except OutputTruncated:
                bad += 1
                self._error("Your reply was cut off. Reply again, more briefly.")
            else:
                tokens += count_tokens(reply)
                self.messages.append(
                    {"role": "assistant", "kind": "assistant", "content": reply}
                )
                self.transcript.append({"type": "assistant", "content": reply})
                parsed = parse_response(reply)

                if parsed.error is not None:
                    bad += 1
                    self._error(parsed.error)
                elif parsed.tool_call is None:
                    return self._finish(
                        parsed.text or "(The model gave an empty answer.)", "done"
                    )
                else:
                    status = self._run_tool(parsed.tool_call)
                    if status in ("unknown_tool", "invalid_args"):
                        bad += 1
                    else:
                        bad = 0

            if bad >= 3:
                return self._finish(
                    "The model kept writing invalid tool calls.", "malformed"
                )

    def _run_tool(self, call):
        self.transcript.append(
            {"type": "tool_call", "name": call.name, "args": copy.deepcopy(call.args)}
        )
        result = self.registry.execute(call.name, call.args)
        content = clip(result.content, item_limit(self.config.context_budget))
        self.transcript.append(
            {
                "type": "tool_result",
                "name": call.name,
                "status": result.status,
                "content": content,
            }
        )
        self.messages.append(
            {
                "role": "user",
                "kind": "tool",
                "content": f'<tool_result name="{call.name}" status="{result.status}">\n'
                f"{content}\n</tool_result>",
            }
        )

        return result.status

    def _error(self, message):
        self.transcript.append({"type": "error", "content": message})
        self.messages.append({"role": "user", "kind": "error", "content": message})

    def _finish(self, text, status):
        return AgentResult(
            text=text, status=status, transcript=copy.deepcopy(self.transcript)
        )
