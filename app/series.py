"""Number series: parsing and scoring (docs/specs/002-add-open-number-series-question.md).

An entry is a whole number with an optional "+" (e.g. 60 or 70+). "70" and "70+" are different entries.
"""

import re

MAX_ENTRIES = 10
OPEN_QUESTION_POINTS = 4
ENTRY_PATTERN = re.compile(r"^(\d{1,6})(\+?)$")  # up to 999999: far beyond any bar weight


def parse_series(raw):
    """Parse "60, 65, 70+" into ([(60, False), (65, False), (70, True)], error).

    On any problem the entries are None and error is a message for the examiner or candidate.
    """
    if not raw.strip():
        return None, "Enter at least one number."

    entries, seen = [], set()
    for position, part in enumerate(raw.split(","), start=1):
        text = part.strip()
        match = ENTRY_PATTERN.match(text)
        if not text:
            return None, f"Entry {position} is empty. Separate the numbers with commas, like 60, 65, 70+."
        if not match:
            return None, f"Entry {position} (\"{text}\") is not valid. Use whole numbers with an optional +, like 70 or 70+."
        entry = (int(match.group(1)), bool(match.group(2)))
        if entry in seen:
            return None, f"Entries must be different: {format_entry(entry)} appears more than once."
        seen.add(entry)
        entries.append(entry)

    if len(entries) > MAX_ENTRIES:
        return None, f"A series can have at most {MAX_ENTRIES} entries."
    return entries, None


def format_entry(entry):
    number, plus = entry
    return f"{number}{'+' if plus else ''}"


def format_series(entries):
    return ", ".join(format_entry(entry) for entry in entries)


def count_errors(correct, answer):
    """Wrong, missing and extra entries each count once; order is ignored.

    A wrong entry is both a missing correct entry and an extra one, so it costs 2 errors
    (docs/specs/002 open question 2, assumed).
    """
    return len(set(correct) ^ set(answer))


def score_open_answer(correct, answer):
    """4 points minus 1 per error, never below 0.

    An unanswered question has every correct entry missing, so it scores 4 minus the number of entries.
    """
    return max(0, OPEN_QUESTION_POINTS - count_errors(correct, answer))
