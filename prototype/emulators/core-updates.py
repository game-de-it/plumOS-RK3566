"""Use the same pinned sources for a full build and a SYSTEM repack."""
import hashlib
import json
from pathlib import Path
import sys


def pins():
    rows = Path(__file__).with_name("core-updates.tsv").read_text().splitlines()
    return {name: (revision, license_file) for name, revision, license_file in
            (row.split("\t") for row in rows if row and not row.startswith("#"))}


def recipes(path, subset):
    pending = pins()
    result = []
    for line in path.read_text().splitlines():
        row = line.split("|")
        if row[0] in pending:
            revision, license_file = pending.pop(row[0])
            row[3] = revision
            if subset:
                row.append(license_file)
            result.append("|".join(row))
        elif not subset:
            result.append(line)
    if pending:
        raise SystemExit(f"Missing core recipes: {sorted(pending)}")
    path.write_text("\n".join(result) + "\n")


def stage(root, package):
    component = root / "components/libretro-cores"
    manifest = component / "manifest.json"
    data = json.loads(manifest.read_text())
    entries = {entry["id"]: entry for entry in data["cores"]}
    files = [manifest]
    for name, (revision, _) in pins().items():
        entry = entries[name]
        if entry.get("patch_sha256") != "none":
            raise SystemExit(f"Review platform patches before upgrading {name}")
        binary = root / "cores" / entry["binary"]
        license_path = root / "licenses" / (name + "-LICENSE")
        if package:
            source, built = (package / (name + ".source")).read_text().split()
            if (source, built) != (entry["source"], revision):
                raise SystemExit(f"Unexpected packaged source for {name}")
            for path in (binary, license_path):
                path.write_bytes((package / path.relative_to(root)).read_bytes())
            entry["source_commit"] = revision
        elif entry["source_commit"] != revision:
            raise SystemExit(f"Stale {name} in full build")
        files.extend((binary, license_path))
        version = {
            "beetle_saturn": "v1.32.1",
            "snes9x": "1.63",
            "pcsx_rearmed": "r26",
            "mgba": "0.11-1",
            "nestopia": "2.0.0",
            "picodrive": "2.05",
            "vba_next": "v1.0.2",
            "vbam": "2.1.3",
            # These cores report only the build revision.
            "gearboy": revision[:7],
        }.get(name)
        metadata = {"display_version": version} if version else {}
        if name == "mame2000":
            # 0.37b5 reports a zero state size and rejects both operations.
            metadata.update(savestate="false", savestate_features=None)
        elif name == "km_mame2003_xtreme":
            # The upstream recipe supplies the 2003-Plus .info for both cores.
            metadata.update(display_name="Arcade (MAME 2003-Xtreme)",
                            corename="MAME 2003-Xtreme", display_version="2K25 Amped",
                            description="MAME 2003-Xtreme (Amped). Use matching arcade ROM sets.")
        if metadata:
            info = root / "info" / (name + "_libretro.info")
            lines = info.read_text().splitlines()
            for key, value in metadata.items():
                field = key + " = "
                if value is None:
                    lines = [line for line in lines if not line.startswith(field)]
                    continue
                if sum(line.startswith(field) for line in lines) != 1:
                    raise SystemExit(f"Unexpected {key} metadata for {name}")
                lines = [field + json.dumps(value) if line.startswith(field) else line
                         for line in lines]
            info.write_text("\n".join(lines) + "\n")
            files.append(info)
        for alias in entry["binary_aliases"]:
            target = root / "cores" / alias
            if target.read_bytes() != binary.read_bytes():
                target.write_bytes(binary.read_bytes())
            files.append(target)
    manifest.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    sums = component / "checksums.sha256"
    hashes = dict(line.split("  ", 1)[::-1] for line in sums.read_text().splitlines())
    for path in files:
        hashes[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    sums.write_text("".join(f"{digest}  {path}\n" for path, digest in sorted(hashes.items())))


if __name__ == "__main__":
    mode, dest, *args = sys.argv[1:]
    if mode in ("full", "subset"):
        recipes(Path(dest), mode == "subset")
    elif mode == "stage":
        stage(Path(dest), Path(args[0]) if args else None)
    else:
        raise SystemExit(f"Unknown mode: {mode}")
