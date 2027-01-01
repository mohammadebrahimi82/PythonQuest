"""Read-only progress for one learner. Published content comes from courses.services."""
from courses.services import lesson_index
from .models import Attempt, Completion


def _at_least_as_good(score, best):
    """Compare score ratios without floats. A tie goes to the newer attempt."""
    return best is None or score["correct"] * best["total"] >= best["correct"] * score["total"]


def course_progress(learner):
    """Group published lessons by course and attach this learner's saved results."""
    published = list(lesson_index())
    ids = [row["id"] for row in published]
    completed = set(Completion.objects.filter(learner=learner, lesson_id__in=ids)
                    .values_list("lesson_id", flat=True))
    scores = {}
    attempts = (Attempt.objects.filter(learner=learner, lesson_id__in=ids)
                .order_by("pk").values("lesson_id", "correct", "total"))
    for attempt in attempts:
        saved = scores.setdefault(attempt["lesson_id"], {"attempts": 0, "last": None, "best": None})
        saved["attempts"] += 1
        saved["last"] = attempt
        if _at_least_as_good(attempt, saved["best"]):
            saved["best"] = attempt

    courses = {}
    for row in published:
        course = courses.setdefault(row["course_id"], {
            "id": row["course_id"], "title": row["course__title"],
            "lessons": [], "completed": 0, "next": None})
        item = {"id": row["id"], "title": row["title"], "position": row["position"],
                "completed": row["id"] in completed,
                **scores.get(row["id"], {"attempts": 0, "last": None, "best": None})}
        course["lessons"].append(item)
        if item["completed"]:
            course["completed"] += 1
        elif course["next"] is None:
            course["next"] = item
    for course in courses.values():
        course["total"] = len(course["lessons"])
    return list(courses.values())


def lesson_history(learner, lesson_id, limit=10):
    """Return the newest scores, the best score and the completion time."""
    rows = list(Attempt.objects.filter(learner=learner, lesson_id=lesson_id)
                .order_by("-pk").values("correct", "total", "submitted_at"))
    best = None
    for row in reversed(rows):
        if _at_least_as_good(row, best):
            best = row
    completion = Completion.objects.filter(learner=learner, lesson_id=lesson_id).first()
    return {"recent": rows[:limit], "count": len(rows), "best": best,
            "completed_at": completion.completed_at if completion else None}
