from django.db.models import Count, F, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from learning.models import Attempt
from . import rules
from .models import LessonAward


def award_completion(completion):
    award, created = LessonAward.objects.get_or_create(completion=completion)
    return award.xp if created else 0


def reward_summary(learner, *, now=None):
    """Calculate XP, level, streak and badges from saved history.

    Nothing is cached or stored twice, so the values survive logout and cannot
    drift from the attempts. Calendar days follow settings.TIME_ZONE. Any saved
    quiz submission counts as activity, including a retake that earns no XP.
    """
    totals = LessonAward.objects.filter(completion__learner=learner).aggregate(
        total_xp=Sum("xp"), lessons=Count("pk"))
    xp = totals["total_xp"] or 0
    zone = timezone.get_default_timezone()
    attempts = Attempt.objects.filter(learner=learner)
    days = (attempts.annotate(day=TruncDate("submitted_at", tzinfo=zone))
            .values_list("day", flat=True).distinct())
    today = timezone.localtime(now or timezone.now(), zone).date()
    days = set(days)
    current, best = rules.streaks(days, today)
    perfect = attempts.filter(total__gt=0, correct=F("total")).exists()
    return {
        "xp": xp,
        **rules.level_progress(xp),
        "streak": current,
        "best_streak": best,
        "active_today": today in days,
        "badges": rules.badges(totals["lessons"], perfect, best),
    }
