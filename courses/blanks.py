"""Teacher notation and grading for reusable option banks."""
import re

from django import forms
from django.core.exceptions import ValidationError

from .question_types import QuestionKind, validate_spec

MARKER = re.compile(r"\[\[([1-9][0-9]*(?: *, *[1-9][0-9]*)*)\]\]")


class BlankForm(forms.Form):
    prompt = forms.CharField(label="Instructions", max_length=1500)
    bank = forms.CharField(label="Options", strip=False, max_length=6000,
                           widget=forms.Textarea(attrs={"rows": 5, "placeholder": "1\n6\nrange\n0"}))
    sentence = forms.CharField(label="Text or code", strip=False, max_length=12000,
                               widget=forms.Textarea(attrs={"rows": 5, "spellcheck": "false",
                                   "placeholder": "for i in [[3]]([[1]], [[2]]):\n    print(i)"}))
    explanation = forms.CharField(max_length=2000, widget=forms.Textarea(attrs={"rows": 3}))

    def __init__(self, *args, question, **kwargs):
        super().__init__(*args, **kwargs)
        self.question = question
        if question.pk:
            spec = question.spec
            options = spec["options"]
            sentence = spec["segments"][0]
            for accepted, part in zip(spec["accepted"], spec["segments"][1:]):
                indices = ",".join(str(options.index(value)+1) for value in accepted)
                sentence += "[[" + indices + "]]" + part
            self.initial.update(prompt=question.prompt, sentence=sentence,
                                bank="\n".join(options), explanation=question.explanation)

    def clean_bank(self):
        options = [v.strip() for v in self.cleaned_data["bank"].splitlines() if v.strip()]
        if not 2 <= len(options) <= 30 or len(set(options)) != len(options):
            raise forms.ValidationError("Enter 2–30 different options, one per line.")
        if any(len(option) > 240 for option in options):
            raise forms.ValidationError("Limit each option to 240 characters.")
        return options

    def clean(self):
        data = super().clean()
        if "bank" not in data or "sentence" not in data:
            return data
        sentence = data["sentence"].replace("\r\n", "\n")
        parts = MARKER.split(sentence)
        segments = parts[::2]
        if not 2 <= len(segments) <= 21 or any("[[" in s for s in segments):
            self.add_error("sentence", "Use 1–20 blanks such as [[1]] or [[2,3]].")
            return data
        try:
            accepted = [[data["bank"][int(n)-1] for n in marker.split(",")]
                        for marker in parts[1::2]]
        except (IndexError, ValueError):
            self.add_error("sentence", "Use existing option numbers in every blank.")
            return data
        spec = {"options": data["bank"], "segments": segments, "accepted": accepted}
        try:
            validate_spec(QuestionKind.FILL_BLANK, spec)
        except ValidationError as exc:
            self.add_error("sentence", exc.messages)
        data["spec"] = spec
        return data

    def save(self):
        for field in ("prompt", "explanation", "spec"):
            setattr(self.question, field, self.cleaned_data[field])
        self.question.save()


def grade_blanks(question, answer):
    """Answers are ordered lists of exact option labels, never client scores."""
    spec = question.spec
    validate_spec(question.kind, spec)
    if (not isinstance(answer, list) or len(answer) != len(spec["accepted"])
            or any(not isinstance(v, str) or not v.strip() or len(v) > 240 or "\0" in v
                   or ("options" in spec and v not in spec["options"]) for v in answer)):
        raise ValidationError("Complete every blank with a valid answer.")
    return [v in allowed for v, allowed in zip(answer, spec["accepted"])]


class CompletionForm(forms.Form):
    prompt = forms.CharField(label="Instructions", max_length=1500)
    template = forms.CharField(label="Python code", strip=False, max_length=12000,
        widget=forms.Textarea(attrs={"rows": 7, "spellcheck": "false",
                                     "placeholder": "[[?]] double(x):\n    return x * [[?]]"}))
    keys = forms.CharField(label="Answers in order", max_length=6000,
        widget=forms.Textarea(attrs={"rows": 4, "placeholder": "def\n2 | 1 + 1"}))
    explanation = forms.CharField(max_length=2000, widget=forms.Textarea(attrs={"rows": 3}))

    def __init__(self, *args, question, **kwargs):
        super().__init__(*args, **kwargs)
        self.question = question
        if question.pk:
            self.initial.update(prompt=question.prompt, explanation=question.explanation,
                template="[[?]]".join(question.spec["segments"]),
                keys="\n".join(" | ".join(row) for row in question.spec["accepted"]))

    def clean(self):
        data = super().clean()
        if "template" not in data or "keys" not in data:
            return data
        parts = data["template"].replace("\r\n", "\n").split("[[?]]")
        accepted = [[v.strip() for v in line.split(" | ")] for line in data["keys"].splitlines()]
        if len(parts) != len(accepted) + 1 or len(accepted) > 20:
            raise forms.ValidationError("Use 1–20 [[?]] markers and one answer line per marker.")
        if any(len(v) > 240 for row in accepted for v in row):
            raise forms.ValidationError("Limit each answer to 240 characters.")
        data["spec"] = {"segments": parts, "accepted": accepted}
        try:
            validate_spec(QuestionKind.CODE_COMPLETION, data["spec"])
        except ValidationError as exc:
            raise forms.ValidationError(exc.messages) from exc
        return data

    def save(self):
        for field in ("prompt", "explanation", "spec"):
            setattr(self.question, field, self.cleaned_data[field])
        self.question.save()
