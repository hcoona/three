import re

MINOR = frozenset(
    "a an the and as but for if nor or so yet at by in of on per to via".split()
)


def expected_case(word: str, initial: bool) -> str:
    if word in {"mise", "hk", "pkl", "pytest", "shfmt", "uv"}:
        return word
    if not re.fullmatch(r"[a-zA-Z][a-z]*", word):
        return word
    if initial:
        return word.capitalize()
    if word.lower() in MINOR:
        return word.lower()
    return word.capitalize() if len(word) >= 4 else word


def check(message: str) -> None:
    # hk owns header validity and exemptions for Git-generated subjects.
    header = next(
        (
            line
            for line in message.splitlines()
            if line.strip() and not line.startswith("#")
        ),
        "",
    )
    prefix = re.match(r"^\w+(\([^)]+\))?!?: ", header)
    if not prefix:
        return
    title = header[prefix.end() :].strip()
    if not title:
        raise ValueError("Add a commit description.")
    errors = []
    initial = True
    for token in re.sub(r"`[^`]+`", "_", title).split():
        word = token.lstrip("([\"'").rstrip(".,:!?)\"']")
        expected = expected_case(word, initial)
        if expected != word:
            errors.append(f"{word} → {expected}")
        initial = token.endswith((":", "!", "?", "—"))
    if errors:
        raise ValueError("Use APA title case. " + ", ".join(errors))
