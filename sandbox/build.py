"""Build a guest with no host imports. Run from the repository root."""
from pathlib import Path
import shutil
import subprocess
import sys

directory = Path(__file__).resolve().parent
compiler = shutil.which("componentize-py") or Path(sys.executable).with_name("componentize-py")
target = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else directory / "python.wasm"
subprocess.run([compiler, "-d", "runner.wit", "-w", "runner", "componentize",
                "--stub-wasi", "guest", "-o", target], cwd=directory, check=True)
