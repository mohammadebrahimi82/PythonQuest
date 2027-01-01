"""Game rules as plain functions. No database or Django imports, so they are easy to test.

These are proposed rules. Change them here after both developers agree.
"""
from datetime import timedelta

XP_PER_LEVEL = 30

# (code, title, description, stat, threshold). Every stat only ever grows, so an
# earned badge is never taken away when a teacher publishes more lessons.
BADGES = (
    ("first_lesson", "First steps", "Complete your first lesson.", "completions", 1),
    ("five_lessons", "Study habit", "Complete five lessons.", "completions", 5),
    ("perfect_score", "Flawless", "Get full marks on a quiz.", "perfect", 1),
    ("streak_3", "Three in a row", "Practise on three days in a row.", "best_streak", 3),
    ("streak_7", "Full week", "Practise on seven days in a row.", "best_streak", 7),
)


def level_progress(xp):
    """Level 1 starts at 0 XP. Each level needs XP_PER_LEVEL more."""
    done, into = divmod(xp, XP_PER_LEVEL)
    return {"level": done + 1, "level_xp": into, "level_size": XP_PER_LEVEL}


def streaks(active_days, today):
    """Return (current, best) runs of consecutive calendar days.

    The current run stays alive for the whole day after the last activity and
    drops to zero once a full day has been missed. Future dates are ignored.
    """
    days = sorted({day for day in active_days if day <= today})
    best = run = 0
    previous = None
    for day in days:
        run = run + 1 if previous and day - previous == timedelta(days=1) else 1
        best = max(best, run)
        previous = day
    alive = previous is not None and today - previous <= timedelta(days=1)
    return (run if alive else 0), best


def badges(completions, perfect, best_streak):
    stats = {"completions": completions, "perfect": int(perfect), "best_streak": best_streak}
    return [{"code": code, "title": title, "description": description,
             "earned": stats[stat] >= threshold}
            for code, title, description, stat, threshold in BADGES]


def new_rewards(before, after):
    """Describe what changed between two summaries, using JSON-safe values."""
    had = {badge["code"] for badge in before["badges"] if badge["earned"]}
    return {
        "level_up": after["level"] if after["level"] > before["level"] else None,
        "new_badges": [badge["title"] for badge in after["badges"]
                       if badge["earned"] and badge["code"] not in had],
    }
