"""The changed translation files can be used: what scripts/validate_translation_files.py says about them."""

import os
import re
from pathlib import Path

from checks.core import CheckError, Problem, run

TITLE = "Translation files can be used"
OF_CHANGES = True


def check(repo, changes):
    """Files the script calls invalid, if it did not say so before the pull request."""
    changed = [path for path in changes.files if path.startswith("translations/") and path.endswith((".po", ".json"))]
    found = _validate(repo.root, changed)
    known = _validate(changes.before.root, [changes.files[path] for path in found if changes.files[path]])
    for path, said in found.items():
        old = known.get(changes.files[path], "").splitlines()
        reasons = [line for line in said.splitlines() if line.strip(" -") and line not in old]
        if reasons:
            line = re.search(rf"{re.escape(Path(path).name)}:(\d+):", said)
            text = " ".join(" ".join(reasons).replace(f"{path}:", "line ").split())
            yield Problem(path, int(line[1]) if line else 1, "invalid-file", text[:400], "Correct the file.", key=path)


def _validate(root, files):
    """What the script says about each invalid file."""
    python = Path(os.environ.get("SCRIPTS_HOME", "")) / "bin" / "python"
    if not python.is_file():
        raise CheckError("SCRIPTS_HOME must name the environment of the scripts (see pr-checks.yml).")
    said = {}
    for start in range(0, len(files), 200):
        command = [python, "scripts/validate_translation_files.py", *files[start : start + 200]]
        answer = run(command, cwd=root, ok=(0, 1), both=True)
        if not re.search(r"^(SUCCESS|FAILURE): ", answer, re.MULTILINE):
            raise CheckError(f"scripts/validate_translation_files.py did not finish: {answer.strip()[-600:]}")
        for part in re.split(r"^INVALID: ", answer.partition("INVALID: ")[2], flags=re.MULTILINE):
            name, _, reasons = part.partition("\n")
            if name:
                said[name] = re.split(r"^(?:-{9,}\s+FAILURE:|Traceback|.*Traceback \()", reasons, flags=re.MULTILINE)[0]
    return said
