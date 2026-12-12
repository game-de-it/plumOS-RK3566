"""Exercise the staged launcher's DSP migration and argv without emulation."""
import json
from pathlib import Path
import subprocess
import tempfile

launcher = Path(__file__).with_name("plumos-yabasanshiro-pirry-launch").read_text()
fragment = launcher[launcher.index("# Pirry reads DSP"):launcher.index("for bios in ")]
script = """
set -eu
config=$1
root=$1
model=$2
rom='game with spaces.cue'
""" + fragment + 'printf "%s\\n" "$@"\n'

with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    (root / "bin").mkdir()
    python = root / "bin/plumos-python"
    python.write_text('#!/bin/sh\nexec python3 "$@"\n')
    python.chmod(0o755)
    path = root / "default.config"

    def launch(board):
        args = subprocess.check_output(
            ["sh", "-c", script, "test", folder, board], text=True
        ).splitlines()
        expected = ["-r", "3", "-a", "-i", "game with spaces.cue"]
        if board != "Powkiddy RGB20 Pro":
            expected.insert(0, "-nf")
        assert args == expected, args
        return json.loads(path.read_text())

    for value in (None, 0, 1):
        original = {"show fps": 1}
        if value is not None:
            original["sound dsp"] = value
        path.write_text(json.dumps(original))
        first = launch("Powkiddy RGB20 Pro")
        assert first["sound dsp"] == (value or 0)
        assert launch("Powkiddy RGB20 Pro") == first
        assert launch("Powkiddy RGB30") == original

    path.write_text("{}")
    changed = launch("Powkiddy RGB20 Pro")
    changed.update({"sound dsp": 1, "show fps": 0})
    path.write_text(json.dumps(changed))
    assert launch("Powkiddy RGB30") == {"sound dsp": 1, "show fps": 0}
