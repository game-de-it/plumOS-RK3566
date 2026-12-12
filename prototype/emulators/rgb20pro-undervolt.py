"""Select the RN CPU voltage table on RGB20 Pro starting with the next boot.

Voltage targets follow ROCKNIX/distribution 19d2594377f2a5bc529918278f33d40edf2c2c62
projects/ROCKNIX/packages/kernel-drivers/device-tree-overlays/sources/RK3566/
rk3566-undervolt-cpu-l{1,2,3}.dts. Verify byte equality to fdtoverlay output.
"""
import fcntl
import hashlib
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

BOARD = Path("/proc/device-tree")
FLASH = Path("/flash")
STOCK = "rk3566-powkiddy-rgb20-pro.dtb"
# 408, 600, 816, 1104, 1416, 1608, 1800 and disabled boost OPP, in mV.
MV = {
    "OFF": (900, 900, 900, 900, 900, 975, 1050, 1150),
    "L1": (800, 800, 800, 800, 850, 900, 950, 1000),
    "L2": (775, 800, 800, 800, 850, 900, 925, 950),
    "L3": (760, 775, 790, 800, 825, 850, 875, 900),
}
SHA = {
    "OFF": "76be97feadbf9a8b6d6fb27aee1db78c393842af00cefac6ed38eead320d93a9",
    "L1": "29f63aea57b1b097f33c96e6f97ed4b4bd4c561434e713f5660ed51aeba5c854",
    "L2": "9e599b8a3244de222afedbbc59f29710ff117e93c0cd076f683dec95172dbc6e",
    "L3": "fc338ab7b300a8cac929cda409e0323de89f0d61ff5a0d040fad634c3545e910",
}


def require(condition):
    if not condition:
        raise ValueError("Unexpected RGB20 Pro boot configuration")


def voltage_tree(stock, level):
    require(hashlib.sha256(stock).hexdigest() == SHA["OFF"])
    data = bytearray(stock)
    # Fixed offsets only apply to the hash-pinned RN tree above.
    for offset, mv in zip((2524, 2608, 2676, 2756, 2824, 2892, 2960, 3028), MV[level]):
        struct.pack_into(">II", data, offset, mv * 1000, mv * 1000)
    require(hashlib.sha256(data).hexdigest() == SHA[level])
    return bytes(data)


def replace(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        try:
            tmp.write(data)
            tmp.flush()
            os.fsync(tmp.fileno())
            tmp.close()
            require(Path(tmp.name).read_bytes() == data)
            os.replace(tmp.name, path)
            os.sync()
            require(path.read_bytes() == data)
        finally:
            Path(tmp.name).unlink(missing_ok=True)


def remount(mode):
    subprocess.run(["/usr/bin/busybox", "mount", "-o", "remount," + mode, "/flash"],
                   check=True, env={"PATH": "/usr/bin:/bin"})


def select(level):
    require((BOARD / "model").read_bytes().rstrip(b"\0") == b"Powkiddy RGB20 Pro")
    base = FLASH / "plumos-rgb20pro"
    path = FLASH / "boot/extlinux/extlinux.conf"
    original = (base / "extlinux.conf").read_bytes()
    require(original.count(STOCK.encode()) == 1)
    names = {key: STOCK if key == "OFF" else f"cpu-{key.lower()}.dtb" for key in MV}
    configs = {key: original.replace(STOCK.encode(), name.encode()) for key, name in names.items()}
    current = path.read_bytes()
    saved = next(k for k, v in configs.items() if v == current)
    uv = struct.unpack(">I", (BOARD / "opp-table-0/opp-1800000000/opp-microvolt").read_bytes()[:4])[0]
    active = next(k for k, v in MV.items() if v[6] * 1000 == uv)
    if level != "status":
        require(level in MV)
        stock = (base / STOCK).read_bytes()
        tree = stock if level == "OFF" else voltage_tree(stock, level)
        dest = base / names[level]
        if current != configs[level] or not dest.is_file() or dest.read_bytes() != tree:
            require(any(s.split()[1:3] == ["/flash", "vfat"] and "ro" in s.split()[3].split(",")
                        for s in Path("/proc/mounts").read_text().splitlines()))
            try:
                remount("rw")
                if level != "OFF" and not dest.exists():
                    replace(dest, tree)
                require(dest.read_bytes() == tree and path.read_bytes() == current)
                replace(path, configs[level])
            finally:
                remount("ro")
        saved = level
    return active, saved


if __name__ == "__main__":
    if (BOARD / "model").read_bytes().rstrip(b"\0") == b"Powkiddy RGB30":
        helper = Path(__file__).resolve().parents[2] / "bin/rgb20sx-uv"
        os.execl(str(helper), str(helper), sys.argv[1])
    with open("/run/rgb20pro-undervolt.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        print(*select(sys.argv[1]))
