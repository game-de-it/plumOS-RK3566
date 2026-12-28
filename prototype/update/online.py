"""User-initiated updates from stable plumOS-RK3566 GitHub releases."""
import hashlib
import http.client
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import ssl
import sys
import urllib.error
import urllib.request

REPO = "game-de-it/plumOS-RK3566"
API = f"https://api.github.com/repos/{REPO}/releases"
DOWNLOAD = f"https://github.com/{REPO}/releases/download"
VERSION = re.compile(r"(?:0|[1-9][0-9]{0,5})(?:\.(?:0|[1-9][0-9]{0,5})){2}")
MIB = 1024 * 1024


class Problem(Exception):
    pass


def report(message):
    print(message, flush=True)


class HTTPSRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.startswith("https://"):
            raise Problem("Unsafe download redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "plumOS-RK3566-Updater"})
    response = urllib.request.build_opener(HTTPSRedirect()).open(request, timeout=20)
    if response.status != 200:
        response.close()
        raise Problem("Incomplete server response")
    return response


def small(url, limit):
    with fetch(url) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise Problem("Unexpected server response")
    return data


def version_key(version):
    return tuple(map(int, version.split(".")))


def next_release(current):
    # Stop only at the installed release or the last page. Never skip an
    # incomplete release and silently offer a later delta.
    if not VERSION.fullmatch(current):
        raise Problem("Check installed version")
    releases = {}
    for page in range(1, 11):
        rows = json.loads(small(f"{API}?per_page=30&page={page}", 4 * MIB))
        if not isinstance(rows, list):
            raise Problem("Invalid release list")
        for row in rows:
            tag = row.get("tag_name", "")
            if row.get("draft") or row.get("prerelease") or not tag.startswith("v"):
                continue
            if VERSION.fullmatch(tag[1:]):
                releases[tag[1:]] = row
        if current in releases or len(rows) < 30:
            break
    else:
        raise Problem("Use System Update first")
    if not releases:
        raise Problem("No stable releases found")
    newer = [v for v in releases if version_key(v) > version_key(current)]
    if not newer:
        return None
    target = min(newer, key=version_key)
    name = f"plumos-rk3566-runtime-{target}.tar.gz"
    assets = {a["name"]: a for a in releases[target]["assets"] if a["state"] == "uploaded"}
    if name not in assets or name + ".sha256" not in assets:
        raise Problem("Check release instructions")
    size = assets[name]["size"]
    if not isinstance(size, int) or not 0 < size < 2**32:
        raise Problem("Invalid update size")
    return target, name, size


def download(url, path, size, checksum):
    digest = hashlib.sha256()
    done, last = 0, -1
    with fetch(url) as response, path.open("xb") as out:
        while chunk := response.read(256 * 1024):
            done += len(chunk)
            if done > size:
                raise Problem("Wrong download size")
            out.write(chunk)
            digest.update(chunk)
            percent = done * 100 // size
            if percent != last:
                report(f"Downloading {percent}%")
                last = percent
        out.flush()
        os.fsync(out.fileno())
    if done != size or digest.hexdigest() != checksum:
        raise Problem("Download check failed")


def install(engine, current, release):
    target, name, size = release
    # A separate directory keeps both partial and complete OTA files out
    # of request-latest, which scans the top level by modification time.
    folder = engine.USER_ROOT / "updates" / ".online"
    folder.mkdir(parents=True, exist_ok=True)
    if folder.is_symlink() or not engine.package_under_inbox(folder):
        raise Problem("Invalid update folder")
    part, package = folder / "download.part", folder / "runtime.tar.gz"
    with engine.update_lock():
        if engine.REQUEST_FILE.exists() or engine.RUNTIME_PENDING.exists():
            raise Problem("Restart to finish update")
        part.unlink(missing_ok=True)
        if shutil.disk_usage(folder).free < size + 8 * MIB:
            raise Problem("Free space on SD1")
        url = f"{DOWNLOAD}/v{target}/{name}"
        fields = small(url + ".sha256", 512).split()
        if len(fields) != 2 or fields[1] != name.encode() or not re.fullmatch(b"[a-f0-9]{64}", fields[0]):
            raise Problem("Invalid checksum file")
        checksum = fields[0].decode("ascii")
        try:
            download(url, part, size, checksum)
            report("Checking signature...")
            manifest, _, _ = engine.load_package(part)
            engine.current_compatibility(manifest)
            if (manifest["version"] != target or manifest.get("source_version") != current
                    or manifest["package_type"] != "runtime"):
                raise Problem("Update version mismatch")
            paths = [entry["path"] for entry in manifest["files"]] + manifest.get("delete", [])
            old = [engine.PLUMOS_ROOT / item for item in paths]
            required = (manifest["payload_uncompressed_bytes"] + 64 * MIB +
                        sum(p.stat().st_size for p in old if p.is_file() and not p.is_symlink()))
            if shutil.disk_usage(engine.PLUMOS_ROOT).free < required:
                raise Problem("System storage is full")
            os.replace(part, package)
            engine.fsync_directory(folder)
            report("Preparing restart...")
            # Use the same signed request and boot-time transaction as SD updates.
            engine.request(package)
        finally:
            part.unlink(missing_ok=True)


def main(args):
    for key in ("ALLOW_UNSIGNED", "ALLOW_EXTERNAL", "PUBLIC_KEY", "OPENSSL"):
        os.environ.pop("PLUMOS_UPDATE_" + key, None)
    path = Path(os.environ["PLUMOS_ROOT"]) / "share/update/plumos-system-update.py"
    spec = importlib.util.spec_from_file_location("system_update", path)
    engine = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(engine)
    try:
        current = (engine.PLUMOS_ROOT / "VERSION").read_text().strip()
        release = next_release(current)
        if args == ["check"]:
            if release:
                target, _, size = release
                report(f"READY {current} {target} {size}")
            else:
                report(f"Up to date ({current})")
        elif release and args == ["install", current, release[0], str(release[2])]:
            install(engine, current, release)
            report("VERIFIED")
        else:
            raise Problem("Release changed. Check again")
        return 0
    except Problem as exc:
        report(str(exc))
    except engine.UpdateError as exc:
        print(exc, file=sys.stderr)
        report("Update rejected. Check log")
    except urllib.error.HTTPError as exc:
        report("GitHub busy. Retry later" if exc.code in (403, 429) else f"GitHub error {exc.code}")
    except urllib.error.URLError as exc:
        report("Check date and time" if isinstance(exc.reason, ssl.SSLError) else "Check Wi-Fi and network")
    except (TimeoutError, http.client.HTTPException, ConnectionError):
        report("Connection lost. Retry")
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
        print(exc, file=sys.stderr)
        report("Update failed. Check log")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
