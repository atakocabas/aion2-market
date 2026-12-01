"""Install the newest GitHub release of Aion 2 Market on this computer (or a given tag).

    .venv\\Scripts\\python scripts\\install_release.py            # latest release, only if newer than installed
    .venv\\Scripts\\python scripts\\install_release.py v0.3.9     # that release
    .venv\\Scripts\\python scripts\\install_release.py --force    # reinstall even when the version matches

Run after every release (once release.yml has attached the installer). Downloads the setup exe from the
public releases API, checks its SHA-256 against the digest GitHub reports, quits the running app (the
installer refuses while it runs), installs silently per user, checks the installed version and starts the
app again if it was running.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import time
import urllib.request
import winreg
from pathlib import Path

REPO = "atakocabas/aion2-market"
APP_ID = "{A47E6054-CB00-4E40-AFDE-48053D9F5870}_is1"       # installer/aion2market.iss AppId
UNINSTALL_KEY = rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\{APP_ID}"
EXE = "Aion2Market.exe"


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json",
                                               "User-Agent": "aion2market-install-script"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.read()


def release(tag: str | None) -> dict:
    path = f"tags/{tag}" if tag else "latest"
    return json.loads(_get(f"https://api.github.com/repos/{REPO}/releases/{path}"))


def installed() -> tuple[str | None, Path | None]:
    """(version, install folder) from the per-user uninstall entry, or (None, None)."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as k:
            version = winreg.QueryValueEx(k, "DisplayVersion")[0]
            folder = winreg.QueryValueEx(k, "InstallLocation")[0]
            return version, Path(folder)
    except OSError:
        return None, None


def _parse(v: str | None) -> tuple[int, ...]:
    parts = (v or "").lstrip("vV").split(".")
    return tuple(int(p) for p in parts) if all(p.isdigit() for p in parts) else ()


def running() -> bool:
    out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {EXE}", "/NH"], capture_output=True, text=True).stdout
    return EXE.lower() in out.lower()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("tag", nargs="?", help="release tag such as v0.3.9 (default: latest)")
    ap.add_argument("--force", action="store_true", help="install even when that version is already installed")
    args = ap.parse_args(argv)

    rel = release(args.tag)
    version = rel["tag_name"].lstrip("vV")
    current, _ = installed()
    print(f"release {rel['tag_name']}, installed {current or 'none'}")
    if not args.force and current and _parse(current) >= _parse(version):
        print("already up to date")
        return 0
    asset = next((a for a in rel["assets"] if a["name"].startswith("Aion2Market-Setup-") and a["name"].endswith(".exe")),
                 None)
    if not asset:
        print("FAIL: the release has no installer yet (is release.yml still running?)")
        return 1

    data = _get(asset["browser_download_url"])
    digest = asset.get("digest") or ""
    if digest.startswith("sha256:") and hashlib.sha256(data).hexdigest() != digest.split(":", 1)[1]:
        print("FAIL: downloaded installer does not match the digest GitHub reports")
        return 1
    setup = Path(tempfile.mkdtemp(prefix="aion2market-")) / asset["name"]
    setup.write_bytes(data)
    print(f"downloaded {asset['name']} ({len(data) / 1e6:.1f} MB){', sha256 ok' if digest else ''}")

    was_running = running()
    if was_running:
        subprocess.run(["taskkill", "/IM", EXE, "/F"], capture_output=True)
        for _ in range(20):
            if not running():
                break
            time.sleep(0.5)
    proc = subprocess.run([str(setup), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-"])
    setup.unlink(missing_ok=True)
    now, folder = installed()
    if proc.returncode != 0 or _parse(now) != _parse(version):
        print(f"FAIL: setup exit {proc.returncode}, installed version now {now}")
        return 1
    print(f"installed {now} in {folder}")
    if was_running and folder:
        subprocess.Popen([str(folder / EXE)], creationflags=subprocess.DETACHED_PROCESS)
        print("restarted the app")
    return 0


if __name__ == "__main__":
    sys.exit(main())
