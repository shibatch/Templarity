#!/usr/bin/env python3
"""Focused closed-boundary checks for T4.3 candidate bundles."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/t4_3"))
import package_bundles as packages  # type: ignore[import-not-found]
import qualify_development_bundle as qualifier  # type: ignore[import-not-found]


def expect_rejection(operation) -> None:
    try:
        operation()
    except (packages.PackageError, KeyError, ValueError, json.JSONDecodeError, tarfile.TarError):
        return
    raise AssertionError("invalid bundle accepted")


def write_tar(path: Path, entries: list[tuple[str, bytes, int, str]]) -> None:
    with path.open("xb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w") as archive:
                for name, data, mode, kind in entries:
                    member = tarfile.TarInfo(name)
                    member.mode = mode
                    member.mtime = 0
                    if kind == "file":
                        member.size = len(data)
                        archive.addfile(member, io.BytesIO(data))
                    else:
                        member.type = tarfile.DIRTYPE
                        archive.addfile(member)


def archive_entries(path: Path) -> list[tuple[str, bytes, int, str]]:
    result = []
    with tarfile.open(path, "r:gz") as archive:
        for member in archive.getmembers():
            stream = archive.extractfile(member)
            result.append((
                member.name, stream.read() if stream else b"", member.mode,
                "file" if member.isfile() else "other",
            ))
    return result


def replace(entries, suffix: str, transform):
    return [
        (name, transform(data) if name.endswith(suffix) else data, mode, kind)
        for name, data, mode, kind in entries
    ]


def reclose(entries: list[tuple[str, bytes, int, str]]) -> list[tuple[str, bytes, int, str]]:
    roots = {PurePosixPath(name).parts[0] for name, *_ in entries}
    if len(roots) != 1:
        raise AssertionError("test archive has ambiguous root")
    root = next(iter(roots))
    payloads = {
        PurePosixPath(name).relative_to(root).as_posix(): (data, mode, kind)
        for name, data, mode, kind in entries
    }
    manifest = json.loads(payloads[packages.MANIFEST][0])
    manifest["members"] = [
        {
            "path": relative, "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(), "mode": f"{mode:04o}",
        }
        for relative, (data, mode, kind) in sorted(payloads.items())
        if relative not in {packages.MANIFEST, packages.PROVENANCE} and kind == "file"
    ]
    manifest_bytes = packages.canonical_json(manifest)
    provenance = json.loads(payloads[packages.PROVENANCE][0])
    provenance["manifest_sha256"] = hashlib.sha256(manifest_bytes).hexdigest()
    payloads[packages.MANIFEST] = (manifest_bytes, payloads[packages.MANIFEST][1], "file")
    payloads[packages.PROVENANCE] = (
        packages.canonical_json(provenance), payloads[packages.PROVENANCE][1], "file",
    )
    return [
        (f"{root}/{relative}", data, mode, kind)
        for relative, (data, mode, kind) in sorted(payloads.items())
    ]


def write_invalid(
    scratch: Path, name: str, entries: list[tuple[str, bytes, int, str]]
) -> None:
    target = scratch / f"invalid-{name}.tar.gz"
    write_tar(target, entries)
    expect_rejection(lambda: packages.verify_archive(target))


def write_pair_mismatch(
    worker: Path, scratch: Path, name: str,
    development_entries: list[tuple[str, bytes, int, str]],
) -> None:
    target = scratch / f"invalid-{name}.tar.gz"
    write_tar(target, development_entries)
    packages.verify_archive(target)
    expect_rejection(lambda: packages.verify_archive_pair(worker, target))


def archive_inventory_negative(entries, scratch: Path) -> None:
    victim = next(name for name, *_ in entries if name.endswith("/README.md"))
    write_invalid(scratch, "inventory-missing", [item for item in entries if item[0] != victim])
    write_invalid(scratch, "inventory-extra", entries + [(victim + ".extra", b"x", 0o644, "file")])


def member_identity_negative(entries, scratch: Path) -> None:
    write_invalid(scratch, "member-identity", replace(entries, "/README.md", lambda data: data + b"x"))


def required_notice_negative(entries, scratch: Path) -> None:
    changed = [item for item in entries if not item[0].endswith("/NOTICE.txt")]
    write_invalid(scratch, "required-notice", reclose(changed))


def archive_type_negative(entries, scratch: Path) -> None:
    write_invalid(scratch, "duplicate", entries + [entries[0]])
    root = PurePosixPath(entries[0][0]).parts[0]
    write_invalid(scratch, "nonregular", entries + [(f"{root}/directory", b"", 0o755, "other")])


def mutate_json(entries, suffix: str, mutator) -> list[tuple[str, bytes, int, str]]:
    def transform(data: bytes) -> bytes:
        value = json.loads(data)
        mutator(value)
        return packages.canonical_json(value)
    return reclose(replace(entries, suffix, transform))


def ledger_negative(entries, scratch: Path) -> None:
    def remove_component(value) -> None:
        del value["components"][0]
    write_invalid(scratch, "ledger-component", mutate_json(entries, "/third-party-components.json", remove_component))


def sbom_negative(entries, scratch: Path) -> None:
    def mutate_checksum(value) -> None:
        package = next(item for item in value["packages"] if item.get("checksums") and item.get("externalRefs"))
        package["checksums"][0]["checksumValue"] = "0" * 64
    write_invalid(scratch, "sbom-checksum", mutate_json(entries, "/sbom.spdx.json", mutate_checksum))

    def mutate_license(value) -> None:
        package = next(
            item for item in value["packages"]
            if item.get("externalRefs")
            and not item["externalRefs"][0]["referenceLocator"].startswith("pkg:pypi/templarity-worker@")
        )
        package["licenseDeclared"] = "NOASSERTION"
        package["licenseConcluded"] = "NOASSERTION"
    write_invalid(scratch, "sbom-license", mutate_json(entries, "/sbom.spdx.json", mutate_license))

    worker_locator = "pkg:pypi/templarity-worker@0.1.0"
    def worker_package(value):
        return next(
            item for item in value["packages"]
            if any(ref.get("referenceLocator") == worker_locator for ref in item.get("externalRefs", []))
        )
    mutations = {
        "worker-name": lambda item: item.__setitem__("name", "substituted-worker"),
        "worker-purl-version": lambda item: item["externalRefs"][0].__setitem__(
            "referenceLocator", "pkg:pypi/templarity-worker@9.9.9"
        ),
        "worker-license": lambda item: (
            item.__setitem__("licenseDeclared", "GPL-3.0-only"),
            item.__setitem__("licenseConcluded", "GPL-3.0-only"),
        ),
        "worker-copyright": lambda item: item.__setitem__("copyrightText", "NOASSERTION"),
        "worker-attribution": lambda item: item.__setitem__("attributionTexts", []),
    }
    for name, mutation in mutations.items():
        def mutate_worker(value, mutation=mutation) -> None:
            mutation(worker_package(value))
        write_invalid(scratch, name, mutate_json(entries, "/sbom.spdx.json", mutate_worker))


def external_sbom_negative(worker: Path, entries, scratch: Path) -> None:
    replacement = {
        "schema": "templarity.t4.3-worker-bundle-dependency.v1",
        "name": "templarity-worker-substituted.tar.gz", "bytes": 1,
        "sha256": "1" * 64, "required": True, "bundled": False,
        "sbom_document_namespace": "https://templarity.invalid/spdx/substituted-worker",
        "sbom_bytes": 2, "sbom_sha256": "2" * 64,
    }
    changed = []
    for name, data, mode, kind in entries:
        if name.endswith("/worker-bundle-dependency.json"):
            data = packages.canonical_json(replacement)
        elif name.endswith("/provenance.json"):
            value = json.loads(data)
            value["worker_bundle_dependency"] = {
                key: value for key, value in replacement.items() if key != "schema"
            }
            data = packages.canonical_json(value)
        elif name.endswith("/sbom.spdx.json"):
            value = json.loads(data)
            reference = value["externalDocumentRefs"][0]
            reference["spdxDocument"] = replacement["sbom_document_namespace"]
            reference["checksum"]["checksumValue"] = replacement["sbom_sha256"]
            data = packages.canonical_json(value)
        changed.append((name, data, mode, kind))
    write_pair_mismatch(worker, scratch, "synchronized-worker-substitution", reclose(changed))


def wheel_negative(development_entries, scratch: Path) -> None:
    wheel_entry = next(item for item in development_entries if "/wheels/" in item[0] and item[0].endswith(".whl"))
    source = scratch / PurePosixPath(wheel_entry[0]).name
    with source.open("xb") as stream:
        stream.write(wheel_entry[1])
    wheelhouse = scratch / "wheels"
    wheelhouse.mkdir()
    shutil.copy2(source, wheelhouse / source.name)
    name = packages.normalize_name(packages.wheel_metadata(source)[0])
    expect_rejection(lambda: packages.verify_wheelhouse(wheelhouse, {name: "0" * 64}))
    expect_rejection(lambda: packages.verify_wheelhouse(wheelhouse, {"not-present": packages.sha256_file(source)}))


def baseline_mutation_negative(development_entries, scratch: Path) -> None:
    bundle = scratch / "development"
    tree = bundle / "tree"
    evidence = bundle / "package-git-evidence.json"
    for name, data, mode, kind in development_entries:
        parts = PurePosixPath(name).parts
        relative = PurePosixPath(*parts[1:])
        if kind != "file" or (relative != PurePosixPath("package-git-evidence.json") and not str(relative).startswith("tree/")):
            continue
        target = bundle / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(data)
        target.chmod(mode)
    shim_dir = scratch / "shim"
    shim_dir.mkdir()
    shim = qualifier.write_git_shim(shim_dir, evidence)
    selected = "contracts/t0.2/bounds.json"
    environment = {
        **os.environ, "TEMPLARITY_PACKAGE_GIT_EVIDENCE": str(evidence),
        "TEMPLARITY_PACKAGE_TREE": str(tree),
    }
    command = [str(shim), "diff", "--quiet", "origin/main", "--", selected]
    if subprocess.run(command, env=environment, check=False).returncode != 0:
        raise AssertionError("authenticated package baseline rejected before mutation")
    with (tree / selected).open("ab") as stream:
        stream.write(b"x")
    if subprocess.run(command, env=environment, check=False).returncode != 1:
        raise AssertionError("one-byte frozen baseline mutation was not rejected")


def negatives(worker: Path, development: Path, scratch: Path) -> int:
    worker_entries = archive_entries(worker)
    development_entries = archive_entries(development)
    categories = (
        lambda: archive_inventory_negative(worker_entries, scratch),
        lambda: member_identity_negative(worker_entries, scratch),
        lambda: required_notice_negative(worker_entries, scratch),
        lambda: wheel_negative(development_entries, scratch),
        lambda: ledger_negative(development_entries, scratch),
        lambda: sbom_negative(worker_entries, scratch),
        lambda: archive_type_negative(worker_entries, scratch),
        lambda: external_sbom_negative(worker, development_entries, scratch),
        lambda: baseline_mutation_negative(development_entries, scratch),
    )
    for category in categories:
        category()
    if len(categories) != 9:
        raise AssertionError("T4.3 negative category inventory must remain exactly 9")
    return len(categories)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", required=True, type=Path)
    parser.add_argument("--development", required=True, type=Path)
    args = parser.parse_args()
    parent = Path.home() / "tmp"
    parent.mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix="templarity-t4.3-package-tests-", dir=parent))
    try:
        packages.verify_archive_pair(args.worker, args.development)
        positives = 2
        negative_count = negatives(args.worker, args.development, scratch)
        if negative_count != 9:
            raise AssertionError(f"expected exactly 9 negative categories, got {negative_count}")
    finally:
        shutil.rmtree(scratch)
    print(json.dumps({
        "schema": "templarity.t4.3-package-qualification.v1",
        "positive_bundles": positives, "negative_cases": negative_count, "result": "pass",
    }, sort_keys=True))


if __name__ == "__main__":
    main()
