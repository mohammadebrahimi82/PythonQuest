"""Short-lived proof of a practice run. Only a sent tutor request persists it."""
from django.core import signing

SALT = "pythonquest.practice.v1"


def receipt(user_id, question_id, source, stdin, ok, output):
    snapshot = dict(source=source, stdin=stdin, ok=ok, output=output.replace("\0", "\\x00"))
    return signing.dumps([user_id, question_id, snapshot], salt=SALT)


def read_run(token, user_id, question_id):
    if not isinstance(token, str) or len(token) > 250000:
        raise ValueError
    owner, question, snapshot = signing.loads(token, salt=SALT, max_age=900)
    if owner != user_id or question != question_id:
        raise ValueError
    return snapshot
