from django import forms
from .models import Course, Lesson
from .question_types import QuestionKind, validate_spec


class CourseForm(forms.ModelForm):
    class Meta:
        model = Course
        fields = ["title"]
        labels = {"title": "Course title"}


class LessonForm(forms.ModelForm):
    difficulty = forms.TypedChoiceField(
        choices=[(1, "Beginner"), (2, "Intermediate"), (3, "Advanced")], coerce=int)
    position = forms.IntegerField(min_value=1, max_value=2147483647)

    class Meta:
        model = Lesson
        fields = ["title", "position", "difficulty", "content"]
        labels = {"title": "Lesson title", "content": "Lesson content"}
        help_texts = {"content": "Use Markdown for headings and lists. Wrap Python examples "
                      "between a line with ```python and a closing line with ```."}

    def clean_position(self):
        position = self.cleaned_data["position"]
        siblings = self.instance.course.lessons.exclude(pk=self.instance.pk)
        if siblings.filter(position=position).exists():
            raise forms.ValidationError("That position is taken. Choose another number.")
        return position


class QuestionForm(forms.Form):
    prompt = forms.CharField(label="Question", widget=forms.Textarea(attrs={"rows": 2}))
    explanation = forms.CharField(widget=forms.Textarea(attrs={"rows": 3}),
                                  help_text="Explain why the answer is correct.")

    def __init__(self, *args, question, **kwargs):
        super().__init__(*args, **kwargs)
        options = list(question.choices.order_by("pk")) if question.pk else []
        self.initial.update(prompt=question.prompt, explanation=question.explanation)
        self.slots = range(1, max(4, len(options)) + 1)
        for n in self.slots:
            self.fields[f"option_{n}"] = forms.CharField(
                label=f"Choice {n}", max_length=240, required=n <= 2)
        for n, choice in enumerate(options, 1):
            self.initial[f"option_{n}"] = choice.text
            if choice.correct:
                self.initial["key"] = n
        self.fields["key"] = forms.TypedChoiceField(
            label="Correct answer", choices=[("", "Choose the correct answer")] +
            [(n, f"Choice {n}") for n in self.slots], coerce=int)
        self.order_fields(["prompt", *[f"option_{n}" for n in self.slots], "key", "explanation"])

    def clean(self):
        data = super().clean()
        options = {n: data[f"option_{n}"] for n in self.slots if data.get(f"option_{n}")}
        if len({text.casefold() for text in options.values()}) != len(options):
            raise forms.ValidationError("Every choice must be distinct.")
        if data.get("key") not in options:
            self.add_error("key", "Select a nonempty choice.")
        data["options"] = options
        return data

    def save_draft(self, question):
        data = self.cleaned_data
        question.prompt = data["prompt"]
        question.explanation = data["explanation"]
        question.save()
        question.choices.all().delete()
        for n, text in data["options"].items():
            question.choices.create(text=text, correct=n == data["key"])


class ProgramForm(forms.Form):
    prompt = forms.CharField(label="Challenge", max_length=1500, widget=forms.Textarea(attrs={"rows": 3}))
    starter_code = forms.CharField(required=False, strip=False, max_length=8000,
        widget=forms.Textarea(attrs={"rows": 6, "spellcheck": "false", "placeholder": "n = int(input())"}))
    explanation = forms.CharField(max_length=2000, widget=forms.Textarea(attrs={"rows": 3}))

    def __init__(self, *args, question, **kwargs):
        super().__init__(*args, **kwargs)
        self.question = question
        cases = []
        if question.pk:
            cases = question.spec["tests"]
            self.initial.update(prompt=question.prompt, explanation=question.explanation,
                                starter_code=question.spec["starter_code"])
        for i in range(4):
            label = "Example" if not i else f"Private test {i}"
            for key, title in (("stdin", "input"), ("stdout", "expected output")):
                name = f"{key}_{i}"
                self.fields[name] = forms.CharField(label=f"{label} · {title}", strip=False,
                    max_length=1024, required=False, widget=forms.Textarea(attrs={"rows": 2}))
                if i < len(cases):
                    self.initial[name] = cases[i][key]

    def clean(self):
        data = super().clean()
        tests = []
        for i in range(4):
            stdin, stdout = (data.get(f"{key}_{i}", "").replace("\r\n", "\n")
                             for key in ("stdin", "stdout"))
            if i and not stdin.strip() and not stdout.strip():
                continue
            if not stdout.strip():
                self.add_error(f"stdout_{i}", forms.ValidationError(
                    "Provide the expected output.", code="missing_output"))
            if any(t["stdin"].rstrip("\n") == stdin.rstrip("\n") for t in tests):
                self.add_error(f"stdin_{i}", "Use different input for each test.")
            tests.append({"stdin": stdin, "stdout": stdout, "hidden": bool(i)})
        data["spec"] = {"starter_code": data.get("starter_code", "").replace("\r\n", "\n"),
                        "tests": tests}
        return data

    def save(self):
        for field in ("prompt", "explanation", "spec"):
            setattr(self.question, field, self.cleaned_data[field])
        self.question.save()


class DirectForm(forms.Form):
    prompt = forms.CharField(label="Question", max_length=1500, widget=forms.Textarea(attrs={"rows": 3}))
    answers = forms.CharField(label="Accepted answers", max_length=2410,
        widget=forms.Textarea(attrs={"rows": 3}),
        help_text="One answer per line, up to ten. Capitalization matters. Outer spaces are ignored.")
    explanation = forms.CharField(max_length=2000, widget=forms.Textarea(attrs={"rows": 3}))

    def __init__(self, *args, question, **kwargs):
        super().__init__(*args, **kwargs)
        self.question = question
        if question.kind == QuestionKind.TRUE_FALSE:
            self.fields["prompt"].label = "Statement"
            self.fields["answers"] = forms.ChoiceField(label="Correct answer",
                choices=[("", "Choose an answer"), ("True", "True"), ("False", "False")])
        if question.pk:
            self.initial.update(prompt=question.prompt, explanation=question.explanation,
                                answers="\n".join(question.spec["answers"]))

    def clean_answers(self):
        answers = [line.strip() for line in self.cleaned_data["answers"].splitlines()]
        try:
            validate_spec(self.question.kind, {"answers": answers})
        except forms.ValidationError as exc:
            raise forms.ValidationError(exc.messages) from exc
        return answers

    def save(self):
        self.question.prompt = self.cleaned_data["prompt"]
        self.question.explanation = self.cleaned_data["explanation"]
        self.question.spec = {"answers": self.cleaned_data["answers"]}
        self.question.save()
