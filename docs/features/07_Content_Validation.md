# AI content validation and human review

**PythonQuest · 07 / 07 · Quality control**

AI-generated exercises can contain missing answers or incorrect tests. PythonQuest checks structure and permissions, then asks the teacher to review the educational content before learners see it.

## Where validation happens

The same question editors check generated exercises and teacher edits. The lesson builder makes a narrow exception for missing expected outputs so the teacher can repair them. The final save still requires a valid exercise.

| Stage | Decision |
| --- | --- |
| Generation | Check counts, requested formats, text limits and question fields. Reject malformed responses or unexpected types. |
| Draft review | Open the affected programming exercise and flag missing outputs. Teachers can correct those fields without a new AI call. |
| Save and publish | Revalidate edits, save drafts together and require a separate approval for each lesson. Published lessons are locked in Studio. |

## Interaction sequence

```mermaid
sequenceDiagram
    participant P0 as Teacher
    participant P1 as Builder
    participant P2 as Django
    participant P3 as PostgreSQL
    P0->>P1: Generate a lesson
    P1->>P2: Request draft
    P2->>P1: Return editable fields
    P1->>P0: Flag missing output
    P0->>P1: Correct the expected value
    P1->>P2: Submit reviewed draft
    P2->>P3: Write validated drafts
    P0->>P2: Approve the lesson
    P2->>P3: Publish approved content
```

## Worked example · doubling

A public example uses input 4 with expected output 8. Private test 1 uses input 0 with expected output 0. If private test 2 contains 3 and has no output, enter 6. If private test 3 is unused, leave both fields empty. A zero output is a valid answer.

## Storage and recovery

The builder keeps unsaved work in the browser. If Lesson 2 fails, retry from that lesson or save the completed subset. The latter action requires confirmation. A rejected final save rolls back the database transaction and identifies the affected lesson and exercise when possible.

## Teacher review checklist

Check the learning objective, verify the solution, trace the examples and include edge cases. AI coding drafts require a public example and at least one private case. Use distinct inputs. Ensure starter code and instructions do not reveal private answers.

## Test it yourself

Leave a private input filled and delete its expected output. Confirm the exercise opens and requests a correction. Enter the correct value and save. Check that a learner cannot see the draft until you approve the lesson.

## Current limit and next step

An incorrect but well-formed expected value can pass validation. Teachers must check correctness. A future review screen could compare teacher-supplied reference solutions against draft test cases before approval.

## Automated checks

[Shared contracts passed](https://github.com/mohammadebrahimi82/PythonQuest/actions/runs/52537061582) at [987cdae](https://github.com/mohammadebrahimi82/PythonQuest/tree/987cdae4b7cdbed24e47aba3a98c1132812625af). AI checks use simulated responses. Live GapGPT quality was not assessed.

- [`test_fix_missing_output_without_regenerating`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/courses/tests/test_recovery.py) — An incomplete output can be repaired in the same draft. The first invalid save writes nothing.
- [`test_unused_third_test_and_zero_output`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/courses/tests/test_recovery.py) — The unused third pair is ignored and an expected output of zero survives saving.

## Implementation files

- [`courses/ai_exercises.py`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/courses/ai_exercises.py)
- [`courses/generation.py`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/courses/generation.py)
- [`courses/forms.py`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/courses/forms.py)
