"""Exercise voltage selection on a disposable boot tree using an RN DTB."""
import importlib.util
from pathlib import Path
import struct
import sys
import tempfile
from unittest.mock import patch

src = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("uv", src / "rgb20pro-undervolt.py")
uv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(uv)
stock = Path(sys.argv[1]).read_bytes()
original = (src.parent / "boot-system/rgb20pro-extlinux.conf").read_bytes()

with tempfile.TemporaryDirectory() as tmp:
    uv.BOARD = Path(tmp) / "board"
    uv.FLASH = Path(tmp) / "flash"
    live = uv.BOARD / "opp-table-0/opp-1800000000/opp-microvolt"
    base = uv.FLASH / "plumos-rgb20pro"
    conf = uv.FLASH / "boot/extlinux/extlinux.conf"
    for directory in (live.parent, base, conf.parent):
        directory.mkdir(parents=True)
    (base / uv.STOCK).write_bytes(stock)
    (base / "extlinux.conf").write_bytes(original)
    conf.write_bytes(original)
    model = uv.BOARD / "model"
    model.write_bytes(b"Powkiddy RGB20 Pro\0")
    live.write_bytes(struct.pack(">I", 1050000))
    mounts = []
    with patch.object(uv, "remount", mounts.append), \
         patch.object(uv.os, "sync"), \
         patch.object(Path, "read_text", return_value="dev /flash vfat ro 0 0"):
        assert uv.select("status") == ("OFF", "OFF")
        for key in ("L1", "L2", "L3", "OFF"):
            assert uv.select(key) == ("OFF", key)
            assert uv.select("status") == ("OFF", key)
            assert uv.select(key) == ("OFF", key)
            assert (base / uv.STOCK).read_bytes() == stock
        assert mounts == ["rw", "ro"] * 4
        assert conf.read_bytes() == original
        live.write_bytes(struct.pack(">I", 875000))
        assert uv.select("status") == ("L3", "OFF")
        with patch.object(uv, "replace", side_effect=OSError):
            try:
                uv.select("L1")
            except OSError:
                pass
            else:
                raise AssertionError("write error was ignored")
        assert mounts[-2:] == ["rw", "ro"]
        assert conf.read_bytes() == original
        for invalid in ("dtb", "config", "model"):
            (base / uv.STOCK).write_bytes(stock + b"x" if invalid == "dtb" else stock)
            if invalid == "model":
                model.write_bytes(b"Powkiddy RGB30\0")
            before = original + b"# custom" if invalid == "config" else original
            conf.write_bytes(before)
            try:
                uv.select("L2")
            except (ValueError, StopIteration):
                pass
            else:
                raise AssertionError(invalid)
            assert conf.read_bytes() == before
print("RGB20 Pro undervolt tests passed")
