# Interactive exercise types

**PythonQuest · 03 / 07 · Assessment design**

Six exercise formats share the same lesson, authoring workflow and submission service. Each format asks the learner to demonstrate a different skill.

## What the learner submits

Format|Response and scoring rule

| Multiple choice | Select one choice ID. The correct choice earns one point. |
| --- | --- |
| True or false | Select True or False. An exact match earns one point. |
| Short text | Type a listed answer. Outer spaces are ignored. Capitalization matters. One point. |
| Fill in the blanks | Select or drag a reusable option into each blank. Each correct blank earns one point. |
| Code completion | Type a fragment into each blank. Each accepted fragment earns one point. |
| Python challenge | Submit a program. Passing every test earns one point. |

## Interaction sequence

```mermaid
sequenceDiagram
    participant P0 as Teacher
    participant P1 as Django
    participant P2 as PostgreSQL
    participant P3 as Learner
    P0->>P1: Choose format and key
    P1->>P2: Save validated question
    P0->>P1: Approve lesson
    P3->>P1: Open published quiz
    P1->>P2: Read exercise records
    P2->>P1: Return stored questions
    P1->>P3: Show public fields only
```

## Worked example

For a loop, put range, 1 and 6 on separate option lines. Use “for i in [[1]]([[2]], [[3]]):” as the template. The numbers refer to bank positions. The learner sees three blanks. Selecting range, 1 and 6 in that order earns three points.

## Typed alternatives

For code completion, write “[[?]] double(x): return x * [[?]]” and put def and 2 on separate answer lines. A teacher can list alternatives on a single line separated by a vertical bar with spaces around it. The application checks strings and does not execute these fragments.

## Model and validation

Question.kind selects the format. Multiple choice uses related Choice rows. Other types store structured data in Question.spec. The public_question function returns selected fields such as segments, options or public examples. The learner payload excludes private keys.

## Test it yourself

Generate six questions, selecting each format once. Edit at least one answer before saving. Try a repeated bank option, an incorrect capital letter in a keyword and a blank response. Incomplete submissions should create no attempt.

## Current limit and next step

An equivalent code fragment can be rejected when it is absent from the accepted list. Include reasonable alternatives or choose a coding challenge when the result matters more than exact syntax.

## Automated checks

[Shared contracts passed](https://github.com/mohammadebrahimi82/PythonQuest/actions/runs/52537061582) at [987cdae](https://github.com/mohammadebrahimi82/PythonQuest/tree/987cdae4b7cdbed24e47aba3a98c1132812625af). AI checks use simulated responses. Live GapGPT quality was not assessed.

- [`test_six_formats`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/courses/tests/test_direct.py) — A generated lesson with all six formats can be saved.
- [`test_reuse_alternatives_and_mixed_scoring`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/courses/tests/test_blanks.py) — Option reuse and alternate keys work alongside multiple choice.

## Implementation files

- [`courses/question_types.py`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/courses/question_types.py)
- [`courses/blanks.py`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/courses/blanks.py)
- [`courses/services.py`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/courses/services.py)
