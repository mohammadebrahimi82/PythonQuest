"""Validate both provider output and edited drafts from the browser."""
import json
import re
from pathlib import Path

from .client import DraftError, complete


def text(value, limit, field):
    if not isinstance(value, str) or not value.strip() or len(value) > limit or "\0" in value:
        raise ValueError(f"Check {field} (1–{limit} characters).")
    value.encode("utf-8")
    return value.strip()


def distinct(values, label):
    if len({v.casefold() for v in values}) != len(values):
        raise ValueError(f"Use distinct {label}.")
    return values


def items(value, count, name):
    if not isinstance(value, list) or len(value) != count:
        raise ValueError(f"Expected {count} {name}.")
    return value


def outline(data, count):
    return {
        "title": text(data["title"], 120, "course title"),
        "topics": distinct([text(v, 120, "lesson title") for v in
                            items(data["topics"], count, "lessons")], "lesson titles"),
    }


FIELDS = {"TRUE_FALSE": ("answers",), "SHORT_TEXT": ("answers",),
          "FILL_BLANK": ("bank", "sentence"), "CODE_COMPLETION": ("template", "keys"),
          "CODING": ("starter_code", "stdin_0", "stdout_0", "stdin_1", "stdout_1",
                     "stdin_2", "stdout_2", "stdin_3", "stdout_3")}


def exercise_prompt():
    return Path(__file__).with_name("prompts").joinpath("exercises_v1.txt").read_text("utf8")


def question(data, kind="MCQ"):
    if not isinstance(data, dict) or data.get("kind", "MCQ") != kind:
        raise ValueError("Question format does not match the request.")
    if kind != "MCQ":
        result = {"kind": kind}
        for key in ("prompt", "explanation", *FIELDS[kind]):
            value = data.get(key, "")
            if not isinstance(value, str) or "\0" in value:
                raise ValueError("Invalid exercise field.")
            value.encode("utf8")
            result[key] = value
        return result
    choices = distinct([text(c, 240, "choice") for c in items(data["choices"], 4, "choices")],
                       "choices")
    if any("\n" in c or "\r" in c for c in choices):
        raise ValueError("Keep each choice on one line.")
    key = data["key"]
    if type(key) is not int or not 1 <= key <= 4:
        raise ValueError("Select one correct answer.")
    return {"prompt": text(data["prompt"], 1500, "question"), "choices": choices,
            "key": key, "explanation": text(data["explanation"], 2000, "explanation")}


def lesson(data, count, kinds=None):
    kinds = kinds or ["MCQ"] * count
    questions = [question(q, kind) for q, kind in
                 zip(items(data["questions"], count, "quiz questions"), kinds, strict=True)]
    distinct([q["prompt"] for q in questions], "questions")
    return {"title": text(data["title"], 120, "lesson title"),
            "content": text(data["content"], 12000, "lesson content"), "questions": questions}


def generate(kind, context):
    prompt = Path(__file__).with_name("prompts").joinpath(f"{kind}_v1.txt").read_text("utf8")
    mixed = kind == "lesson" and any(k != "MCQ" for k in context.get("kinds", []))
    if mixed:
        prompt = prompt.split("Return ONLY")[0] + """
Return one JSON object with title, content and questions. Write Markdown content under 350
words including an objective, explanation, fenced Python example with output and a task.
Return distinct questions in the exact order specified by kinds, one per entry.
""" + exercise_prompt()
    try:
        raw = complete([{"role": "system", "content": prompt},
                        {"role": "user", "content": json.dumps(context, ensure_ascii=False)}],
                       max_tokens=600 if kind == "outline" else (5500 if mixed else 3500))
        if not isinstance(raw, str):
            raise ValueError
        raw = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", raw, flags=re.I)
        data = json.loads(raw)
        if kind == "outline":
            return outline(data, context["lesson_count"])
        return lesson(data, context["question_count"], context.get("kinds"))
    except (KeyError, TypeError, ValueError, IndexError, RecursionError):
        raise DraftError("AI returned an incomplete or invalid draft. Retry or simplify the instructions.") from None
