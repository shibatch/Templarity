#!/usr/bin/env python3
"""Focused Linux x86_64 stable-native-package and ABI checks for T4.4."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import tarfile


SYMBOLS = {
    "templarity_error_get_info",
    "templarity_error_release",
    "templarity_fallback_requirements_get_info",
    "templarity_fallback_requirements_release",
    "templarity_fallback_snapshot_get_info",
    "templarity_fallback_snapshot_get_requirements",
    "templarity_fallback_snapshot_release",
    "templarity_renderer_close",
    "templarity_renderer_create",
    "templarity_renderer_create_requirements",
    "templarity_renderer_get_fallback_info",
    "templarity_renderer_probe_fallback",
    "templarity_renderer_release",
    "templarity_renderer_render",
    "templarity_render_result_get_info",
    "templarity_render_result_release",
}

COMMON_FILES = {
    "include/templarity/templarity.h",
    "lib/cmake/Templarity/TemplarityConfig.cmake",
    "lib/cmake/Templarity/TemplarityConfigVersion.cmake",
    "lib/cmake/Templarity/TemplarityTargets-release.cmake",
    "lib/cmake/Templarity/TemplarityTargets.cmake",
    "share/licenses/Templarity/COPYRIGHT.txt",
    "share/licenses/Templarity/LICENSE_1_0.txt",
}
STATIC_FILES = COMMON_FILES | {"lib/libtemplarity.a"}
SHARED_FILES = COMMON_FILES | {
    "lib/libtemplarity.so",
    "lib/libtemplarity.so.1",
    "lib/libtemplarity.so.1.0.0",
}
SHARED_LINKS = {
    "lib/libtemplarity.so": "libtemplarity.so.1",
    "lib/libtemplarity.so.1": "libtemplarity.so.1.0.0",
}


class VerificationError(RuntimeError):
    pass


def run(command: list[str]) -> str:
    result = subprocess.run(command, check=False, text=True, capture_output=True)
    if result.returncode:
        raise VerificationError(
            f"command failed ({result.returncode}): {' '.join(command)}\n{result.stderr}"
        )
    return result.stdout


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verify_shared(library: Path) -> dict[str, object]:
    output = run(["nm", "-D", "--defined-only", "--format=posix", str(library)])
    exported = {line.split()[0].split("@@", 1)[0] for line in output.splitlines() if line.strip()}
    if exported != SYMBOLS:
        raise VerificationError(
            f"shared export mismatch: missing={sorted(SYMBOLS - exported)}, "
            f"extra={sorted(exported - SYMBOLS)}"
        )
    dynamic = run(["readelf", "-d", str(library)])
    if "(SONAME)" not in dynamic or "[libtemplarity.so.1]" not in dynamic:
        raise VerificationError("shared object lacks SONAME libtemplarity.so.1")
    if "(RPATH)" in dynamic or "(RUNPATH)" in dynamic:
        raise VerificationError("shared object contains RPATH or RUNPATH")
    needed = [
        line.split("[", 1)[1].split("]", 1)[0]
        for line in dynamic.splitlines()
        if "(NEEDED)" in line
    ]
    if any("python" in value.lower() for value in needed):
        raise VerificationError("shared object depends on libpython")
    return {
        "exports": len(exported),
        "soname": "libtemplarity.so.1",
        "needed": needed,
        "rpath": False,
        "runpath": False,
    }


def verify_metadata(prefix: Path, forbidden: list[str]) -> None:
    directory = prefix / "lib/cmake/Templarity"
    for path in sorted(directory.glob("*.cmake")):
        text = path.read_text(encoding="utf-8")
        for value in forbidden:
            if value and value in text:
                raise VerificationError(f"installed metadata retains {value!r}: {path.name}")


def tree_files(prefix: Path) -> set[str]:
    result = set()
    for directory, names, files in os.walk(prefix, followlinks=False):
        root = Path(directory)
        for name in names:
            path = root / name
            if path.is_symlink():
                result.add(path.relative_to(prefix).as_posix())
        for name in files:
            result.add((root / name).relative_to(prefix).as_posix())
    return result


def verify_tree(prefix: Path, shared: bool, forbidden: list[str]) -> dict[str, object]:
    expected = SHARED_FILES if shared else STATIC_FILES
    actual = tree_files(prefix)
    if actual != expected:
        raise VerificationError(
            f"install inventory mismatch: missing={sorted(expected - actual)}, "
            f"extra={sorted(actual - expected)}"
        )
    for relative, target in SHARED_LINKS.items():
        path = prefix / relative
        if shared:
            if not path.is_symlink() or os.readlink(path) != target:
                raise VerificationError(f"shared symlink mismatch: {relative}")
        elif path.exists() or path.is_symlink():
            raise VerificationError(f"shared symlink present in static tree: {relative}")
    verify_metadata(prefix, forbidden)
    return {"linkage": "shared" if shared else "static", "members": len(actual)}


def archive_members(archive_path: Path) -> tuple[str, dict[str, tarfile.TarInfo], tarfile.TarFile]:
    archive = tarfile.open(archive_path, "r:gz")
    members = archive.getmembers()
    roots = {PurePosixPath(item.name).parts[0] for item in members if item.name}
    if len(roots) != 1:
        archive.close()
        raise VerificationError("archive does not have exactly one top-level directory")
    root = next(iter(roots))
    files = {}
    for member in members:
        relative = PurePosixPath(member.name).relative_to(root).as_posix()
        if relative == ".":
            continue
        if member.isfile() or member.issym():
            if relative in files:
                archive.close()
                raise VerificationError(f"duplicate archive member: {relative}")
            files[relative] = member
        elif not member.isdir():
            archive.close()
            raise VerificationError(f"unexpected archive member type: {relative}")
    return root, files, archive


def verify_archive(
    archive_path: Path, shared: bool, license_path: Path, copyright_path: Path
) -> dict[str, object]:
    expected = SHARED_FILES if shared else STATIC_FILES
    root, files, archive = archive_members(archive_path)
    try:
        if set(files) != expected:
            raise VerificationError(
                f"archive inventory mismatch: missing={sorted(expected - set(files))}, "
                f"extra={sorted(set(files) - expected)}"
            )
        for relative, target in SHARED_LINKS.items():
            if shared:
                member = files[relative]
                if not member.issym() or member.linkname != target:
                    raise VerificationError(f"archive symlink mismatch: {relative}")
        expected_bytes = {
            "share/licenses/Templarity/LICENSE_1_0.txt": license_path.read_bytes(),
            "share/licenses/Templarity/COPYRIGHT.txt": copyright_path.read_bytes(),
        }
        for relative, data in expected_bytes.items():
            stream = archive.extractfile(files[relative])
            if stream is None or stream.read() != data:
                raise VerificationError(f"archive license bytes mismatch: {relative}")
    finally:
        archive.close()
    data = archive_path.read_bytes()
    return {
        "linkage": "shared" if shared else "static",
        "root": root,
        "members": len(files),
        "bytes": len(data),
        "sha256": sha256(data),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command", required=True)
    shared_parser = subparsers.add_parser("shared")
    shared_parser.add_argument("--library", required=True, type=Path)
    tree_parser = subparsers.add_parser("tree")
    tree_parser.add_argument("--prefix", required=True, type=Path)
    tree_parser.add_argument("--shared", action="store_true")
    tree_parser.add_argument("--forbid", action="append", default=[])
    archive_parser = subparsers.add_parser("archive")
    archive_parser.add_argument("--archive", required=True, type=Path)
    archive_parser.add_argument("--shared", action="store_true")
    archive_parser.add_argument("--license", required=True, type=Path)
    archive_parser.add_argument("--copyright", required=True, type=Path)
    args = parser.parse_args()

    if args.command == "shared":
        result = verify_shared(args.library)
    elif args.command == "tree":
        result = verify_tree(args.prefix, args.shared, args.forbid)
    else:
        result = verify_archive(
            args.archive, args.shared, args.license, args.copyright
        )
    print(json.dumps({"schema": "templarity.t4.4-qualification.v1", **result}, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (OSError, VerificationError, tarfile.TarError) as error:
        raise SystemExit(f"qualification failed: {error}")
