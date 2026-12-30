"""Exercise the staged launcher's initial settings, DSP migration and argv without emulation."""
import json
from pathlib import Path
import subprocess
import tempfile

launcher = Path(__file__).with_name("plumos-yabasanshiro-pirry-launch").read_text()
fragment = launcher[launcher.index('if [ ! -e "$config/default.config" ]'):launcher.index("for bios in ")]
script = """
set -eu
config=$1
root=$1
model=$2
rom=$3
""" + fragment + 'printf "%s\\n" "$@"\n'

with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    (root / "bin").mkdir()
    python = root / "bin/plumos-python"
    python.write_text('#!/bin/sh\nexec python3 "$@"\n')
    python.chmod(0o755)
    path = root / "default.config"

    def launch(board, explicit=False, rom="game with spaces.cue"):
        args = subprocess.check_output(
            ["sh", "-c", script, "test", folder, board, rom], text=True
        ).splitlines()
        expected = ["-r", "3", "-a", "-i", rom]
        if board != "Powkiddy RGB20 Pro" and not explicit:
            expected.insert(0, "-nf")
        assert args == expected, args
        return json.loads(path.read_text())

    assert launch("Anbernic RG353M")["show fps"] == 1
    game = root / "game with spaces.config"
    for fps_key in ("Show Fps", "show fps"):
        for skip in (True, False):
            saved = {fps_key: 0, "frame skip": skip, "Resolution": 2, "Aspect rate": 0}
            game.write_text(json.dumps(saved))
            path.write_text(json.dumps(saved))
            for board in ("Anbernic RG353M", "Powkiddy RGB20 Pro", "Powkiddy RGB30"):
                current = launch(board, explicit=True)
                assert current.get("show fps", 0) == 0
                assert all(current[k] == v for k, v in saved.items())
                assert game.read_text() == json.dumps(saved)

    for content in ('{}', 'invalid', '[]', '{"frame skip": 1}', '{"frame skip": "true"}',
                    '{"other": {"frame skip": true}}'):
        game.write_text(content)
        launch("Anbernic RG353M")
        assert game.read_text() == content
    game.unlink()
    # Pirry strips only the final extension and looks up the basename.
    dotted = root / "テスト 1.2 (JP).config"
    dotted.write_text('{"frame skip": false}')
    launch("Anbernic RG353M", explicit=True, rom="/games/テスト 1.2 (JP).ccd")
    path.write_text('{"frame skip": true}')
    launch("Anbernic RG353M")
    launch("Powkiddy RGB20 Pro")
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
