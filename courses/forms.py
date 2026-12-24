from django import forms
from .models import Course, Lesson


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
