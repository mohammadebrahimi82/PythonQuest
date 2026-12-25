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


def question(data):
    choices = distinct([text(c, 240, "choice") for c in items(data["choices"], 4, "choices")],
                       "choices")
    if any("\n" in c or "\r" in c for c in choices):
        raise ValueError("Keep each choice on one line.")
    key = data["key"]
    if type(key) is not int or not 1 <= key <= 4:
        raise ValueError("Select one correct answer.")
    return {"prompt": text(data["prompt"], 1500, "question"), "choices": choices,
            "key": key, "explanation": text(data["explanation"], 2000, "explanation")}


def lesson(data, count):
    questions = [question(q) for q in items(data["questions"], count, "quiz questions")]
    distinct([q["prompt"] for q in questions], "questions")
    return {"title": text(data["title"], 120, "lesson title"),
            "content": text(data["content"], 12000, "lesson content"), "questions": questions}


def generate(kind, context):
    prompt = Path(__file__).with_name("prompts").joinpath(f"{kind}_v1.txt").read_text("utf8")
    try:
        raw = complete([{"role": "system", "content": prompt},
                        {"role": "user", "content": json.dumps(context, ensure_ascii=False)}],
                       max_tokens=600 if kind == "outline" else 3500)
        if not isinstance(raw, str):
            raise ValueError
        raw = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", raw, flags=re.I)
        data = json.loads(raw)
        if kind == "outline":
            return outline(data, context["lesson_count"])
        return lesson(data, context["question_count"])
    except (KeyError, TypeError, ValueError, IndexError, RecursionError):
        raise DraftError("AI returned an incomplete or invalid draft. Retry or simplify the instructions.") from None
