"""Use the same checks for AI suggestions, teacher edits and bulk draft saves."""
from .blanks import BlankForm, CompletionForm
from .forms import DirectForm, ProgramForm
from .models import Question
from .question_types import QuestionKind

EDITORS = {
    QuestionKind.TRUE_FALSE: (DirectForm, "new_boolean", "direct_form"),
    QuestionKind.SHORT_TEXT: (DirectForm, "new_short", "direct_form"),
    QuestionKind.FILL_BLANK: (BlankForm, "new_blank", "blank_form"),
    QuestionKind.CODE_COMPLETION: (CompletionForm, "new_completion", "blank_form"),
    QuestionKind.CODING: (ProgramForm, "new_program", "program_form"),
}


def checked_form(data, lesson=None, *, review=False):
    kind = data["kind"]
    editor = EDITORS[kind][0]
    form = editor(data, question=Question(kind=kind, lesson=lesson))
    if not form.is_valid():
        # Teachers may repair omissions during review. Other validation errors
        # (e.g. conflicting tests) still reject the response. Saves stay strict.
        if review and all(
                error.code in ("required", "missing_output")
                for errors in form.errors.as_data().values() for error in errors):
            return form
        field = next(iter(form.errors))
        label = form.fields[field].label if field in form.fields else "Exercise"
        raise ValueError(f"{label or field} · {form.errors[field][0]}")
    if kind == QuestionKind.CODING:
        tests = form.cleaned_data["spec"]["tests"]
        if len(tests) == 1 and tests[0]["stdin"]:
            raise ValueError("For a program that reads input, include a private test with distinct input.")
    return form
