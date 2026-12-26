import functools
import json

from cs329z_hw1 import data
from cs329z_hw1.cardinal import CARDINAL_TOOLS, cardinal_spec

DESCRIPTIONS = {
    "search_emails": "Search the company email archive by keywords. Returns ids, dates, senders and subjects. Use read_email to open one.",
    "read_email": "Read one email from the archive by its id, such as em-00001.",
    "email_qa": "Answer a factual question from the email archive, including questions that need several emails.",
    "daily_digest": "Summarize the emails of one day. The date is YYYY-MM-DD.",
    "search_docs": "Search Cardinal Energy policy and product documents.",
    "read_doc": "Read a company document by doc_id, starting at a given line.",
    "run_terminal": "Run a shell command in the workspace.",
    "remember": "Save a fact to persistent memory for later sessions.",
    "recall": "Search persistent memory for saved facts.",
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

    functions = {
        "search_emails": search_emails,
        "read_email": read_email,
        "email_qa": email_qa,
        "daily_digest": daily_digest,
    }

    return [
        cardinal_spec(n, DESCRIPTIONS[n], functions.get(n, _not_implemented))
        for n in names
    ]
