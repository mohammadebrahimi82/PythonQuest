# Python execution sandbox

**PythonQuest · 04 / 07 · Runtime design**

Run Python lets a learner try a program with custom input and inspect the result before submitting. Practice alone creates no quiz attempt or XP award.

## Where the program runs

Django passes source and input to a Python interpreter compiled into WebAssembly. Wasmtime caches the compiled component and creates a fresh store and instance for each execution. The linker supplies no host functions or WASI services.

| Resource | Limit in the reviewed implementation |
| --- | --- |
| Program and input | Up to 8,000 characters of source and 1,024 characters of input. Empty programs and null characters are rejected. |
| Execution | 64 MiB of linear memory and 50 million fuel units per run. Fuel counts computation rather than elapsed seconds. |
| Output and requests | Up to 4,096 output characters. Practice requests are limited to 30 per user per minute through the Django cache. |

## Interaction sequence

```mermaid
sequenceDiagram
    participant P0 as Learner
    participant P1 as Run endpoint
    participant P2 as Wasmtime
    participant P3 as Python guest
    P0->>P1: Send source and stdin
    P1->>P2: Create bounded store
    P2->>P3: Invoke run
    P3->>P2: Return status and text
    P2->>P1: Return execution result
    P1->>P0: Show output or error
```

## Worked example

Enter 7 as input and run print(int(input()) * 2). The console should show 14. Running print(1 / 0) should show a division error. A subsequent program starts with fresh globals.

## Implementation and storage

The Docker build compiles the guest with componentize-py. The guest redirects standard input and captures printed text. A lock serializes execution in each web process. Practice returns a result directly. An eligible challenge run also returns a signed receipt for optional debugging.

## Failure handling

The runner waits up to ten seconds to acquire its lock. A busy worker can ask the learner to retry. A fuel trap stops an infinite loop. Unsupported operations may produce a generic error. A missing runtime requires rebuilding the web image.

## Test it yourself

Run “while True: pass” in the practice editor, then run “print(42)”. Confirm the first is stopped, the second displays 42 and the score is unchanged. Try a program with no print call to see the empty-output message.

## Current limit and next step

The guest supports a restricted Python environment. Desktop files, network access and many imports are unavailable. Before larger deployments, measure concurrent load and evaluate a dedicated execution worker.

## Automated checks

[Shared contracts passed](https://github.com/mohammadebrahimi82/PythonQuest/actions/runs/52537061582) at [987cdae](https://github.com/mohammadebrahimi82/PythonQuest/tree/987cdae4b7cdbed24e47aba3a98c1132812625af). AI checks use simulated responses. Live GapGPT quality was not assessed.

- [`test_stdin_math_and_isolated_globals`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/courses/tests/test_programs.py) — The guest consumes input and does not retain a previous run’s variable.
- [`test_limits_and_recovery`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/courses/tests/test_programs.py) — The tests exercise fuel, memory, output and file restrictions, then run a valid program.

## Implementation files

- [`learning/runner.py`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/learning/runner.py)
- [`sandbox/guest.py`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/sandbox/guest.py)
- [`learning/views.py`](https://github.com/mohammadebrahimi82/PythonQuest/blob/987cdae4b7cdbed24e47aba3a98c1132812625af/learning/views.py)
