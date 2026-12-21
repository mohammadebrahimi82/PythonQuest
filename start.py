"""Local development launcher. Run after installing requirements."""
import os
import subprocess
import sys
from pathlib import Path

for command in ["migrate", "seed_demo", "runserver " + os.getenv("BIND_ADDRESS", "127.0.0.1:8000")]:
    subprocess.run([sys.executable, "manage.py", *command.split()],
                   cwd=Path(__file__).parent, check=True)
