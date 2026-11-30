"""Scoring a submitted attempt (docs/specs/006-scoring-and-results.md)."""

import json
import uuid

from . import qbank
from .series import score_open_answer

PASS_PERCENT = 80  # fixed; deliberately not configurable


def answer_entries(raw):
    """Stored JSON [[number, hasPlus], ...] -> [(number, bool)]; None/empty -> []."""
    return [(number, bool(plus)) for number, plus in json.loads(raw)] if raw else []


def score_attempt(db, attempt_id):
    """Create the automatic score of every question and the result row. Call once, at submit time."""
    rows = db.execute(
        """SELECT aq.id, aq.question_id, aq.question_version, a.selected_option_id, a.entries
             FROM attempt_question aq LEFT JOIN answer a ON a.attempt_question_id = aq.id
            WHERE aq.attempt_id = ?""",
        (attempt_id,),
    ).fetchall()
    for row in rows:
        # Always the version the candidate was given, even if the question was edited or deleted since.
        question = qbank.load_version(row["question_id"], row["question_version"], db)
        if question["kind"] == qbank.MULTIPLE_CHOICE:
            score = int(row["selected_option_id"] == question["correct_option_id"])
        else:
            score = score_open_answer(question["series"], answer_entries(row["entries"]))
        db.execute(
            """INSERT INTO question_score (id, attempt_question_id, max_score, automatic_score)
               VALUES (?, ?, ?, ?)""",
            (str(uuid.uuid4()), row["id"], question["max_score"], score),
        )
    db.execute("INSERT OR IGNORE INTO attempt_result (attempt_id) VALUES (?)", (attempt_id,))


def summarize(total, max_total):
    """Totals, percentage and pass/fail. Compared without rounding: 80% exactly passes."""
    if not max_total:
        return {"total": total, "max_total": max_total, "percentage": None, "percentage_text": "", "passed": None}
    percentage = total * 100 / max_total
    return {
        "total": total,
        "max_total": max_total,
        "percentage": percentage,
        "percentage_text": f"{round(percentage, 1):g}%",
        "passed": total * 100 >= PASS_PERCENT * max_total,
    }


def attempt_totals(db, attempt_id):
    row = db.execute(
        """SELECT COALESCE(SUM(COALESCE(s.override_score, s.automatic_score)), 0) AS total,
                  COALESCE(SUM(s.max_score), 0) AS max_total
             FROM question_score s JOIN attempt_question aq ON aq.id = s.attempt_question_id
            WHERE aq.attempt_id = ?""",
        (attempt_id,),
    ).fetchone()
    return summarize(row["total"], row["max_total"])
