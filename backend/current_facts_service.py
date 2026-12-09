import logging
import re

import httpx


logger = logging.getLogger(__name__)

WIKIPEDIA_API = "https://en.wikipedia.org/w/api.php"
USER_AGENT = (
    "IntelliBot/1.0 (https://localhost; student project) "
    "python-httpx"
)

PRESIDENT_PATTERNS = (
    r"\bwho(?:'s| is|s)(?: the)?(?: current)? president\b",
    r"\bcurrent president\b",
    r"\bpresident of (?:the )?(?:united states|usa|us|u s|america)\b",
    r"\b(?:usa|us|u s|american) president\b",
    r"\bpotus\b",
)

OTHER_OFFICE = re.compile(
    r"\bpresident of (?:the )?"
    r"(?!united states\b|usa\b|us\b|u s\b|america\b)"
    r"[a-z]",
)

PAST_QUESTION = re.compile(
    r"\b(was|were|former|previous|last|history|during|"
    r"1[7-9]\d{2}|20\d{2})\b"
)

CURRENT_PRESIDENT = re.compile(
    r"\b([A-Z][A-Za-z]+(?: [A-Z][A-Za-z]+)*) "
    r"is the (\d+(?:st|nd|rd|th)) and current president"
    r"(?: since ([^.]+))?"
)


def _normalize(question: str) -> str:
    text = question.lower().replace("’", "'")
    text = re.sub(r"[^a-z0-9'\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def is_current_us_president_question(question: str) -> bool:
    """
    Detect a question about who holds the
    presidency of the United States right now.
    """

    q = _normalize(question)

    if not q or PAST_QUESTION.search(q):
        return False

    if OTHER_OFFICE.search(q):
        return False

    return any(
        re.search(pattern, q)
        for pattern in PRESIDENT_PATTERNS
    )


def _fetch_office_summary() -> str:
    response = httpx.get(
        WIKIPEDIA_API,
        params={
            "action": "query",
            "prop": "extracts",
            "exintro": 1,
            "explaintext": 1,
            "titles": "President of the United States",
            "format": "json",
            "redirects": 1,
        },
        headers={"User-Agent": USER_AGENT},
        timeout=15.0,
        follow_redirects=True,
    )
    response.raise_for_status()

    pages = response.json().get("query", {}).get("pages", {})
    page = next(iter(pages.values()), {})
    extract = page.get("extract", "")

    if not isinstance(extract, str) or not extract.strip():
        raise RuntimeError("Wikipedia returned no president summary.")

    return extract


def _format_answer(extract: str) -> str | None:
    match = CURRENT_PRESIDENT.search(extract)

    if not match:
        return None

    name = match.group(1).strip()
    ordinal = match.group(2)
    since = (match.group(3) or "").strip()

    answer = (
        f"The current president of the United States "
        f"is {name}, the {ordinal} president"
    )

    if since:
        answer += f", in office since {since}"

    return answer + "."


def answer_current_us_president(
    question: str
) -> str | None:
    """
    Answer who the current U.S. president is
    from a live reference, not the model's memory.

    Returns None when the question is about
    something else.
    """

    if not is_current_us_president_question(question):
        return None

    try:
        extract = _fetch_office_summary()
        answer = _format_answer(extract)

        if answer:
            return answer

        logger.warning(
            "Could not parse the current president from Wikipedia."
        )

    except Exception:
        logger.exception(
            "Current president lookup failed"
        )

    return (
        "I could not check who the current "
        "U.S. president is just now. Please try again."
    )
