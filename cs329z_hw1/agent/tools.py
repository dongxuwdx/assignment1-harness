import functools
import json

from cs329z_hw1 import data
from cs329z_hw1.cardinal import CARDINAL_TOOLS, cardinal_spec
from cs329z_hw1.agent import docs, memory, terminal

DESCRIPTIONS = {
    "search_emails": "Search the company email archive by keywords. Returns ids, dates, senders and subjects. Use read_email to open one.",
    "read_email": "Read one email from the archive by its id, such as em-00001.",
    "email_qa": "Answer a factual question from the email archive, including questions that need several emails. For policies, teams, managers or headcount, use search_docs. If this returns no answer, try search_docs before telling the user.",
    "daily_digest": "Summarize the emails of one day. The date is YYYY-MM-DD.",
    "search_docs": "Search Cardinal Energy documents, including policies, products and the organization chart (teams, managers, headcount). A later announcement or memo can change an older policy, so check for newer documents before answering.",
    "read_doc": "Read part of a company document by doc_id, starting at start_line. Start near the line number a search result gave.",
    "run_terminal": "Run one shell command in a workspace that contains emails.jsonl (one JSON object per line, with keys "
    "id, thread_id, reply_to, from, to, date, subject, body; date is ISO 8601 UTC) and docs/*.md. "
    "Use it to count or compute over the data. Only python3 and standard text tools are available, "
    "with no network and no third-party packages. Here-documents (<<) and $(...) are rejected: "
    "write multi-line scripts as python3 -c '...'. Long output is truncated; the message names the file with all of it.",
    "remember": "Save one fact about the user or their preferences for later sessions. Write it as a complete sentence.",
    "recall": "Search the facts saved about the user in earlier sessions.",
    "ask_user": "Ask the user a question when the request is ambiguous.",
}


def _not_implemented(**kwargs) -> str:
    return "This tool is not implemented yet."


def build_tools(lm, config, names=tuple(CARDINAL_TOOLS)):
    """Return the ToolSpecs for ``names``. ``lm`` serves the model calls inside tools."""

    @functools.cache
    def email_index():
        from cs329z_hw1 import adapters

        emails = data.load_emails()
        return emails, adapters.run_bm25_build([data.email_text(e) for e in emails])

    def search(query, k):
        from cs329z_hw1 import adapters

        emails, index = email_index()
        return [emails[i] for i, _ in adapters.run_bm25_search(index, query, k)]

    def search_emails(query: str, k: int = 5) -> str:
        lines = [
            f'{e["id"]} | {e["date"][:10]} | {e["from"]} | {e["subject"]}'
            for e in search(query, k)
        ]
        return "\n".join(lines) or "No matching emails."

    def read_email(email_id: str) -> str:
        emails, _ = email_index()
        for e in emails:
            if e["id"] == email_id:
                text = f'From: {e["from"]}\nTo: {", ".join(e["to"])}\nDate: {e["date"]}\nSubject: {e["subject"]}\n\n{e["body"]}'
                return text if len(text) <= 8000 else text[:8000] + "\n[truncated]"
        return f"No email with id {email_id}."

    def email_qa(question: str) -> str:
        from cs329z_hw1 import adapters

        return json.dumps(adapters.run_email_qa(question, search, lm))

    def daily_digest(date: str) -> str:
        from cs329z_hw1 import adapters

        emails = data.emails_on(date)
        return (
            adapters.run_daily_digest(emails, lm) if emails else f"No emails on {date}."
        )

    @functools.cache
    def doc_index():
        return docs.build_index(data.load_docs())

    def search_docs(query: str, k: int = 5) -> str:
        results = docs.search(doc_index(), query, min(k, 8))
        return (
            "\n\n".join(
                f'[{r["doc_id"]} line {r["line"]}] {r["snippet"]}' for r in results
            )
            or "No matching documents. Try different words."
        )

    def read_doc(doc_id: str, start_line: int = 1) -> str:
        w = docs.read(doc_index(), doc_id, start_line, max_tokens=800)
        return f'{w["doc_id"]} lines {w["start_line"]}-{w["end_line"]} of {w["total_lines"]}\n{w["text"]}'

    def run_terminal(cmd: str) -> str:
        return terminal.run_command(cmd, config)

    def remember(fact: str) -> str:
        if config.memory_dir is None:
            raise RuntimeError("Memory is not enabled in this session.")
        return memory.add_fact(config.memory_dir, fact, lm)

    def recall(query: str) -> str:
        if config.memory_dir is None:
            raise RuntimeError("Memory is not enabled in this session.")
        return memory.search_facts(config.memory_dir, query)

    def ask_user(question: str) -> str:
        if config.user is None:
            raise RuntimeError("No user is available. Answer with what you know.")
        return config.user.ask(question)

    functions = {
        "ask_user": ask_user,
        "remember": remember,
        "recall": recall,
        "search_emails": search_emails,
        "read_email": read_email,
        "email_qa": email_qa,
        "daily_digest": daily_digest,
        "search_docs": search_docs,
        "read_doc": read_doc,
        "run_terminal": run_terminal,
    }

    return [
        cardinal_spec(n, DESCRIPTIONS[n], functions.get(n, _not_implemented))
        for n in names
    ]
