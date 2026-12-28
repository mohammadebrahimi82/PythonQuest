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


def checked_form(data, lesson=None):
    kind = data["kind"]
    editor = EDITORS[kind][0]
    form = editor(data, question=Question(kind=kind, lesson=lesson))
    if not form.is_valid():
        raise ValueError("Check the exercise. " + next(iter(form.errors.values()))[0])
    if kind == QuestionKind.CODING and len(form.cleaned_data["spec"]["tests"]) < 2:
        raise ValueError("Include a private test with distinct input.")
    return form
