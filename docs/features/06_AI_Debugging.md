# AI-powered code debugging

**PythonQuest · 06 / 07 · Learner support**

After a practice run, the learner can ask the tutor about that specific result. The server verifies the run before building the conversation and sends no private test cases.

## What happens when the learner asks for help

The practice endpoint returns a signed record of the run. Opening Debug with AI prepares a conversation. Sending the first question shares the snapshot with the configured AI provider and saves it for follow-ups.

| Data | How the tutor uses it |
| --- | --- |
| Run snapshot | Source, standard input, success flag and captured output or error describe the actual execution. |
| Challenge context | The public prompt and visible examples help interpret the result. Private test cases and the stored solution are excluded. |
| Ownership and age | A new debug chat requires a matching learner and question. The signed receipt is accepted for up to 900 seconds. |

## Interaction sequence

```mermaid
sequenceDiagram
    participant P0 as Learner
    participant P1 as Run endpoint
    participant P2 as Tutor
    participant P3 as AI provider
    P0->>P1: Run program
    P1->>P0: Return signed snapshot
    P0->>P2: Send debug question
    P2->>P3: Send verified context
    P3->>P2: Return a hint
    P2->>P0: Return saved feedback
    P0->>P2: Ask about the same run
```

## Worked example

A learner writes “n = int(input())” on line one and “print(number * 2)” on line two. The runtime reports NameError. A useful hint asks the learner to compare the name assigned on line one with the name read on line two.

## Storage and follow-ups

After the learner sends a message, Conversation.debug_run stores the verified snapshot. Later turns use that saved run. Editing the program disables starting a fresh debug chat from the old result. Run the updated program and reopen Debug with AI to discuss the new version.

## Failure handling

An expired or modified receipt requires a new run. If the AI provider fails, local tips can address syntax errors, undefined names, division by zero, missing input and runaway loops. The chat labels the response as a fallback.

## Test it yourself

Reproduce the example, open Debug with AI and ask “Which line should I check?” Correct the variable name, run with input 7, and confirm 14. Open a new debug conversation and verify that it refers to the successful run.

## Current limit and next step

A signature protects integrity. It does not hide the program contents. Leave credentials and personal information out of examples. A future control could let learners delete stored debug snapshots independently of the conversation.

## Automated checks

[Shared contracts passed](https://github.com/mohammadebrahimi82/PythonQuest/actions/runs/52537061582) at [987cdae](https://github.com/mohammadebrahimi82/PythonQuest/tree/987cdae4b7cdbed24e47aba3a98c1132812625af). AI checks use simulated responses. Live GapGPT quality was not assessed.

- [`test_run_is_opt_in_and_followups_preserve_context`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/tutor/test_debug.py) — Running alone does not call the tutor. A follow-up preserves the verified error context.
- [`test_tampering_wrong_question_and_owner`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/tutor/test_debug.py) — Modified receipts and mismatched learner or question IDs are rejected.

## Implementation files

- [`learning/debug.py`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/learning/debug.py)
- [`tutor/views.py`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/tutor/views.py)
- [`tutor/chat.py`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/tutor/chat.py)
