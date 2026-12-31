# Automatic grading and hidden tests

**PythonQuest · 05 / 07 · Assessment logic**

The server calculates the score from the published questions and the learner’s submitted answers. It records each valid attempt and awards completion XP once per learner and lesson.

## Worked example · a mixed quiz

A learner gets the multiple-choice question right, fills two of three blanks correctly and submits a program that passes the public example but fails a private test. The program contributes one possible point regardless of the number of test cases.

| Exercise | Points earned and available |
| --- | --- |
| Multiple choice | 1 of 1. The selected choice belongs to the question and is correct. |
| Three blanks | 2 of 3. Each position is checked independently. |
| Python challenge | 0 of 1. The program must pass all cases to earn its point. |
| Total | 3 of 5, or 60%. The first valid completion earns 10 XP. |

## Interaction sequence

```mermaid
sequenceDiagram
    participant P0 as Learner
    participant P1 as Quiz service
    participant P2 as Runner
    participant P3 as PostgreSQL
    P0->>P1: Submit all responses
    P1->>P3: Load published questions
    P1->>P2: Run each test case
    P2->>P1: Return output and status
    P1->>P3: Record attempt and completion
    P1->>P3: Create or reuse XP award
    P1->>P0: Return score and XP
```

## Why use a hidden test?

For a doubling challenge, the public case uses input 4 with expected output 8. A hard-coded print(8) passes it. A private case with input -3 with expected output -6 exposes that mistake. The interface reports the number of passing tests while keeping the hidden input and expected output private.

## Scoring and persistence

grade_program removes trailing line breaks from both outputs before comparison. Other whitespace matters. Attempt.answers stores source, passed and total for programs. Completion is unique per learner and lesson. LessonAward has a one-to-one relationship with Completion.

## Failure handling

The service checks the answer IDs and formats inside a transaction. A missing answer or an invalid choice rolls back the write. A valid submission with a wrong answer still counts as a completion. Later attempts receive zero additional XP.

## Test it yourself

Submit the mixed example above with a fresh learner. Correct the program and the missing blank on a second attempt. Verify a score of 5/5 and zero extra XP. Confirm that the first attempt remains in the database.

## Current limit and next step

A three-blank exercise carries three times the weight of one coding challenge. If teachers need equal question weights, define a normalization policy and test its effect on historical scores.

## Automated checks

[Shared contracts passed](https://github.com/mohammadebrahimi82/PythonQuest/actions/runs/52537061582) at [987cdae](https://github.com/mohammadebrahimi82/PythonQuest/tree/987cdae4b7cdbed24e47aba3a98c1132812625af). AI checks use simulated responses. Live GapGPT quality was not assessed.

- [`test_private_tests_grading_tutor_and_retry`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/courses/tests/test_programs.py) — A hard-coded answer fails the hidden case. The corrected solution passes without duplicate XP.
- [`test_atomic_rollback`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/tests/test_contract.py) — A failed submission transaction leaves no partial result.

## Implementation files

- [`learning/services.py`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/learning/services.py)
- [`learning/runner.py`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/learning/runner.py)
- [`rewards/services.py`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/rewards/services.py)
