"""Private authoring data. Never serialize spec directly to learner pages."""
from django.core.exceptions import ValidationError
from django.db import models


class QuestionKind(models.TextChoices):
    MCQ = "MCQ", "Multiple choice"
    FILL_BLANK = "FILL_BLANK", "Fill in the blanks"
    CODE_COMPLETION = "CODE_COMPLETION", "Code completion"
    CODING = "CODING", "Coding challenge"
    TRUE_FALSE = "TRUE_FALSE", "True or false"
    SHORT_TEXT = "SHORT_TEXT", "Short text"


def _require(condition, message):
    if not condition:
        raise ValidationError({"spec": message})


def _strings(values, *, allow_empty=False):
    return isinstance(values, list) and all(
        isinstance(v, str) and (allow_empty or v.strip()) for v in values
    )


def validate_spec(kind, spec):
    if kind not in QuestionKind.values:
        raise ValidationError({"kind": "Unknown question format."})
    _require(isinstance(spec, dict), "Question details must be an object.")
    if kind == QuestionKind.MCQ:
        _require(not spec, "Multiple choice uses the existing Choice records.")
        return
    if kind in DIRECT_KINDS:
        answers = spec.get("answers")
        _require(set(spec) == {"answers"} and _strings(answers) and 1 <= len(answers) <= 10
                 and len(set(answers)) == len(answers)
                 and all(len(v) <= 240 and v == v.strip() and len(v.splitlines()) == 1
                         and "\0" not in v for v in answers),
                 "Enter 1–10 distinct answers, each up to 240 characters.")
        if kind == QuestionKind.TRUE_FALSE:
            _require(answers in (["True"], ["False"]), "Choose True or False.")
        return
    if kind == QuestionKind.CODING:
        _require(set(spec) == {"starter_code", "tests"} and isinstance(spec["starter_code"], str),
                 "Supply starter code and tests.")
        tests = spec["tests"]
        _require(isinstance(tests, list) and tests, "At least one test is required.")
        for case in tests:
            _require(isinstance(case, dict) and set(case) == {"stdin", "stdout", "hidden"}
                     and isinstance(case["stdin"], str) and isinstance(case["stdout"], str)
                     and isinstance(case["hidden"], bool),
                     "Each test requires text stdin, text stdout and a boolean hidden flag.")
        return

    # A blank sits between each adjacent pair of literal segments. No special
    # placeholder characters are needed, even for Python f-strings and braces.
    fields = {"segments", "accepted"}
    if kind == QuestionKind.FILL_BLANK:
        fields.add("options")
    _require(set(spec) == fields, "Unexpected or missing blank fields.")
    parts, answers = spec["segments"], spec["accepted"]
    _require(_strings(parts, allow_empty=True) and len(parts) >= 2,
             "Supply two or more text segments.")
    _require(isinstance(answers, list) and len(answers) == len(parts) - 1,
             "Supply one answer list per blank.")
    options = None
    if kind == QuestionKind.FILL_BLANK:
        bank = spec["options"]
        _require(_strings(bank) and len(bank) >= 2 and len(set(bank)) == len(bank),
                 "Supply at least two distinct options.")
        options = set(bank)
    for accepted in answers:
        _require(_strings(accepted) and accepted and len(set(accepted)) == len(accepted),
                 "Each blank needs one or more distinct accepted strings.")
        if options is not None:
            _require(options.issuperset(accepted), "Every accepted option must be in the bank.")


GAP_KINDS = (QuestionKind.FILL_BLANK, QuestionKind.CODE_COMPLETION)


DIRECT_KINDS = (QuestionKind.TRUE_FALSE, QuestionKind.SHORT_TEXT)


def grade_direct(question, answer):
    validate_spec(question.kind, question.spec)
    if (not isinstance(answer, str) or not answer.strip() or len(answer) > 240
            or any(c in answer for c in ("\n", "\r", "\0"))
            or (question.kind == QuestionKind.TRUE_FALSE and answer not in ("True", "False"))):
        raise ValidationError("Select True or False or enter a short answer.")
    return answer.strip() in question.spec["answers"]
