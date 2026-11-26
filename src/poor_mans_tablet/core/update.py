"""Release updates: check GitHub, verify and install a packaged release.

Installed copies (the ones with a VERSION marker next to the package) can update
themselves from a release tarball; a git checkout keeps using `scripts/update.sh`.
"""
import hashlib
import io
import json
import re
import subprocess
import tarfile
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

from .paths import VERSION_FILE
from .state import installed_version

REPOSITORY = "Ywtoo/poor-mans-tablet"
RELEASES_API = f"https://api.github.com/repos/{REPOSITORY}/releases?per_page=30"
RELEASES_URL = f"https://github.com/{REPOSITORY}/releases"
ASSET_TEMPLATE = "poor-mans-tablet-{tag}.tar.gz"

CHECK_TIMEOUT = 8
DOWNLOAD_TIMEOUT = 60
MAX_JSON_BYTES = 2 << 20
MAX_ARCHIVE_BYTES = 64 << 20

_VERSION = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:[-+].*)?$")


class UpdateError(RuntimeError):
    """A check or an install that could not be completed."""


def version_key(text):
    """`v0.2.0`, `0.2.0` and `v0.1.0-6-gabc` all compare by their base version."""
    match = _VERSION.match((text or "").strip())
    return tuple(int(part) for part in match.groups()) if match else None


def is_installed():
    """True for the copy install.sh created, not for a git checkout."""
    return VERSION_FILE.exists()


def _get(url, timeout, opener):
    request = urllib.request.Request(
        url, headers={"Accept": "application/vnd.github+json",
                      "User-Agent": f"poor-mans-tablet/{installed_version()}"})
    try:
        with opener(request, timeout=timeout) as response:
            return response.read(MAX_ARCHIVE_BYTES)
    except urllib.error.HTTPError as error:
        raise UpdateError(f"GitHub respondeu HTTP {error.code}.") from error
    except (urllib.error.URLError, OSError) as error:
        raise UpdateError(f"sem conexão com o GitHub ({error}).") from error


def check_releases(opener=urllib.request.urlopen, current=None, api=RELEASES_API):
    """Return what the newest published release is compared to this copy."""
    current = installed_version() if current is None else current
    payload = _get(api, CHECK_TIMEOUT, opener)
    try:
        releases = json.loads(payload[:MAX_JSON_BYTES])
    except (ValueError, TypeError) as error:
        raise UpdateError("resposta de releases inválida.") from error

    latest_tag, latest_key, latest_entry = None, None, None
    for entry in releases:
        if entry.get("draft") or entry.get("prerelease"):
            continue
        tag = entry.get("tag_name", "")
        key = version_key(tag)
        if key is not None and (latest_key is None or key > latest_key):
            latest_tag, latest_key, latest_entry = tag, key, entry
    if latest_entry is None:
        raise UpdateError("nenhuma release publicada ainda.")

    asset_name = ASSET_TEMPLATE.format(tag=latest_tag)
    asset = next((item for item in latest_entry.get("assets", [])
                  if item.get("name") == asset_name), None)
    digest = (asset or {}).get("digest", "")
    if not digest.startswith("sha256:"):
        digest = ""

    current_key = version_key(current)
    available = current_key is None or latest_key > current_key
    return {
        "current": current,
        "latest": latest_tag,
        "available": available,
        "installed": is_installed(),
        "installable": bool(available and is_installed() and asset and digest),
        "url": latest_entry.get("html_url", RELEASES_URL),
        "asset_name": asset_name,
        "asset_url": (asset or {}).get("browser_download_url", ""),
        "digest": digest,
    }


def _safe_extract(archive, destination):
    destination = destination.resolve()
    for member in archive.getmembers():
        target = (destination / member.name).resolve()
        if target != destination and destination not in target.parents:
            raise UpdateError("o pacote contém um caminho inválido.")
        if member.issym() or member.islnk():
            raise UpdateError("o pacote contém links simbólicos.")
    archive.extractall(destination)


def download_and_install(info, opener=urllib.request.urlopen):
    """Download the release named by `check_releases()` and run its installer."""
    if not info.get("installable"):
        raise UpdateError("esta cópia não pode ser atualizada por aqui; "
                          f"veja {info.get('url', RELEASES_URL)}")
    payload = _get(info["asset_url"], DOWNLOAD_TIMEOUT, opener)
    algorithm, expected = info["digest"].split(":", 1)
    if hashlib.new(algorithm, payload).hexdigest() != expected:
        raise UpdateError("o download não confere com o checksum da release.")
    with tempfile.TemporaryDirectory(prefix="pmt-update-") as temporary:
        with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as archive:
            _safe_extract(archive, Path(temporary))
        roots = [path for path in Path(temporary).iterdir() if path.is_dir()]
        if len(roots) != 1 or not (roots[0] / "scripts" / "install.sh").is_file():
            raise UpdateError("o pacote da release não tem o instalador esperado.")
        result = subprocess.run(
            ["bash", str(roots[0] / "scripts" / "install.sh")],
            capture_output=True, text=True)
    if result.returncode:
        detail = (result.stderr or result.stdout).strip().splitlines()
        raise UpdateError(detail[-1] if detail else "o instalador falhou.")
    return info["latest"]
