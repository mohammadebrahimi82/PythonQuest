"""Local development launcher. Run after installing requirements."""
import os
import subprocess
import sys
from pathlib import Path


def manage(command, *, check=True):
    subprocess.run([sys.executable, "manage.py", *command.split()],
                   cwd=Path(__file__).parent, check=check)


manage("migrate")
# manage("seed_demo")
# Show the bundled course on a new database. An existing copy is never touched, and
# a failed import is printed in the log without stopping the site.
manage("import_course_1 --teacher demo-author --publish --if-missing", check=False)
manage("runserver " + os.getenv("BIND_ADDRESS", "127.0.0.1:8000"))