from dataclasses import dataclass
from pathlib import Path
import re

POLICY_PATH = Path(__file__).resolve().parent.parent / "data" / "leave_policy.md"

_STOP_WORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from",
    "how", "i", "in", "is", "it", "leave", "me", "my", "of", "on",
    "or", "policy", "rule", "rules", "the", "to", "what", "when", "with",
})


@dataclass(frozen=True)
class PolicySection:
    title: str
    content: str


def load_policy_sections(path: Path = POLICY_PATH) -> list[PolicySection]:
    """Parse markdown policy file into titled ## sections."""
    text = path.read_text(encoding="utf-8")
    sections: list[PolicySection] = []
    current_title: str | None = None
    current_lines: list[str] = []

    for line in text.splitlines():
        if line.startswith("## "):
            if current_title is not None:
                sections.append(
                    PolicySection(
                        title=current_title,
                        content="\n".join(current_lines).strip(),
                    )
                )
            current_title = line[3:].strip()
            current_lines = []
        elif current_title is not None:
            current_lines.append(line)

    if current_title is not None:
        sections.append(
            PolicySection(
                title=current_title,
                content="\n".join(current_lines).strip(),
            )
        )

    return sections


def _tokenize(text: str) -> list[str]:
    return [
        tok
        for tok in re.findall(r"[a-z0-9]+", text.lower())
        if len(tok) >= 3 and tok not in _STOP_WORDS
    ]


def get_leave_policy(topic: str, path: Path = POLICY_PATH) -> dict[str, object]:
    """Retrieve matching sections from leave_policy.md using deterministic keyword matching."""
    cleaned = topic.strip().lower()
    if not cleaned:
        return {"found": False}

    sections = load_policy_sections(path)
    tokens = _tokenize(cleaned)
    if not tokens:
        # Fallback if topic consisted solely of words like "leave policy"
        tokens = re.findall(r"[a-z0-9]+", cleaned)

    matched: list[dict[str, str]] = []
    for section in sections:
        haystack = f"{section.title}\n{section.content}".lower()
        haystack_words = set(re.findall(r"[a-z0-9]+", haystack))
        if cleaned in haystack or any(tok in haystack_words for tok in tokens):
            matched.append({"title": section.title, "content": section.content})

    if not matched:
        return {"found": False}

    return {"found": True, "sections": matched}
