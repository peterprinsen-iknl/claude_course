"""Import the questions of an IWF Technical Officials' Examination (questions PDF + answers PDF).

Supported: multiple-choice questions with three options (a/b/c), true/false questions and the
"List the N bodyweight categories" questions (imported as open number-series questions). Everything
else is reported and skipped, never guessed: fill-in and protocol-sheet questions, and questions whose
text or options do not fit the limits of the question bank.

The parsing works on plain text so it can be tested without PDF files; `read_pdf_text` does the
extraction. Question text is kept as written in the source.
"""

import json
import os
import re
import uuid
from dataclasses import dataclass, field

from . import clock, qbank
from .db import get_db
from .series import format_series

IMPORT_ACCOUNT_EMAIL = "question-import@invalid"
IMPORT_ACCOUNT_NAME = "Question import"

# Page headers: one line ("... 2026 - Questions") or split over two ("... 2026" / "- Answers").
_HEADER = re.compile(r"^IWF Technical Officials.*?(2026)?(\s-\s(Questions|Answers))?\s*$|^-\s*(Questions|Answers)\s*$")
_QUESTION_START = re.compile(r"^Q\.(\d+)\b\s*(.*)$")
_OPTION_START = re.compile(r"^□-([abc])\s*(.*)$")
_LIST_QUESTION = re.compile(r"^List the (\d+) bodyweight categories for (Men|Women)\b", re.I)


@dataclass
class ParsedQuestion:
    number: int
    text: str
    options: dict = field(default_factory=dict)  # {"a": "...", "b": "...", "c": "..."}


@dataclass
class PlanItem:
    number: str  # "11" or "11 (Youth)"
    kind: str  # qbank.MULTIPLE_CHOICE or qbank.OPEN
    text: str
    content: object  # (options, correct) or entries
    key: tuple  # identifies the question for duplicate detection


@dataclass
class Plan:
    items: list = field(default_factory=list)
    skipped: list = field(default_factory=list)  # (number, reason)


DEFAULT_QUESTIONS_PATH = os.path.join(os.path.dirname(__file__), "data", "default_questions.json")


def read_pdf_text(path):
    from pypdf import PdfReader

    reader = PdfReader(path)
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def _clean_lines(text):
    """Drop page headers and the page number that follows them; keep everything else."""
    lines = [line.strip() for line in text.splitlines()]
    cleaned, skip_number = [], False
    for line in lines:
        if line.startswith("=====PAGE"):
            continue
        if _HEADER.match(line):
            skip_number = True
            continue
        if skip_number and re.fullmatch(r"\d+", line):
            skip_number = False
            continue
        skip_number = False
        if line:
            cleaned.append(line)
    return cleaned


def _tidy(text):
    text = re.sub(r"\s+", " ", text).strip()
    return re.sub(r"(?<=\w)- (?=[a-z])", "-", text)  # words broken over two lines: "warm- up" -> "warm-up"


def parse_questions(text):
    """Split the questions PDF text into ParsedQuestion objects (in document order)."""
    questions, current, current_option = [], None, None
    for line in _clean_lines(text):
        start = _QUESTION_START.match(line)
        if start:
            current = ParsedQuestion(number=int(start.group(1)), text=start.group(2))
            questions.append(current)
            current_option = None
            continue
        if current is None:
            continue
        option = _OPTION_START.match(line)
        if option:
            current_option = option.group(1)
            current.options[current_option] = option.group(2)
        elif current_option:
            current.options[current_option] += " " + line
        else:
            current.text += " " + line
    for question in questions:
        question.text = _tidy(question.text)
        question.options = {letter: _tidy(value) for letter, value in question.options.items()}
    return questions


def parse_answers(text):
    """The answers PDF as {question number: answer text} (e.g. "b", "False", "60 65 70 ...")."""
    body = re.split(r"Answers for optional questions", "\n".join(_clean_lines(text)))[0]
    parts = re.split(r"(?:^|\s)Q\.(\d+)\s", " " + body.replace("\n", " "))
    # parts = [before, "1", "b", "2", "False", ...]
    return {int(parts[i]): _tidy(parts[i + 1]) for i in range(1, len(parts) - 1, 2)}


def _bodyweight_series(answer, groups, count):
    """"Junior / Senior 60 65 ... +110 Youth 55 ..." -> {"Junior / Senior": [(60, False), ...], ...}.

    "+110" in the source is the open top category, written "110+" in this application.
    """
    result = {}
    pieces = re.split(r"\b(Youth)\b", answer)
    chunks = {"Junior / Senior": pieces[0], "Youth": "".join(pieces[2:])} if len(pieces) >= 3 else {}
    for group in groups:
        numbers = re.findall(r"\+?\d+", chunks.get(group, ""))
        entries = [(int(n.lstrip("+")), n.startswith("+")) for n in numbers]
        result[group] = entries if len(entries) == count else None
    return result


def build_plan(questions_text, answers_text):
    questions = parse_questions(questions_text)
    answers = parse_answers(answers_text)
    plan = Plan()

    for q in questions:
        number = q.number
        answer = answers.get(number)

        list_match = _LIST_QUESTION.match(q.text)
        if list_match:
            count, gender = int(list_match.group(1)), list_match.group(2)
            groups = _bodyweight_series(answer or "", ["Junior / Senior", "Youth"], count)
            for group, entries in groups.items():
                if entries is None:
                    plan.skipped.append((f"{number} ({group})", f"could not read {count} categories from the answer key"))
                    continue
                text = (
                    f"List the {count} bodyweight categories for {gender} ({group}), in kg. "
                    "Separate them with commas and write the top (unlimited) category with a plus sign after the number."
                )
                plan.items.append(
                    PlanItem(f"{number} ({group})", qbank.OPEN, text, entries, (qbank.OPEN, text, tuple(entries)))
                )
            continue

        if set(q.options) == {"a", "b", "c"}:
            if answer not in ("a", "b", "c"):
                plan.skipped.append((str(number), f"no usable answer in the answer key ({answer!r})"))
                continue
            options = [q.options["a"], q.options["b"], q.options["c"]]
            correct = "abc".index(answer) + 1
            errors = qbank.validate_multiple_choice(q.text, options, correct)
            if errors:
                plan.skipped.append((str(number), "does not fit the question bank: " + "; ".join(errors.values())))
                continue
            plan.items.append(
                PlanItem(str(number), qbank.MULTIPLE_CHOICE, q.text, (options, correct), (qbank.MULTIPLE_CHOICE, q.text, tuple(options), correct))
            )
        elif q.text.lower().startswith("true or false"):
            if answer not in ("True", "False"):
                plan.skipped.append((str(number), f"no usable answer in the answer key ({answer!r})"))
                continue
            statement = re.sub(r"^true or false:?\s*", "", q.text, flags=re.I)
            statement = re.sub(r"[\s_]+$", "", statement)  # some statements end with an answer blank "____"
            errors = qbank.validate_true_false(statement, answer.lower())
            if errors:
                plan.skipped.append((str(number), "does not fit the question bank: " + "; ".join(errors.values())))
                continue
            plan.items.append(
                PlanItem(str(number), qbank.TRUE_FALSE, statement, answer == "True", (qbank.TRUE_FALSE, statement, answer == "True"))
            )
        else:
            plan.skipped.append((str(number), "other format (fill-in, table or protocol sheet), not supported"))
    return plan


# --- Writing ---------------------------------------------------------------


def existing_keys(db=None):
    """Keys of the questions already in the bank, so running the import twice adds nothing."""
    keys = set()
    for row in (db or get_db()).execute("SELECT id FROM question WHERE deleted_at IS NULL").fetchall():
        question = qbank.load_current(row["id"], db)
        if question["kind"] == qbank.TRUE_FALSE:
            keys.add((qbank.TRUE_FALSE, question["text"], question["correct_value"]))
        elif question["kind"] == qbank.MULTIPLE_CHOICE:
            texts = tuple(o["text"] for o in question["options"])
            correct = next(o["position"] for o in question["options"] if o["is_correct"])
            keys.add((qbank.MULTIPLE_CHOICE, question["text"], texts, correct))
        else:
            keys.add((qbank.OPEN, question["text"], tuple(question["series"])))
    return keys


def import_account(db, email=None):
    """The examiner the questions are attributed to.

    With --examiner that is an existing account. Otherwise a service account that cannot log in
    (status "removed") is created once, so no password is needed and history shows where the
    questions came from.
    """
    if email:
        row = db.execute("SELECT id FROM examiner WHERE email = ? AND status <> 'removed'", (email.strip().lower(),)).fetchone()
        if row is None:
            raise LookupError(f"No active examiner with email {email}.")
        return row["id"]
    row = db.execute("SELECT id FROM examiner WHERE email = ?", (IMPORT_ACCOUNT_EMAIL,)).fetchone()
    if row:
        return row["id"]
    account_id = str(uuid.uuid4())
    now = clock.iso()
    db.execute(
        """INSERT INTO examiner (id, name, email, role, status, created_at, removed_at)
           VALUES (?, ?, ?, 'examiner', 'removed', ?, ?)""",
        (account_id, IMPORT_ACCOUNT_NAME, IMPORT_ACCOUNT_EMAIL, now, now),
    )
    return account_id


def apply_plan(plan, examiner_email=None):
    """Create the planned questions that are not in the bank yet. Returns (created, already_present)."""
    db = get_db()
    present = existing_keys(db)
    creator = import_account(db, examiner_email)
    created = already = 0
    for item in plan.items:
        if item.key in present:
            already += 1
            continue
        qbank.create_question(item.kind, item.text, item.content, creator)
        present.add(item.key)
        created += 1
    return created, already


def describe(item):
    if item.kind == qbank.OPEN:
        return f"open: {format_series(item.content)}"
    return item.kind


# --- The default question set (a JSON file generated from an import) ---------------------


def plan_to_data(plan, source):
    """The plan as plain data for app/data/default_questions.json."""
    questions = []
    for item in plan.items:
        entry = {"source_ref": f"Q.{item.number}", "kind": item.kind, "text": item.text}
        if item.kind == qbank.MULTIPLE_CHOICE:
            options, correct = item.content
            entry.update(options=options, correct=correct)
        elif item.kind == qbank.TRUE_FALSE:
            entry.update(correct=item.content)
        else:
            entry.update(series=[[number, plus] for number, plus in item.content])
        questions.append(entry)
    return {"source": source, "questions": questions}


def plan_from_data(data):
    """Read the JSON data back into a Plan, checking every question against the question bank rules."""
    plan = Plan()
    for entry in data["questions"]:
        kind, text, ref = entry["kind"], entry["text"], entry.get("source_ref", "?")
        if kind == qbank.MULTIPLE_CHOICE:
            options, correct = list(entry["options"]), entry["correct"]
            errors = qbank.validate_multiple_choice(text, options, correct)
            content, key = (options, correct), (kind, text, tuple(options), correct)
        elif kind == qbank.TRUE_FALSE:
            correct = bool(entry["correct"])
            errors = qbank.validate_true_false(text, "true" if correct else "false")
            content, key = correct, (kind, text, correct)
        elif kind == qbank.OPEN:
            series = [(number, bool(plus)) for number, plus in entry["series"]]
            errors, _ = qbank.validate_open(text, format_series(series))
            content, key = series, (kind, text, tuple(series))
        else:
            raise ValueError(f"{ref}: unknown question type {kind!r}")
        if errors:
            raise ValueError(f"{ref}: " + "; ".join(errors.values()))
        plan.items.append(PlanItem(ref.removeprefix("Q."), kind, text, content, key))
    return plan


def load_default_plan(path=DEFAULT_QUESTIONS_PATH):
    with open(path, encoding="utf-8") as handle:
        return plan_from_data(json.load(handle))
