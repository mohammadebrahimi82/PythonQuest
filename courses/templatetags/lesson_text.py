import re

import markdown
import nh3
from django import template
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import PythonLexer

register = template.Library()
TAGS = {"p", "strong", "em", "h1", "h2", "h3", "pre", "code", "ul", "ol",
        "li", "blockquote", "br", "hr"}
FENCE = re.compile(r"^```(?:python|py) *\n(.*?)^``` *$", re.M | re.S | re.I)


@register.filter
def lesson_text(value):
    text = value.replace("\r\n", "\n")
    # Preserve indentation of the original code-only demo lessons.
    if "\n" in text and text.startswith(("x = ", "for ")) and "```" not in text:
        return format_html("<pre>{}</pre>", text)
    parts = FENCE.split(text)
    output = []
    for index, part in enumerate(parts):
        if index % 2:
            # Only Pygments emits styles. No class name or HTML comes from the author.
            output.append(highlight(part, PythonLexer(), HtmlFormatter(noclasses=True)))
        else:
            html = markdown.markdown(part, extensions=["fenced_code", "nl2br"])
            output.append(nh3.clean(html, tags=TAGS, attributes={}))
    return mark_safe("".join(output))
