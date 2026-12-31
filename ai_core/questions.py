import json
from http.client import HTTPException
from pathlib import Path

from . import authoring
from .client import DraftError, complete, transport_error


def draft_question(lesson, focus, kind="MCQ"):
    system = Path(__file__).with_name("prompts").joinpath("question_v1.txt").read_text("utf-8")
    data = {"title": lesson.title, "difficulty": lesson.difficulty,
            "content": lesson.content[:8000], "focus": focus}
    if kind != "MCQ":
        data["kind"] = kind
        system = "Return ONE question object of the specified kind in the lesson language. " + authoring.exercise_prompt()
    try:
        raw = complete([{"role": "system", "content": system},
                        {"role": "user", "content": json.dumps(data, ensure_ascii=False)}],
                       max_tokens=800 if kind == "MCQ" else 1800)
        if not isinstance(raw, str):
            raise ValueError
        data = json.loads(raw.strip().removeprefix("```json").removesuffix("```"))
        result = authoring.question(data, kind, provider=True)
        if kind != "MCQ":
            return result
        choices = result["choices"]
        key = result["key"]
        return {"prompt": result["prompt"], "explanation": result["explanation"],
                "key": key, **{f"option_{i}": v for i, v in enumerate(choices, 1)}}
    except (OSError, HTTPException) as exc:
        raise DraftError(f"{transport_error(exc, 'question generation')} Or write the question manually.") from None
    except (ValueError, IndexError, TypeError, KeyError, RecursionError):
        if kind != "MCQ":
            raise DraftError("Invalid exercise draft. Please retry.") from None
        raise DraftError("The provider did not return a valid four-choice question. Try again.") from None
