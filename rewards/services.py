from .models import LessonAward


def award_completion(completion):
    award, created = LessonAward.objects.get_or_create(completion=completion)
    return award.xp if created else 0
