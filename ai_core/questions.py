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
        if kind != "MCQ":
            if not isinstance(raw, str):
                raise ValueError
            return authoring.question(json.loads(raw.strip().removeprefix("```json").removesuffix("```")), kind, provider=True)
        result = json.loads(raw)
        choices = result["choices"]
        key = result["key"]
        if (type(key) is not int or key not in range(1, 5)
                or not isinstance(choices, list) or len(choices) != 4
                or not all(isinstance(v, str) and v.strip() and "\0" not in v
                           for v in [result["prompt"], result["explanation"], *choices])
                or any(len(v) > 240 or "\n" in v or "\r" in v for v in choices)
                or len({v.strip().casefold() for v in choices}) != 4):
            raise ValueError
        return {"prompt": result["prompt"], "explanation": result["explanation"],
                "key": key, **{f"option_{i}": v for i, v in enumerate(choices, 1)}}
    except (OSError, HTTPException) as exc:
        raise DraftError(f"{transport_error(exc, 'question generation')} Or write the question manually.") from None
    except (ValueError, IndexError, TypeError, KeyError, RecursionError):
        if kind != "MCQ":
            raise DraftError("Invalid exercise draft. Please retry.") from None
        raise DraftError("The provider did not return a valid four-choice question. Try again.") from None
