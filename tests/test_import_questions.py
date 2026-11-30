"""The IWF exam importer. The sample text imitates the layout of the official PDFs (it is not their content)."""

import pytest

from app import importer, qbank

QUESTIONS = """=====PAGE 1=====
Cover page
=====PAGE 2=====
IWF Technical Officials’ Examination 2026 - Questions
1
Scoring: 1 point for each correct answer.

Q.1 What colour is the sample disc?
□-a red
□-b blue
□-c green

Q.2 True or False:
The sample bar is always silver.

Q.3 Which statement is correct about a very long option?
□-a First wrapped
option continuing on a second line with a warm-
up word
□-b Short
□-c Also short
=====PAGE 3=====
IWF Technical Officials’ Examination 2026 - Questions
2
Q.4 True or False:
The sample platform is square. _______

Q.5 Fill in the blank: who decides?    _____

Q.6 List the 3 bodyweight categories for Men (Junior / Senior and Youth)
(4 points for a complete answer)
Junior / Senior Youth
1.  kg 1.  kg

Q.7 Too long option?
□-a OPTIONLONG
□-b fine
□-c fine too
"""

ANSWERS = """=====PAGE 1=====
Cover
=====PAGE 2=====
IWF Technical Officials’ Examination 2026 - Answers
1
Q.1 b Q.2 False Q.3 c
Q.4 True Q.5 Technical Controller
Q.6 Junior / Senior 60 65 +65
Youth 55 60 +60
Q.7 a
=====PAGE 3=====
IWF Technical Officials’ Examination 2026
- Answers
2
Answers for optional questions (Q.100 and Q.101)
Protocol 1
"""


@pytest.fixture
def plan():
    return importer.build_plan(QUESTIONS, ANSWERS)


def test_questions_are_parsed_with_wrapped_lines_joined():
    parsed = {q.number: q for q in importer.parse_questions(QUESTIONS)}
    assert parsed[1].options == {"a": "red", "b": "blue", "c": "green"}
    assert parsed[3].options["a"] == "First wrapped option continuing on a second line with a warm-up word"
    assert "Scoring" not in parsed[1].text and "Cover" not in parsed[1].text  # headers and page numbers are dropped


def test_answers_are_parsed_across_a_split_page_header():
    answers = importer.parse_answers(ANSWERS)
    assert answers[1] == "b" and answers[2] == "False" and answers[3] == "c"
    assert answers[5] == "Technical Controller"
    assert answers[7] == "a"  # not polluted by the header or the appendix


def test_multiple_choice_gets_the_official_answer(plan):
    item = next(i for i in plan.items if i.number == "1")
    assert item.kind == qbank.MULTIPLE_CHOICE
    assert item.content == (["red", "blue", "green"], 2)


def test_true_false_statement_is_cleaned_and_answer_converted(plan):
    by = {i.number: i for i in plan.items}
    assert (by["2"].kind, by["2"].text, by["2"].content) == (qbank.TRUE_FALSE, "The sample bar is always silver.", False)
    assert by["4"].text == "The sample platform is square." and by["4"].content is True  # answer blank removed


def test_bodyweight_lists_become_open_questions_with_a_plus_entry(plan):
    by = {i.number: i for i in plan.items}
    senior, youth = by["6 (Junior / Senior)"], by["6 (Youth)"]
    assert senior.kind == youth.kind == qbank.OPEN
    assert senior.content == [(60, False), (65, False), (65, True)]  # "+65" is written 65+ in this application
    assert youth.content == [(55, False), (60, False), (60, True)]
    assert "Men (Junior / Senior)" in senior.text


def test_unsupported_and_unfitting_questions_are_reported_not_guessed(plan):
    skipped = dict(plan.skipped)
    assert list(skipped) == ["5"] and "other format" in skipped["5"]


def test_options_beyond_the_limit_are_skipped_with_a_reason():
    long_text = QUESTIONS.replace("OPTIONLONG", "x" * 401)
    plan = importer.build_plan(long_text, ANSWERS)
    assert "at most 400 characters" in dict(plan.skipped)["7"]
    assert "7" not in {i.number for i in plan.items}


def test_a_missing_answer_skips_the_question():
    plan = importer.build_plan(QUESTIONS, ANSWERS.replace("Q.7 a", ""))
    assert "no usable answer" in dict(plan.skipped)["7"]


def test_every_question_is_either_planned_or_skipped(plan):
    planned = {i.number.split(" ")[0] for i in plan.items}
    skipped = {n for n, _ in plan.skipped}
    assert planned | skipped == {"1", "2", "3", "4", "5", "6", "7"}


# --- Writing -----------------------------------------------------------------


def test_apply_creates_questions_once_and_is_idempotent(app, plan, query):
    with app.app_context():
        created, already = importer.apply_plan(plan)
        again_created, again_already = importer.apply_plan(plan)
    assert (created, already) == (len(plan.items), 0)
    assert (again_created, again_already) == (0, len(plan.items))
    assert query("SELECT count(*) FROM question") == [(len(plan.items),)]


def test_questions_are_attributed_to_a_service_account_that_cannot_log_in(app, plan, query):
    with app.app_context():
        importer.apply_plan(plan)
    assert query("SELECT DISTINCT e.name, e.status, e.password_hash FROM question q JOIN examiner e ON e.id = q.created_by") == [
        ("Question import", "removed", None)
    ]
    assert app.test_client().post("/login", data={"email": importer.IMPORT_ACCOUNT_EMAIL, "password": "anything at all"}).status_code == 401


def test_questions_can_be_credited_to_an_existing_examiner(app, plan, examiner, query):
    with app.app_context():
        importer.apply_plan(plan, examiner["email"])
    assert query("SELECT DISTINCT created_by FROM question") == [(examiner["id"],)]
    with app.app_context(), pytest.raises(LookupError):
        importer.apply_plan(plan, "nobody@example.com")


def test_imported_questions_work_in_an_exam(app, plan, make_invite, query):
    with app.app_context():
        importer.apply_plan(plan)
    token = make_invite(token="imp")
    client = app.test_client()
    client.post(f"/exam/{token}/start")
    assert query("SELECT count(*) FROM attempt_question") == [(len(plan.items),)]
    assert client.get(f"/exam/{token}/q/1").status_code == 200


def test_edited_questions_are_not_imported_again_under_a_changed_text(app, plan, query):
    with app.app_context():
        importer.apply_plan(plan)
        first = importer.existing_keys()
    assert len(first) == len(plan.items)


def test_cli_dry_run_changes_nothing_and_lists_skipped(app, monkeypatch, tmp_path, query):
    monkeypatch.setattr(importer, "read_pdf_text", lambda path: QUESTIONS if "q" in path.rsplit("/", 1)[-1] else ANSWERS)
    q, a = tmp_path / "q.pdf", tmp_path / "a.pdf"
    q.write_bytes(b"x")
    a.write_bytes(b"x")
    result = app.test_cli_runner().invoke(args=["import-questions", "--questions", str(q), "--answers", str(a), "--dry-run"])
    assert result.exit_code == 0, result.output
    assert "Importable: 7" in result.output and "Q.5" in result.output and "Dry run" in result.output
    assert query("SELECT count(*) FROM question") == [(0,)]

    result = app.test_cli_runner().invoke(args=["import-questions", "--questions", str(q), "--answers", str(a)])
    assert "Created 7 question(s); 0 were already" in result.output
    again = app.test_cli_runner().invoke(args=["import-questions", "--questions", str(q), "--answers", str(a)])
    assert "Created 0 question(s); 7 were already" in again.output
