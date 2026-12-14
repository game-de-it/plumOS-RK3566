"""Run with the ARM64 tools image, passing compiled/ and a staged frontend/."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def check(compiled, frontend, root):
    sd = root / 'card'
    roms = sd / 'Roms'
    roms.mkdir(parents=True)
    (root / 'state/frontend').mkdir(parents=True)
    (root / 'bin').symlink_to(compiled.resolve())
    config = root / 'config/frontend'
    config.mkdir(parents=True)
    for name in ('menus.json', 'systems.json'):
        shutil.copy(frontend / 'config/frontend' / name, config)
    builtins = root / 'share/frontend-builtins'
    builtins.mkdir(parents=True)
    for name in ('2048.desktop', 'Mr.Boom.desktop'):
        (builtins / name).touch()
    env = dict(os.environ, PLUMOS_ROOT=str(root), PLUMOS_SDCARD_ROOT=str(sd))
    settings = config / 'settings.json'

    def run(name, *args):
        return subprocess.check_output([str(compiled / name), *args], env=env,
                                       text=True, timeout=15)

    def ui(actions='q'):
        output = run('plumos-controller-ui', '--no-clear', '--script', actions)
        return output.rsplit('plumOS controller UI - ', 1)[-1]

    def empty(screen):
        assert screen.startswith('TOP\n') and 'entries=0 cursor=0' in screen, screen
        assert 'START > UI Settings' in screen

    run('plumos-library-scan')
    defaults = ui()
    for name in ('Pyxel', '2048', 'Mr.Boom', 'Favorites', 'Recent'):
        assert name in defaults, defaults
    settings.write_text('{"show_empty_systems":false}')  # Existing install without the new key.
    assert ui() == defaults
    toggle = 'start,a,down,down,down,down,down,a,b,b'
    visible = ui(toggle)
    assert 'entries=2' in visible and 'Favorites' in visible and 'Recent' in visible
    assert json.loads(settings.read_text())['show_builtins_on_top'] is False
    empty(ui('down,start,a,down,down,down,a,down,a,b,b'))
    empty(ui('up,down,left,right,a,select,b'))
    empty(ui('start,down,down,down,a,b,b'))  # Performance's full list stays local.
    assert 'No systems to show' in run('plumos-text-ui', 'top')
    assert 'Built-ins On TOP' in ui('start,a')
    ui('start,a,down,down,a,b,b')
    all_systems = run('plumos-text-ui', 'top')
    assert 'NES' in all_systems
    assert not any(name in all_systems for name in ('Pyxel', '2048', 'Mr.Boom'))
    empty(ui('start,a,down,down,a,b,b'))
    refresh = 'start,a,a,b,b'
    for alias, game in [('pyxel', 'sample.pyxapp'), ('PYXEL', 'sample.py')]:
        path = roms / alias / game
        path.parent.mkdir(exist_ok=True)
        path.touch()
        top = ui(refresh)
        assert 'entries=1 cursor=1' in top and 'Pyxel' in top, top
        assert game in ui('a')
        assert 'Pyxel' in run('plumos-text-ui', 'top')
        path.unlink()
        empty(ui(refresh))
    (roms / 'nes').mkdir()
    (roms / 'nes' / 'example.nes').touch()
    top = ui(refresh)
    assert 'entries=1 cursor=1' in top and 'NES' in top, top
    (roms / 'nes' / 'example.nes').unlink()
    empty(ui(refresh))
    assert 'entries=3' in ui(toggle)
    assert 'entries=3' in ui()


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as temp:
        check(Path(sys.argv[1]), Path(sys.argv[2]), Path(temp))
    print('TOP visibility checks passed')
