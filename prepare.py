import hashlib
import io
import json
from pathlib import Path
import re
import sys
import tarfile
from subprocess import check_output
import tomllib
from concurrent.futures import ThreadPoolExecutor


def fetch(url, digest):
    data = check_output(["curl", "-fsSL", "--proto", "=https", "--max-time", "120", "--retry", "3", url])
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Checksum mismatch: {url}")
    return data


def install(piece, folder):
    url = "https://dl.earendil.com/pi-roam/stable/files/" + piece["file"]
    data = fetch(url, piece["sha256"])
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        archive.extractall(folder, filter="data")


def crate_notices(package):
    name = package["name"]
    stem = f"{name}-{package['version']}"
    url = f"https://static.crates.io/crates/{name}/{stem}.crate"
    data = fetch(url, package["checksum"])
    folder = notices / "crates" / stem
    folder.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        meta = tomllib.loads(archive.extractfile(f"{stem}/Cargo.toml").read().decode())
        license_id = meta["package"].get("license", "see included files")
        for item in archive:
            if item.isfile() and re.match(r"(?i)(licen[sc]e|copying|copyright|notice|unlicense)", Path(item.name).name):
                archive.extract(item, folder, filter="data")
    if "MPL" in license_id or not any(folder.iterdir()):
        (folder / f"{stem}.crate").write_bytes(data)
    return f"{stem}\t{license_id}\t{url}"


def collect_notices():
    notices.mkdir(parents=True)
    raw = "https://raw.githubusercontent.com/"
    checks = json.loads(Path("notices.json").read_text())
    for path, digest in checks["pi"].items():
        url = f"{raw}earendil-works/pi/{manifest['sha']}/{path}"
        (notices / Path(path).name).write_bytes(fetch(url, digest))
    for name, (path, digest) in checks["npm"].items():
        (notices / f"{name}.LICENSE").write_bytes(fetch(raw + path, digest))
    lock = tomllib.loads((notices / "Cargo.lock").read_text())
    crates = [p for p in lock["package"] if p["name"] != "pi-env"]
    with ThreadPoolExecutor(max_workers=6) as pool:
        rows = list(pool.map(crate_notices, crates))
    (notices / "crates.tsv").write_text("\n".join(rows) + "\n")


if __name__ == "__main__":
    manifest = json.loads(Path("stable.json").read_text())
    pieces = manifest["pieces"]
    build = Path(sys.argv[1])
    notices = build / "notices"
    build.mkdir(exist_ok=False)
    install(pieces["pi-roam"], build)
    for platform, piece in pieces["node"].items():
        if platform.startswith("linux-"):
            install(piece, build / platform.replace("linux-x64", "linux-amd64"))
    for piece in pieces["piEnv"].values():
        install(piece, build / "pi-env")
    collect_notices()
