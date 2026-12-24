"""Provider-neutral Chat Completions adapter for unsaved teacher suggestions."""
import json
import os
from http.client import HTTPSConnection, HTTPException
from pathlib import Path
from urllib.parse import urlsplit


class DraftError(Exception):
    pass


def complete(messages):
    url = urlsplit(os.getenv("AI_CHAT_URL", "").strip())
    token = os.getenv("AI_API_KEY", "").strip()
    model = os.getenv("AI_MODEL", "").strip()
    if not (url.scheme == "https" and url.hostname and url.path and model and token):
        raise DraftError("AI is not configured. Set AI_CHAT_URL, AI_MODEL and AI_API_KEY "
                         "in your local .env and recreate the web container.")
    body = json.dumps({"model": model, "messages": messages, "max_tokens": 800})
    connection = HTTPSConnection(url.hostname, url.port, timeout=20)
    try:
        connection.request("POST", url.path, body, headers={
            "Content-Type": "application/json", "Authorization": f"Bearer {token}"})
        response = connection.getresponse()
        if response.status in (401, 403):
            raise DraftError("Provider access denied. Check the local key and model access.")
        if response.status == 429:
            raise DraftError("Provider limit reached. Try later or check your quota.")
        if response.status != 200:
            raise DraftError(f"Provider returned HTTP {response.status}. Check the endpoint and model.")
        return json.loads(response.read(65536))["choices"][0]["message"]["content"]
    finally:
        connection.close()


def draft_question(lesson, focus):
    system = Path(__file__).with_name("prompts").joinpath("question_v1.txt").read_text("utf-8")
    data = {"title": lesson.title, "difficulty": lesson.difficulty,
            "content": lesson.content[:8000], "focus": focus}
    try:
        raw = complete([{"role": "system", "content": system},
                        {"role": "user", "content": json.dumps(data, ensure_ascii=False)}])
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
    except (OSError, HTTPException):
        raise DraftError("The AI service did not respond. Retry or write the question manually.") from None
    except (ValueError, IndexError, TypeError, KeyError, RecursionError):
        raise DraftError("The provider did not return a valid four-choice question. Try again.") from None
