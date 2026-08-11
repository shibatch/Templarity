#!/usr/bin/env python3
"""Focused closed-boundary checks for T4.3 candidate bundles."""

from __future__ import annotations

import argparse
import gzip
import io
import json
from pathlib import Path
import shutil
import stat
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/t4_3"))
import package_bundles as packages  # type: ignore[import-not-found]


def expect_rejection(operation) -> None:
    try:
        operation()
    except (packages.PackageError, KeyError, ValueError, json.JSONDecodeError, tarfile.TarError):
        return
    raise AssertionError("invalid bundle accepted")


def write_tar(path: Path, entries: list[tuple[str, bytes, int, str]]) -> None:
    with path.open("wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w") as archive:
                for name, data, mode, kind in entries:
                    member = tarfile.TarInfo(name); member.mode = mode; member.mtime = 0
                    if kind == "file":
                        member.size = len(data); archive.addfile(member, io.BytesIO(data))
                    else:
                        member.type = tarfile.DIRTYPE; archive.addfile(member)


def archive_entries(path: Path) -> list[tuple[str, bytes, int, str]]:
    result = []
    with tarfile.open(path, "r:gz") as archive:
        for member in archive.getmembers():
            stream = archive.extractfile(member)
            result.append((member.name, stream.read() if stream else b"", member.mode, "file" if member.isfile() else "other"))
    return result


def replace(entries, suffix: str, transform):
    return [(name, transform(data) if name.endswith(suffix) else data, mode, kind) for name, data, mode, kind in entries]


def negatives(source: Path, scratch: Path) -> int:
    entries = archive_entries(source)
    root = entries[0][0].split("/", 1)[0]
    manifest_entry = next(item for item in entries if item[0].endswith("/bundle-manifest.json"))
    manifest = json.loads(manifest_entry[1]); victim = manifest["members"][0]["path"]
    cases = []
    cases.append([item for item in entries if item[0] != f"{root}/{victim}"])
    cases.append(entries + [(f"{root}/unexpected", b"x", 0o644, "file")])
    cases.append(replace(entries, "/" + victim, lambda data: data + b"x"))
    license_path = next(item["bundle_path"] for item in json.loads(next(x[1] for x in entries if x[0].endswith("/third-party-components.json")))["components"][0]["license_files"])
    cases.append([item for item in entries if item[0] != f"{root}/{license_path}"])
    cases.append(replace(entries, "/sbom.spdx.json", lambda _data: b'{"spdxVersion":"SPDX-2.3","dataLicense":"CC0-1.0","packages":[]}\n'))
    cases.append(entries + [entries[0]])
    cases.append(entries + [(f"{root}/directory", b"", 0o755, "directory")])
    for index, case in enumerate(cases):
        target = scratch / f"invalid-{index}.tar.gz"; write_tar(target, case)
        expect_rejection(lambda target=target: packages.verify_archive(target))
    return len(cases)


def wheel_negative(scratch: Path) -> int:
    source = next((ROOT.parent / "tmp/templarity-t4.3/acquisition/development-wheels").glob("*.whl"), None)
    if source is None:
        return 0
    wheelhouse = scratch / "wheels"; wheelhouse.mkdir(); shutil.copy2(source, wheelhouse / source.name)
    name = packages.normalize_name(packages.wheel_metadata(source)[0])
    expect_rejection(lambda: packages.verify_wheelhouse(wheelhouse, {name: "0" * 64}))
    expect_rejection(lambda: packages.verify_wheelhouse(wheelhouse, {"not-present": packages.sha256_file(source)}))
    return 2


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", required=True, type=Path)
    parser.add_argument("--development", required=True, type=Path)
    args = parser.parse_args()
    parent = Path.home() / "tmp"; parent.mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix="templarity-t4.3-package-tests-", dir=parent))
    try:
        positives = [packages.verify_archive(args.worker), packages.verify_archive(args.development)]
        negative_count = negatives(args.worker, scratch) + wheel_negative(scratch)
    finally:
        shutil.rmtree(scratch)
    print(json.dumps({"schema": "templarity.t4.3-package-qualification.v1", "positive_bundles": len(positives), "negative_cases": negative_count, "result": "pass"}, sort_keys=True))


if __name__ == "__main__":
    main()
