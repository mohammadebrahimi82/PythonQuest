"""Untrusted AI drafts are editable. Only strict validation can approve a replacement."""
from ai_core import authoring as ai
from ai_core.client import DraftError
from .ai_exercises import checked_form


def editable(value):
    if not isinstance(value, str) or "\0" in value:
        return ""
    return value.encode("utf8", errors="replace").decode("utf8") if value.strip() else ""


def editor_question(raw, kind):
    """Keep usable fields, leaving unknown answers blank rather than guessing."""
    if not isinstance(raw, dict) or raw.get("kind", kind) != kind:
        raw = {}
    q = {name: editable(raw.get(name)) for name in ("prompt", "explanation")}
    if kind == "MCQ":
        choices = raw.get("choices")
        choices = choices if isinstance(choices, list) else []
        q["choices"] = [editable(v) for v in (choices[:4] + [""] * 4)[:4]]
        key = raw.get("key")
        q["key"] = key if len(choices) == 4 and type(key) is int and 1 <= key <= 4 else None
        return q
    for field in ai.FIELDS[kind]:
        value = raw.get(field)
        if field.startswith(("stdin_", "stdout_")) and type(value) in (int, float):
            q[field] = str(value)
        elif kind == "TRUE_FALSE" and field == "answers" and type(value) is bool:
            q[field] = str(value)
        else:
            q[field] = editable(value)
    if kind == "TRUE_FALSE" and q["answers"] not in ("True", "False"):
        q["answers"] = ""
    return ai.question(dict(q, kind=kind), kind, provider=True)


def validate_question(q, kind):
    clean = ai.question(q, kind)
    if kind != "MCQ":
        checked_form(clean)
    return clean


def issues(questions, kinds):
    problems = {}
    seen = set()
    for index, (q, kind) in enumerate(zip(questions, kinds, strict=True)):
        try:
            clean = validate_question(q, kind)
            prompt = clean["prompt"].strip().casefold()
            if prompt in seen:
                raise ValueError("Use distinct questions.")
            seen.add(prompt)
        except (KeyError, TypeError, ValueError, IndexError) as exc:
            problems[index] = str(exc) if type(exc) is ValueError else "Check the question fields."
    return problems


def context(spec, lesson, other_prompts):
    return dict(language=spec["language"], level=spec["level"], topic=spec["topic"],
                title=editable(lesson.get("title"))[:120],
                content=editable(lesson.get("content"))[:8000], other_prompts=other_prompts)


def review(raw, spec, auto_repair):
    kinds = spec["kinds"]
    source = raw.get("questions")
    source = source if isinstance(source, list) else []
    # Keep valid siblings even when the model omits or reorders an exercise.
    slots = [None] * len(kinds)
    for i, q in enumerate(source):
        if not isinstance(q, dict):
            continue
        kind = q.get("kind", "MCQ" if "choices" in q else kinds[i] if i < len(kinds) else None)
        if i < len(kinds) and kinds[i] == kind and slots[i] is None:
            slots[i] = q
        else:
            for j, expected in enumerate(kinds):
                if expected == kind and slots[j] is None:
                    slots[j] = q
                    break
    questions = [editor_question(q, kind) for q, kind in zip(slots, kinds)]
    result = dict(title=spec.get("lesson_title") or editable(raw.get("title")),
                  content=editable(raw.get("content")), questions=questions, repaired=[])
    if len(source) > len(kinds):
        result["notice"] = "AI returned extra questions. Only the requested number is shown."
    problems = issues(questions, kinds)
    if problems and auto_repair:
        tasks = [dict(kind=kinds[i], question=questions[i], error=error)
                 for i, error in problems.items()]
        others = [q["prompt"] for i, q in enumerate(questions) if i not in problems]
        try:
            candidates = ai.replacements(context(spec, result, others), tasks)
        except DraftError:
            candidates = []
        for i, candidate in zip(problems, candidates):
            try:
                fixed = validate_question(ai.question(candidate, kinds[i], provider=True), kinds[i])
            except (KeyError, TypeError, ValueError, IndexError):
                continue
            # A fixed-output replacement cannot repair an input-based exercise.
            if kinds[i] == "CODING" and questions[i]["stdin_0"] and not fixed["stdin_0"]:
                continue
            if any(fixed["prompt"].strip().casefold() == q["prompt"].strip().casefold()
                   for j, q in enumerate(questions) if j != i):
                continue
            questions[i] = fixed
            result["repaired"].append(i + 1)
        problems = issues(questions, kinds)
        if problems:
            result["repair_failed"] = True
    result["issues"] = problems
    return result


def regenerate(spec, lesson, kinds, index):
    questions = ai.items(lesson["questions"], len(kinds), "questions")
    prompts = [editable(q["prompt"])[:1500] for q in questions]
    kind = kinds[index]
    candidate, = ai.replacements(context(spec, lesson, prompts),
                                 [dict(kind=kind)], regenerate=True)
    try:
        q = validate_question(ai.question(candidate, kind, provider=True), kind)
        if q["prompt"].strip().casefold() in {p.strip().casefold() for p in prompts}:
            raise ValueError("Duplicate question.")
        return q
    except (KeyError, TypeError, ValueError, IndexError):
        raise DraftError("AI did not return a new valid question. Your original is unchanged.") from None
