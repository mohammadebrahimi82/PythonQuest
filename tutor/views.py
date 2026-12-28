import json
import time

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.core.signing import BadSignature
from learning.debug import read_run
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from redis import RedisError

from ai_core.cache import client
from courses.templatetags.lesson_text import lesson_text
from .chat import context_for, reply
from .models import Conversation


def identifier(value):
    if value is None:
        return None
    if type(value) is not int or not 0 < value < 2**63:
        raise ValueError
    return value


def display(turn):
    return {"id": turn.pk, "message": turn.message, "source": turn.source,
            "html": str(lesson_text(turn.reply))}


def thread(chat, ctx, before=None):
    turns = chat.turns.order_by("-pk")
    if before:
        turns = turns.filter(pk__lt=before)
    page = list(turns[:21])
    return JsonResponse({"id": chat.pk, "mode": ctx["mode"], "lesson": ctx.get("lesson"),
                         "question": ctx.get("question"), "correct": ctx.get("correct"),
                         "more": len(page) > 20,
                         "turns": [display(t) for t in reversed(page[:20])]})


@login_required
@never_cache
@require_http_methods(["GET", "POST"])
def chat_api(request):
    mine = Conversation.objects.filter(learner=request.user)
    if request.method == "GET":
        if "id" not in request.GET:
            page = request.GET.get("page", "1")
            if not page.isascii() or not page.isdigit() or len(page) > 6 or int(page) < 1:
                return JsonResponse({"error": "Invalid page."}, status=400)
            start = (int(page) - 1) * 30
            rows = list(mine.values("id", "title", "updated", "lesson__title")[start:start+31])
            return JsonResponse({"chats": rows[:30], "more": len(rows) > 30})
        try:
            pk = identifier(int(request.GET["id"]))
            before = identifier(int(request.GET["before"])) if "before" in request.GET else None
        except ValueError:
            return JsonResponse({"error": "Invalid conversation."}, status=400)
        chat = get_object_or_404(mine, pk=pk)
        return thread(chat, context_for(chat), before)

    try:
        data = json.loads(request.body)
        if not isinstance(data, dict) or not isinstance(data.get("message"), str):
            raise ValueError
        message = data["message"].strip()
        message.encode("utf8")
        if not 1 <= len(message) <= 1500 or "\0" in message:
            raise ValueError
        pk = identifier(data.get("id"))
        if pk:
            chat = get_object_or_404(mine, pk=pk)
        else:
            chat = Conversation(learner=request.user, title=message[:80],
                                lesson_id=identifier(data.get("lesson")),
                                question_id=identifier(data.get("question")),
                                attempt_id=identifier(data.get("attempt")))
        if "debug" in data:
            if pk or not chat.question_id or not chat.lesson_id or chat.attempt_id:
                raise ValueError
            try:
                chat.debug_run = read_run(data["debug"], request.user.pk, chat.question_id)
            except (BadSignature, ValueError):
                return JsonResponse({"error": "Run the program again and reopen Debug with AI."}, status=400)
    except (ValueError, RecursionError):
        return JsonResponse({"error": "Send 1–1,500 characters and valid IDs."}, status=400)
    ctx = context_for(chat)
    if data.get("level") in ("beginner", "advanced"):
        ctx["level"] = data["level"]
    try:
        bucket = f"quest:tutor:{request.user.pk}:{int(time.time()) // 60}"
        count, _ = client.pipeline().incr(bucket).expire(bucket, 120).execute()
    except RedisError:
        return JsonResponse({"error": "Chat is temporarily unavailable. Try again shortly."}, status=503)
    if count > 12:
        return JsonResponse({"error": "Limit of 12 messages per minute. Try again next minute."}, status=429)
    source, answer = reply(chat, ctx, message)
    with transaction.atomic():
        chat.save()
        turn = chat.turns.create(message=message, reply=answer, source=source)
    return JsonResponse({"id": chat.pk, "turn": display(turn)})
