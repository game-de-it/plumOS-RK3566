"""Install the two pinned upstream RetroArch shader trees, including their assets."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

# Match upstream 'make install' exclusions. Keep notices and include files.
PACKS = {
    "glsl": ("a35069864b4bf30f8c8e740d57206543fb7e745e",
             "c09ae526ed76241be0264a8b526333b6448bd6f2d5f0b17b3f6e6b7f326d470a"),
    "slang": ("5abc83746610d90cced73d6fbe66538a2335fee1",
              "1729b3c42eecda83747d02b32716aa4b3a6f91726ae2c0925b2dd9a7c46b8bf9"),
}


def install(root, kind, revision, digest):
    directory = root / ("shaders_" + kind)
    source = f"https://github.com/libretro/{kind}-shaders/tree/{revision}"
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "shaders.tar.gz"
        subprocess.run(["curl", "-fsSL", "--retry", "3", "-o", archive,
                        f"https://codeload.github.com/libretro/{kind}-shaders/tar.gz/{revision}"],
                       check=True)
        if hashlib.sha256(archive.read_bytes()).hexdigest() != digest:
            raise SystemExit(f"Unexpected archive digest for {source}")
        if directory.exists():
            shutil.rmtree(directory)
        with tarfile.open(archive) as tar:
            for member in tar:
                if member.isdir():
                    continue
                prefix, _, relative = member.name.partition("/")
                if (not member.isfile() or prefix != f"{kind}-shaders-{revision}"
                        or not relative or Path(relative).is_absolute() or ".." in Path(relative).parts):
                    raise ValueError(member.name)
                if relative in ("Makefile", "configure", ".gitlab-ci.yml"):
                    continue
                target = directory / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                with tar.extractfile(member) as src, target.open("xb") as dst:
                    shutil.copyfileobj(src, dst)
        (directory / "SOURCE").write_text(f"{source}\nArchive SHA-256: {digest}\n")
        print(kind, len(list(directory.rglob(f"*.{kind}p"))), "presets")


if __name__ == "__main__":
    for kind, pin in PACKS.items():
        install(Path(sys.argv[1]), kind, *pin)
