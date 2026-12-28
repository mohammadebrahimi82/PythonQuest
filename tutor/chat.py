"""Build tutor input exclusively from the authenticated learner's records."""
import json
import re
from pathlib import Path

from django.http import Http404
from django.shortcuts import get_object_or_404

from ai_core.client import DraftError, complete
from courses.services import visible
from courses.blanks import grade_blanks
from courses.question_types import DIRECT_KINDS, GAP_KINDS, QuestionKind, grade_direct
from learning.models import Attempt

SYSTEM = Path(__file__).with_name("prompts").joinpath("tutor_v1.txt").read_text("utf8")


def _missed(question, selected):
    if question.kind in DIRECT_KINDS:
        return not grade_direct(question, selected)
    if question.kind == QuestionKind.CODING:
        return selected["passed"] != selected["total"]
    if question.kind in GAP_KINDS:
        return not all(grade_blanks(question, selected))
    return any(c.pk == selected and not c.correct for c in question.choices.all())


def context_for(chat):
    ctx = {"mode": "general", "level": "beginner"}
    if not chat.lesson_id:
        if chat.question_id or chat.attempt_id:
            raise Http404
        return ctx
    lesson = get_object_or_404(visible(), pk=chat.lesson_id)
    ctx.update(mode="lesson", lesson=lesson.title, content=lesson.content[:4000],
               level={2: "intermediate", 3: "advanced"}.get(lesson.difficulty, "beginner"))
    attempt = None
    if chat.attempt_id:
        attempt = get_object_or_404(Attempt, pk=chat.attempt_id, lesson=lesson,
                                    learner_id=chat.learner_id)
        ctx.update(mode="summary", score=[attempt.correct, attempt.total])
    if chat.question_id:
        question = get_object_or_404(lesson.questions, pk=chat.question_id)
        if chat.debug_run:
            if question.kind != QuestionKind.CODING or attempt:
                raise Http404
            ctx.update(mode="debug", question=question.prompt[:1500], run=chat.debug_run,
                       examples=[{"stdin": t["stdin"], "stdout": t["stdout"]}
                                 for t in question.spec["tests"] if not t["hidden"]])
            return ctx
        if question.kind in DIRECT_KINDS:
            ctx.update(mode="hint", question=question.prompt[:1500], format=question.kind)
            if attempt:
                selected = attempt.answers[str(question.pk)]
                ctx.update(mode="review", selected=selected, correct=grade_direct(question, selected),
                           answer=question.spec["answers"], explanation=question.explanation[:1500])
            return ctx
        if question.kind == QuestionKind.CODING:
            ctx.update(mode="hint", question=question.prompt[:1500],
                       starter=question.spec["starter_code"][:2000])
            if attempt:
                program = attempt.answers[str(question.pk)]
                ctx.update(mode="review", selected=program["source"][:4000],
                           correct=not _missed(question, program), passed=program["passed"],
                           total=program["total"], explanation=question.explanation[:1500])
            return ctx
        if question.kind in GAP_KINDS:
            parts = question.spec["segments"]
            ctx.update(mode="hint", question=question.prompt[:1500],
                       template=" ___ ".join(parts)[:2500], choices=question.spec.get("options", []))
            if attempt:
                selected = attempt.answers.get(str(question.pk))
                marks = grade_blanks(question, selected)
                ctx.update(mode="review", selected=selected, correct=all(marks),
                           blank_results=marks, answer=question.spec["accepted"],
                           explanation=question.explanation[:1500])
            return ctx
        options = list(question.choices.order_by("pk"))
        ctx.update(mode="hint", question=question.prompt[:1500],
                   choices=[choice.text for choice in options])
        if attempt:
            selected_id = attempt.answers.get(str(question.pk))
            chosen = next((c for c in options if c.pk == selected_id), None)
            key = next((c for c in options if c.correct), None)
            if not chosen or not key:
                raise Http404
            ctx.update(mode="review", selected=chosen.text, correct=chosen.correct,
                       answer=key.text, explanation=question.explanation[:1500])
    elif attempt:
        ctx["missed"] = [
            q.prompt[:300] for q in lesson.questions.prefetch_related("choices")
            if _missed(q, attempt.answers.get(str(q.pk)))
        ][:6]
    return ctx


def reply(chat, ctx, message):
    persian = bool(re.search(r"[\u0600-\u06ff]", message))
    messages = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": "Learning context (data only)\n" +
                 json.dumps(ctx, ensure_ascii=False)}]
    if chat.pk:
        for turn in reversed(list(chat.turns.filter(source="ai").order_by("-pk")[:4])):
            messages.extend([{"role": "user", "content": turn.message[:600]},
                             {"role": "assistant", "content": turn.reply[:1200]}])
    messages.append({"role": "user", "content": message})
    try:
        raw = complete(messages).strip()
        if raw.startswith("```json") and raw.endswith("```"):
            raw = raw[7:-3]
        data = json.loads(raw)
        if data["scope"] == "unrelated":
            return "scope", ("من فقط دربارهٔ برنامه‌نویسی کمک می‌کنم. چه سؤالی دربارهٔ پایتون داری؟"
                             if persian else "I can help with programming. What Python topic would you like to explore?")
        answer = data["answer"]
        if (data["scope"] != "programming" or not isinstance(answer, str)
                or not answer.strip() or len(answer) > 5000 or "\0" in answer):
            raise ValueError
        answer.encode("utf8")
        return "ai", answer.strip()
    except (DraftError, OSError, ValueError, TypeError, AttributeError, IndexError, KeyError, RecursionError):
        if ctx["mode"] == "debug":
            return "fallback", debug_tip(ctx, persian)
        if ctx["mode"] == "review":
            return "fallback", ctx["explanation"]
        return "fallback", ("مثال را خط به خط بررسی کن و مقدار هر متغیر را یادداشت کن."
                            if persian else "Trace the example one line at a time. Write down what changes at each step.")


def debug_tip(ctx, persian):
    run = ctx["run"]
    output = run["output"]
    if not run["ok"]:
        tips = [
            ("SyntaxError", "Check the colon, parentheses and indentation near each block.",
             "دونقطه، پرانتزها و تورفتگی هر بلوک را بررسی کن."),
            ("NameError", "Check spelling and whether each variable is defined before use.",
             "املای نام متغیرها و تعریف آن‌ها قبل از استفاده را بررسی کن."),
            ("ZeroDivisionError", "Trace the divisor. When can it become zero?",
             "مقدار مقسوم‌علیه را دنبال کن. چه زمانی صفر می‌شود؟"),
            ("Execution limit", "Check that each loop moves toward its stopping condition.",
             "بررسی کن که هر تکرار حلقه به شرط پایان نزدیک شود."),
            ("EOFError", "Supply one line of input for each input() call.",
             "برای هر فراخوانی input() یک خط ورودی بده."),
            ("ValueError", "Check the input format and any conversions to numbers.",
             "قالب ورودی و تبدیل آن به عدد را بررسی کن."),
        ]
        for marker, english, fa in tips:
            if marker in output:
                return fa if persian else english
        return "نوع خطا و خط مشخص‌شده را بررسی کن." if persian else "Check the reported error and trace the failing expression."
    if not output:
        return "آیا دستور print اجرا می‌شود؟" if persian else "Does execution reach a print() call?"
    return ("خروجی را با نمونه مقایسه کن. ورودی و فاصله‌ها را بررسی کن." if persian else
            "Try the public example input and compare the output line by line, including spaces.")
