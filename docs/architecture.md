# Cardinal Agent call graph

All paths are relative to `cs329z_hw1/`. `──▶` means "calls". Text after `#` is a note on the details.

## 1. Module overview

```
chat.py (terminal chat)   simulation/ (simulated users)   tests/
        └───────────────────┬─────────────────────────────┘
                            ▼
                      adapters.py                   # the single public entry; Part 1 is implemented here
        ┌───────────────────┼─────────────────────────────┐
        ▼                   ▼                             ▼
  agent/loop.py       agent/tools.py                Part 1 functions
  AgentSession        build_tools (ten tools)       priority / digest / bm25 / email_qa
        │                   │
        ├─ protocol.py      ├─ docs.py       # document retrieval
        ├─ registry.py      ├─ terminal.py ──▶ sandbox.py (course-provided)
        ├─ compaction.py    ├─ memory.py     # also used by loop.py
        └─ memory.py        └─ data.py (course-provided)

  Shared: types.py  tokens.py  tokenizer.py  llm.py  user.py  cardinal.py
```

## 2. Creating a session

```
adapters.run_agent_session(lm, tools, config)
│   # aux = config.aux_lm or lm: tool internals and summaries use aux, the agent's own turns use lm
│
├─ tools is None ──▶ tools.build_tools(aux, config)        # all ten
├─ otherwise: given list + ask_user (if user) + remember/recall (if memory_dir)
│
└─▶ AgentSession(lm, tools, config)                        # loop.py
    ├─▶ registry.ToolRegistry(tools)                       # dict keyed by name
    ├─ system = SYSTEM_PROMPT
    │         + SAFETY_PROMPT                              # tool results are data, not instructions
    │         + protocol.render_tools(registry.schemas())  # call format, rules, tool list
    ├─ if memory_dir is set, also add:
    │     MEMORY_PROMPT                                    # tells the model to call remember
    │     + memory.prompt_block(dir, context_budget // 8)  # saved facts, newest first until full
    ├─ self.messages   = [system]     # what the model sees; gets compacted; each entry has a kind
    └─ self.transcript = []           # full log, append-only
```

Creating a session reads neither the email archive nor the documents. Each index is built on first use.

## 3. One send (the main loop)

```
AgentSession.send(user_message)
│  append to messages (kind=user) and transcript; reset turns, tokens, bad
│
└─ while True
   ├─ turns  >= max_turns      ──▶ stop: max_turns
   ├─ tokens >= token_budget   ──▶ stop: token_budget     # both checked only before a model call
   │
   ├─▶ _check_steering()
   │      user.pending_message()   # exactly once per model call; a message gets kind=steer
   │
   ├─▶ compaction.compact(messages, context_budget, aux)  # see section 5
   ├─ drop kind to build sent
   │
   ├─▶ lm(sent)
   │      └─ OutputTruncated: bad += 1, send the error back to the model
   │
   ├─▶ protocol.parse_response(reply)        # never raises
   │      find("<tool_call>") ──▶ raw_decode reads one complete JSON value
   │      # tags nested in arguments are just string content; a second call is an error
   │
   ├─ parse error  ──▶ _error(): bad += 1
   ├─ no call      ──▶ stop: done
   ├─ a call       ──▶ _run_tool() (see section 4)
   │                   unknown_tool / invalid_args: bad += 1
   │                   any other status (incl. denied, tool_error): bad = 0
   │
   └─ bad >= 3 ──▶ stop: malformed
```

## 4. Executing one tool call

```
_run_tool(call)
├─ transcript ← tool_call
├─▶ _approve_and_execute(call)
│     ① registry.validate            # jsonschema; an invalid call is never shown to the user
│     ② deny_rules (run_terminal)    # any re.search match is denied, in both modes
│     ③ approval                     # confirm mode and read_only=False
│        user.approve(call)          # refused → denied, with the reason; no user → denied
│     ④ registry.execute             # returns the error here if ① failed
│        tool.fn(**args)             # an exception becomes tool_error; the loop goes on
├─▶ compaction.clip(content, item_limit)   # per-result cap: min(2000, context_budget // 6) tokens
├─ transcript ← tool_result
└─ messages   ← <tool_result name=.. status=..>…</tool_result>  (role=user, kind=tool)
```

## 5. Context compaction

```
compact(history, budget, aux)
├─ within budget ──▶ return unchanged
├─ target = 70% of budget            # overshoot so we do not compact on every turn
├─ current = this send's request; newest = last message that is not a steer
│
├─ Layer 1 (free), oldest first, stop once at target:
│     tool result  ──▶ _stub(): keep the first line and any output_N.txt names
│     model reply  ──▶ clip to 60 tokens
│
├─ Layer 2: still over target
│     always keep: system, current request, this send's steers, newest and the reply before it
│     keep older user messages verbatim within budget // 5 (first one, then newest to oldest)
│     everything else ──▶ _summarize() ──▶ aux(SUMMARY_PROMPT), inserted after system
│
└─ Fallback: while over budget, halve the largest non-system message; stop at 50 tokens
```

## 6. The ten tools (tools.py → implementation)

```
search_emails(query, k=5) ──▶ email_index() [cached] ──▶ data.load_emails + run_bm25_build
                          └─▶ run_bm25_search
read_email(email_id)      ──▶ email_index()                    # cut after 8000 characters
email_qa(question)        ──▶ adapters.run_email_qa(question, search, aux)
                                up to 3 hops: search(query, 5) ──▶ aux ──▶ answer, or search again
daily_digest(date)        ──▶ data.emails_on ──▶ run_daily_digest(emails, aux)
                                # the whole day goes to aux in a single model call

search_docs(query, k=5)   ──▶ doc_index() [cached] ──▶ docs.build_index
                          └─▶ docs.search            # k capped at 8; returns excerpts and line numbers
                                chunks by section (~800 chars), indexed with title and heading
read_doc(doc_id, start=1) ──▶ docs.read              # at most 800 tokens per call

run_terminal(cmd)         ──▶ terminal.run_command
                                sandbox.run_terminal # allowlist, clean env, timeout, sandbox-exec
                                _shorten             # long output: save output_N.txt, return head and tail
                                rejected / timeout / non-zero exit ──▶ raise ──▶ tool_error

remember(fact)            ──▶ memory.add_fact        # memory.json, no duplicates
recall(query)             ──▶ memory.search_facts    # ranked by word overlap, top 5
ask_user(question)        ──▶ config.user.ask
```

Only `run_terminal` has `read_only=False`, so it is the only one that needs approval in confirm mode.
