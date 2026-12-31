# Context-aware AI tutoring

**PythonQuest · 02 / 07 · Learner support**

The tutor gives a learner different help before and after submission. It can offer a hint, explain a recorded response or review the whole quiz.

## How the tutor selects context

The chat endpoint accepts identifiers and a message. The server loads the visible lesson, checks the question belongs to it and looks up the signed-in learner’s attempt when one is needed. A learner cannot supply a score or answer key to override these records.

| Mode | Information used to answer |
| --- | --- |
| General or lesson | A general programming request or the lesson title, level and up to 4,000 characters of content. |
| Hint | The current prompt and public exercise details. The stored key and teacher explanation are withheld. |
| Review or summary | A review uses the learner’s recorded answer. A summary includes the score and up to six missed prompts. |

## Interaction sequence

```mermaid
sequenceDiagram
    participant P0 as Learner
    participant P1 as Tutor
    participant P2 as PostgreSQL
    participant P3 as AI provider
    P0->>P1: Ask about a question
    P1->>P2: Load authorized records
    P2->>P1: Return lesson context
    P1->>P3: Send bounded context
    P3->>P1: Return a reply
    P1->>P2: Save conversation and turn
    P1->>P0: Display formatted reply
```

## Worked example

For the question “What does range(1, 6) produce?”, a hint can ask which endpoint Python excludes. After the learner submits an answer, the review can compare it with the recorded key. These modes support different stages of learning.

## History and data flow

Conversation stores the owner and optional lesson, question and attempt. Turn stores each message, reply and source. The provider receives up to four recent AI turns with shortened text. The database retains the longer conversation. Redis counts requests separately from PostgreSQL.

## Failure handling

The tutor accepts messages up to 1,500 characters and allows 12 requests per learner per minute. A Redis failure returns a temporary service error. A provider failure can produce a labeled local tip. In review mode the fallback uses the teacher explanation.

## Test it yourself

Ask for a hint, submit an incorrect answer, then choose Explain last answer. Ask a follow-up in Persian. Reopen History and check that the conversation persists. A different learner should have no access to that conversation.

## Current limit and next step

Withholding the key limits what the model receives. It can still infer a solution. Evaluate hint quality with a set of prompts that pressure the tutor to reveal answers.

## Automated checks

[Shared contracts passed](https://github.com/mohammadebrahimi82/PythonQuest/actions/runs/52537061582) at [987cdae](https://github.com/mohammadebrahimi82/PythonQuest/tree/987cdae4b7cdbed24e47aba3a98c1132812625af). AI checks use simulated responses. Live GapGPT quality was not assessed.

- [`test_hint_omits_key_even_with_forged_fields`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/tutor/tests.py) — The hint context excludes the stored solution even when extra fields are posted.
- [`test_foreign_attempt_and_draft`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/tutor/tests.py) — An attempt from another learner and an unpublished lesson are inaccessible.

## Implementation files

- [`tutor/views.py`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/tutor/views.py)
- [`tutor/chat.py`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/tutor/chat.py)
- [`tutor/models.py`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/tutor/models.py)
