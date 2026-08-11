#!/usr/bin/env python3
"""Offline deterministic assembly and verification for T4.3 candidate bundles."""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from email.parser import BytesParser
from pathlib import Path, PurePosixPath
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
INPUTS_PATH = ROOT / "packaging/t4.3/package-inputs.json"
MANIFEST = "bundle-manifest.json"
PROVENANCE = "provenance.json"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
WHEEL_RE = re.compile(r"^([A-Za-z0-9_.]+)-([A-Za-z0-9_.!+]+)-.+\.whl$")
TEMPLARITY_COPYRIGHT = "Copyright (c) 2026 Naoki Shibata and Templarity contributors"
FROZEN_BASELINE_COMMITS = (
    "c039da48eeee04293f906b1ead55add8c56060fb",
    "2cd67ab91cd1e783a9ae1ee64d9250c07fb42c0a",
    "e6536de9cbadeaf918c0198e7add6f90418a8437",
    "d184ad22179ca7aba379d5a36995443dcf7a9c63",
)


class PackageError(RuntimeError):
    pass


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def canonical_json(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2).encode("utf-8") + b"\n"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalize_name(value: str) -> str:
    return re.sub(r"[-_.]+", "-", value).lower()


def safe_member(value: str) -> PurePosixPath:
    path = PurePosixPath(value)
    if path.is_absolute() or not path.parts or any(part in ("", ".", "..") for part in path.parts):
        raise PackageError(f"non-canonical archive path: {value}")
    if str(path) != value:
        raise PackageError(f"non-canonical archive path: {value}")
    return path


def copy_regular(source: Path, target: Path, mode: int = 0o644) -> None:
    info = source.lstat()
    if not stat.S_ISREG(info.st_mode):
        raise PackageError(f"input is not a regular file: {source}")
    target.parent.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as src, target.open("xb") as dst:
        shutil.copyfileobj(src, dst, 1024 * 1024)
    target.chmod(mode)


def write_new(path: Path, data: bytes, mode: int = 0o644) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)
    path.chmod(mode)


def artifact(path: Path, relative: str | None = None) -> dict[str, Any]:
    return {
        "path": relative if relative is not None else path.name,
        "bytes": path.stat().st_size,
        "sha256": sha256_file(path),
    }


def wheel_metadata(path: Path) -> tuple[str, str, list[str], list[str]]:
    if not WHEEL_RE.fullmatch(path.name):
        raise PackageError(f"invalid wheel filename: {path.name}")
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise PackageError(f"duplicate wheel member: {path.name}")
        metadata_names = [name for name in names if name.endswith(".dist-info/METADATA")]
        record_names = [name for name in names if name.endswith(".dist-info/RECORD")]
        if len(metadata_names) != 1 or len(record_names) != 1:
            raise PackageError(f"wheel METADATA/RECORD missing or ambiguous: {path.name}")
        metadata = BytesParser().parsebytes(archive.read(metadata_names[0]))
        name = metadata["Name"]
        version = metadata["Version"]
        if not name or not version:
            raise PackageError(f"wheel identity metadata missing: {path.name}")
        license_members = sorted(
            item for item in names if ".dist-info/licenses/" in item and not item.endswith("/")
        )
        record = list(csv.reader(io.StringIO(archive.read(record_names[0]).decode("utf-8"))))
        recorded = {row[0] for row in record}
        file_names = {name for name in names if not name.endswith("/")}
        if file_names != recorded:
            raise PackageError(f"wheel RECORD inventory mismatch: {path.name}")
        return name, version, license_members, names


def wheel_notice_members(path: Path) -> list[str]:
    with zipfile.ZipFile(path) as archive:
        return sorted(
            name for name in archive.namelist()
            if not name.endswith("/") and PurePosixPath(name).name.upper() in {"NOTICE", "NOTICE.TXT", "NOTICE.MD"}
        )


def parse_locked_requirements(path: Path) -> dict[str, str]:
    return parse_locked_text(path.read_text(encoding="utf-8"), str(path))


def parse_locked_text(text: str, source: str) -> dict[str, str]:
    result: dict[str, str] = {}
    normalized = text.replace("\\\n", " ")
    pattern = r"([A-Za-z0-9_.-]+)==([^ \\]+) +--hash=sha256:([0-9a-f]{64})"
    for line in normalized.splitlines():
        match = re.fullmatch(pattern, line.strip())
        if match is None:
            continue
        name, _version, digest = match.groups()
        result[normalize_name(name)] = digest
    if not result:
        raise PackageError(f"no hash-locked requirements: {source}")
    return result


def verify_wheelhouse(directory: Path, locks: dict[str, str]) -> list[dict[str, Any]]:
    wheels = sorted(directory.glob("*.whl"))
    if any(item.is_symlink() or not item.is_file() for item in directory.iterdir()):
        raise PackageError(f"non-regular wheelhouse entry: {directory}")
    records = []
    seen: set[str] = set()
    for wheel in wheels:
        name, version, licenses, _ = wheel_metadata(wheel)
        normalized = normalize_name(name)
        if normalized in seen or normalized not in locks:
            raise PackageError(f"unexpected or duplicate wheel: {wheel.name}")
        seen.add(normalized)
        digest = sha256_file(wheel)
        if digest != locks[normalized]:
            raise PackageError(f"wheel hash mismatch: {wheel.name}")
        records.append({
            **artifact(wheel), "name": name, "normalized_name": normalized,
            "version": version, "license_members": licenses,
            "notice_members": wheel_notice_members(wheel),
        })
    if seen != set(locks):
        raise PackageError(f"lock/wheelhouse mismatch: missing {sorted(set(locks) - seen)}")
    return records


def extract_license(
    wheel: Path, member: str, target: Path, project: str, expression: str
) -> dict[str, Any]:
    with zipfile.ZipFile(wheel) as archive:
        data = archive.read(member)
    relative = f"licenses/{project}/{PurePosixPath(member).name}"
    candidate = target / relative
    if candidate.exists():
        relative = f"licenses/{project}/{hashlib.sha256(member.encode()).hexdigest()[:12]}-{PurePosixPath(member).name}"
        candidate = target / relative
    write_new(candidate, data)
    return {"source_member": member, "bundle_path": relative, "sha256": hashlib.sha256(data).hexdigest(), "license": expression}


def extract_sdist_license(
    source_dir: Path, spec: dict[str, str], target: Path, project: str, expression: str
) -> dict[str, Any]:
    archive_path = source_dir / spec["filename"]
    if sha256_file(archive_path) != spec["sha256"]:
        raise PackageError(f"supplemental source hash mismatch: {archive_path.name}")
    with tarfile.open(archive_path, "r:gz") as archive:
        members = {member.name: member for member in archive.getmembers()}
        member = members.get(spec["member"])
        if member is None or not member.isfile():
            raise PackageError(f"supplemental license missing: {project}")
        stream = archive.extractfile(member)
        if stream is None:
            raise PackageError(f"supplemental license unreadable: {project}")
        data = stream.read()
    relative = f"licenses/{project}/LICENSE-from-{spec['filename']}"
    write_new(target / relative, data)
    return {
        "source_member": spec["member"], "source_artifact": spec["filename"],
        "source_artifact_sha256": spec["sha256"], "source_url": spec["url"],
        "bundle_path": relative, "sha256": hashlib.sha256(data).hexdigest(), "license": expression,
    }


def license_components(
    records: list[dict[str, Any]], wheel_dir: Path, source_dir: Path, target: Path, inputs: dict[str, Any]
) -> list[dict[str, Any]]:
    result = []
    expressions = inputs["license_expressions"]
    supplements = inputs["supplemental_license_sources"]
    for record in records:
        project = record["normalized_name"]
        expression = expressions.get(project)
        if expression is None:
            raise PackageError(f"license expression missing: {project}")
        if record["notice_members"]:
            raise PackageError(f"unhandled upstream NOTICE member: {project}")
        licenses = [extract_license(wheel_dir / record["path"], member, target, project, expression) for member in record["license_members"]]
        if not licenses:
            spec = supplements.get(project)
            if spec is None:
                raise PackageError(f"license file missing: {project}")
            licenses = [extract_sdist_license(source_dir, spec, target, project, expression)]
        result.append({
            "name": record["name"], "normalized_name": project, "version": record["version"],
            "artifact": {key: record[key] for key in ("path", "bytes", "sha256")},
            "source_url": f"https://pypi.org/project/{project}/{record['version']}/",
            "license_expression": expression, "license_files": licenses,
            "upstream_notice": {"present_in_exact_wheel": False, "bundle_path": None},
        })
    return result


def git_identity(root: Path = ROOT) -> tuple[str, str]:
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    tree = subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"], cwd=root, text=True).strip()
    return commit, tree


def require_clean_git(root: Path, label: str) -> tuple[str, str]:
    status = subprocess.check_output(
        ["git", "status", "--porcelain=v1", "--untracked-files=all"], cwd=root, text=True
    )
    if status:
        raise PackageError(f"{label} worktree is not clean")
    return git_identity(root)


def git_blob_inventory(commit: str) -> list[dict[str, Any]]:
    raw = subprocess.check_output(["git", "ls-tree", "-r", "-l", "-z", commit], cwd=ROOT)
    result = []
    for record in raw.split(b"\0"):
        if not record:
            continue
        header, encoded_path = record.split(b"\t", 1)
        _mode, object_type, object_id, encoded_size = header.split(b" ", 3)
        if object_type != b"blob":
            continue
        data = subprocess.check_output(["git", "cat-file", "blob", object_id.decode("ascii")], cwd=ROOT)
        size = int(encoded_size)
        if len(data) != size:
            raise PackageError(f"Git blob size mismatch at {commit}:{encoded_path!r}")
        result.append({
            "path": encoded_path.decode("utf-8"), "bytes": size,
            "sha256": hashlib.sha256(data).hexdigest(), "git_blob": object_id.decode("ascii"),
        })
    return sorted(result, key=lambda item: item["path"].encode("utf-8"))


def spdx_document(
    name: str, version: str, namespace_seed: str, components: list[dict[str, Any]],
    development_files: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    namespace = f"https://templarity.invalid/spdx/{name}/{version}/{namespace_seed}"
    packages = [{
        "SPDXID": "SPDXRef-Bundle", "name": name, "versionInfo": version,
        "downloadLocation": "NOASSERTION", "filesAnalyzed": False,
        "licenseConcluded": "BSL-1.0", "licenseDeclared": "BSL-1.0",
        "copyrightText": TEMPLARITY_COPYRIGHT,
    }]
    relationships = [{"spdxElementId": "SPDXRef-DOCUMENT", "relationshipType": "DESCRIBES", "relatedSpdxElement": "SPDXRef-Bundle"}]
    for index, component in enumerate(components, 1):
        identifier = f"SPDXRef-Dependency-{index}"
        packages.append({
            "SPDXID": identifier, "name": component["name"], "versionInfo": component["version"],
            "downloadLocation": component["source_url"], "filesAnalyzed": False,
            "checksums": [{"algorithm": "SHA256", "checksumValue": component["artifact"]["sha256"]}],
            "licenseConcluded": component["license_expression"], "licenseDeclared": component["license_expression"],
            "copyrightText": component.get("copyright_text", "NOASSERTION"),
            "externalRefs": [{"referenceCategory": "PACKAGE-MANAGER", "referenceType": "purl", "referenceLocator": f"pkg:pypi/{component['normalized_name']}@{component['version']}"}],
            "attributionTexts": sorted(item["bundle_path"] for item in component.get("license_files", [])),
        })
        relationships.append({"spdxElementId": "SPDXRef-Bundle", "relationshipType": "CONTAINS", "relatedSpdxElement": identifier})
    if development_files is not None:
        aggregate = hashlib.sha256()
        for item in development_files:
            aggregate.update((item["path"] + "\0" + item["sha256"] + "\n").encode())
        packages.append({
            "SPDXID": "SPDXRef-Development-Files", "name": "Templarity development evidence tree",
            "versionInfo": version, "downloadLocation": "NOASSERTION", "filesAnalyzed": False,
            "checksums": [{"algorithm": "SHA256", "checksumValue": aggregate.hexdigest()}],
            "licenseConcluded": "BSL-1.0 AND Apache-2.0", "licenseDeclared": "BSL-1.0 AND Apache-2.0",
            "copyrightText": "NOASSERTION",
        })
        relationships.append({"spdxElementId": "SPDXRef-Bundle", "relationshipType": "CONTAINS", "relatedSpdxElement": "SPDXRef-Development-Files"})
    return {
        "spdxVersion": "SPDX-2.3", "dataLicense": "CC0-1.0", "SPDXID": "SPDXRef-DOCUMENT",
        "name": f"{name}-{version}", "documentNamespace": namespace,
        "creationInfo": {"created": "2026-08-11T00:00:00Z", "creators": ["Tool: Templarity T4.3 offline package builder"]},
        "packages": packages, "relationships": relationships,
    }


def make_manifest(stage: Path, package: str, version: str, platform: str) -> dict[str, Any]:
    members = []
    for path in sorted(item for item in stage.rglob("*") if item.is_file()):
        relative = path.relative_to(stage).as_posix()
        if relative in (MANIFEST, PROVENANCE):
            continue
        mode = stat.S_IMODE(path.stat().st_mode)
        if path.is_symlink() or mode not in (0o644, 0o755):
            raise PackageError(f"invalid staged member: {relative}")
        members.append({**artifact(path, relative), "mode": f"{mode:04o}"})
    return {
        "schema": "templarity.t4.3-bundle-manifest.v1", "package": package,
        "version": version, "platform": platform,
        "inventory_semantics": "all regular archive members except this manifest and provenance.json",
        "members": members,
    }


def write_archive(stage: Path, output: Path, root_name: str) -> None:
    if output.exists():
        raise PackageError(f"output exists: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, partial_name = tempfile.mkstemp(prefix=f".{output.name}.", suffix=".partial", dir=output.parent)
    os.close(fd)
    partial = Path(partial_name)
    try:
        with partial.open("wb") as raw:
            with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as compressed:
                with tarfile.open(fileobj=compressed, mode="w", format=tarfile.PAX_FORMAT) as archive:
                    for path in sorted(item for item in stage.rglob("*") if item.is_file()):
                        relative = path.relative_to(stage).as_posix()
                        info = tarfile.TarInfo(f"{root_name}/{relative}")
                        info.size = path.stat().st_size
                        info.mode = stat.S_IMODE(path.stat().st_mode)
                        info.mtime = 0; info.uid = 0; info.gid = 0; info.uname = "root"; info.gname = "root"
                        with path.open("rb") as stream:
                            archive.addfile(info, stream)
        os.link(partial, output)
        partial.unlink()
    finally:
        partial.unlink(missing_ok=True)


def inspect_archive(path: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    with tarfile.open(path, "r:gz") as archive:
        raw_members = archive.getmembers()
        names = [member.name for member in raw_members]
        if len(names) != len(set(names)):
            raise PackageError("duplicate archive member")
        if not raw_members or any(not member.isfile() for member in raw_members):
            raise PackageError("archive contains non-regular member")
        roots = {PurePosixPath(name).parts[0] for name in names}
        if len(roots) != 1:
            raise PackageError("archive must have one top-level directory")
        root = next(iter(roots))
        members: dict[str, tarfile.TarInfo] = {}
        for member in raw_members:
            relative = PurePosixPath(member.name).relative_to(root).as_posix()
            safe_member(relative)
            members[relative] = member
        def read_small(relative: str) -> bytes:
            member = members.get(relative)
            if member is None or member.size > 16 * 1024 * 1024:
                raise PackageError(f"bundle metadata missing or too large: {relative}")
            stream = archive.extractfile(member)
            if stream is None:
                raise PackageError(f"unreadable archive member: {relative}")
            return stream.read()
        manifest_bytes = read_small(MANIFEST)
        provenance_bytes = read_small(PROVENANCE)
        manifest = json.loads(manifest_bytes)
        expected = {item["path"] for item in manifest["members"]} | {MANIFEST, PROVENANCE}
        if expected != set(members):
            raise PackageError("archive/manifest inventory mismatch")
        for item in manifest["members"]:
            member = members[item["path"]]
            if member.size != item["bytes"] or member.mode != int(item["mode"], 8):
                raise PackageError(f"archive member size/mode mismatch: {item['path']}")
            stream = archive.extractfile(member)
            if stream is None:
                raise PackageError(f"unreadable archive member: {item['path']}")
            digest = hashlib.sha256()
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
            if digest.hexdigest() != item["sha256"]:
                raise PackageError(f"archive member identity mismatch: {item['path']}")
        provenance = json.loads(provenance_bytes)
        if provenance["manifest_sha256"] != hashlib.sha256(manifest_bytes).hexdigest():
            raise PackageError("provenance manifest identity mismatch")
        sbom_bytes = read_small("sbom.spdx.json")
        sbom = json.loads(sbom_bytes)
        if sbom.get("spdxVersion") != "SPDX-2.3" or sbom.get("dataLicense") != "CC0-1.0":
            raise PackageError("invalid SPDX document identity")
        ledger = json.loads(read_small("third-party-components.json"))
        package = manifest["package"]
        bundle_packages = [item for item in sbom["packages"] if item.get("SPDXID") == "SPDXRef-Bundle"]
        if len(bundle_packages) != 1:
            raise PackageError("SPDX bundle package missing or ambiguous")
        bundle_package = bundle_packages[0]
        if (
            bundle_package.get("name") != package
            or bundle_package.get("versionInfo") != manifest["version"]
            or bundle_package.get("licenseDeclared") != "BSL-1.0"
            or bundle_package.get("licenseConcluded") != "BSL-1.0"
            or bundle_package.get("copyrightText") != TEMPLARITY_COPYRIGHT
        ):
            raise PackageError("SPDX bundle package metadata mismatch")
        worker_dependency = None
        if package in {"templarity-worker", "templarity-development"}:
            requirement_path = "requirements/worker-requirements.txt" if package == "templarity-worker" else "requirements/development-requirements.txt"
            locks = parse_locked_text(read_small(requirement_path).decode("utf-8"), requirement_path)
            wheel_items = [item for item in manifest["members"] if item["path"].startswith("wheels/")]
            wheels: dict[str, dict[str, Any]] = {}
            for item in wheel_items:
                filename = PurePosixPath(item["path"]).name
                match = WHEEL_RE.fullmatch(filename)
                if match is None:
                    raise PackageError(f"invalid bundled wheel filename: {item['path']}")
                name = normalize_name(match.group(1))
                if name in wheels:
                    raise PackageError(f"duplicate bundled wheel project: {name}")
                wheels[name] = {
                    "filename": filename, "version": match.group(2),
                    "bytes": item["bytes"], "sha256": item["sha256"],
                }
            if locks != {name: item["sha256"] for name, item in wheels.items()}:
                raise PackageError("primary lock/wheelhouse filename or hash mismatch")

            ledger_by_name: dict[str, dict[str, Any]] = {}
            for component in ledger["components"]:
                normalized = component["normalized_name"]
                if normalized != normalize_name(component["name"]) or normalized in ledger_by_name:
                    raise PackageError("invalid or duplicate third-party ledger component")
                ledger_by_name[normalized] = component
            third_party_wheels = set(wheels) - {"templarity-worker"}
            if set(ledger_by_name) != third_party_wheels:
                raise PackageError("wheel/third-party ledger project set mismatch")

            sbom_by_name: dict[str, dict[str, Any]] = {}
            for sbom_package in sbom["packages"]:
                for reference in sbom_package.get("externalRefs", []):
                    locator = reference.get("referenceLocator", "")
                    if reference.get("referenceType") != "purl" or not locator.startswith("pkg:pypi/"):
                        continue
                    project = normalize_name(locator.removeprefix("pkg:pypi/").split("@", 1)[0])
                    if project in sbom_by_name:
                        raise PackageError("duplicate wheel package in SBOM")
                    sbom_by_name[project] = sbom_package
            if set(sbom_by_name) != set(wheels):
                raise PackageError("wheel/SBOM project set mismatch")

            for name, wheel in wheels.items():
                sbom_package = sbom_by_name[name]
                sbom_checksums = {
                    item["algorithm"]: item["checksumValue"] for item in sbom_package.get("checksums", [])
                }
                expected_references = [{
                    "referenceCategory": "PACKAGE-MANAGER", "referenceType": "purl",
                    "referenceLocator": f"pkg:pypi/{name}@{wheel['version']}",
                }]
                if (
                    sbom_package.get("versionInfo") != wheel["version"]
                    or sbom_checksums.get("SHA256") != wheel["sha256"]
                    or sbom_package.get("externalRefs") != expected_references
                ):
                    raise PackageError(f"wheel/SBOM artifact mismatch: {name}")

            for name, component in ledger_by_name.items():
                wheel = wheels[name]
                expected_artifact = {
                    "path": wheel["filename"], "bytes": wheel["bytes"], "sha256": wheel["sha256"],
                }
                if component["version"] != wheel["version"] or component["artifact"] != expected_artifact:
                    raise PackageError(f"wheel/ledger artifact mismatch: {name}")
                sbom_package = sbom_by_name[name]
                expression = component["license_expression"]
                if (
                    sbom_package.get("name") != component["name"]
                    or sbom_package.get("licenseDeclared") != expression
                    or sbom_package.get("licenseConcluded") != expression
                ):
                    raise PackageError(f"ledger/SBOM license mismatch: {name}")
                license_paths = {item["bundle_path"] for item in component["license_files"]}
                if set(sbom_package.get("attributionTexts", [])) != license_paths:
                    raise PackageError(f"ledger/SBOM license path mismatch: {name}")
                for license_file in component["license_files"]:
                    member = members.get(license_file["bundle_path"])
                    if member is None:
                        raise PackageError(f"license file missing: {component['name']}")
                    stream = archive.extractfile(member)
                    if stream is None or hashlib.sha256(stream.read()).hexdigest() != license_file["sha256"]:
                        raise PackageError(f"license file mismatched: {component['name']}")

            required = {"NOTICE.txt", "licenses/templarity/LICENSE_1_0.txt"}
            if package == "templarity-worker":
                worker_package = sbom_by_name.get("templarity-worker")
                if worker_package is None or (
                    worker_package.get("name") != "templarity-worker"
                    or worker_package.get("licenseDeclared") != "BSL-1.0"
                    or worker_package.get("licenseConcluded") != "BSL-1.0"
                    or worker_package.get("copyrightText") != TEMPLARITY_COPYRIGHT
                    or worker_package.get("attributionTexts") != ["licenses/templarity/LICENSE_1_0.txt"]
                ):
                    raise PackageError("project-owned worker SPDX metadata mismatch")
            else:
                required.add("licenses/model-evidence/Apache-2.0.txt")
                worker_dependency = json.loads(read_small("worker-bundle-dependency.json"))
                provenance_dependency = {
                    key: value for key, value in worker_dependency.items() if key != "schema"
                }
                if provenance.get("worker_bundle_dependency") != provenance_dependency:
                    raise PackageError("development worker dependency/provenance mismatch")
                references = sbom.get("externalDocumentRefs", [])
                expected_reference = [{
                    "externalDocumentId": "DocumentRef-Worker-SBOM",
                    "spdxDocument": worker_dependency["sbom_document_namespace"],
                    "checksum": {"algorithm": "SHA256", "checksumValue": worker_dependency["sbom_sha256"]},
                }]
                if references != expected_reference:
                    raise PackageError("development/worker SPDX external document mismatch")
                expected_relationship = {
                    "spdxElementId": "SPDXRef-Bundle", "relationshipType": "DEPENDS_ON",
                    "relatedSpdxElement": "DocumentRef-Worker-SBOM:SPDXRef-Bundle",
                }
                if expected_relationship not in sbom.get("relationships", []):
                    raise PackageError("development/worker SPDX relationship missing")
            if not required.issubset(members):
                raise PackageError("required package license or NOTICE missing")
    summary = {"package": manifest["package"], "version": manifest["version"], "members": len(members), **artifact(path)}
    evidence = {
        "sbom": {
            "document_namespace": sbom["documentNamespace"], "bytes": len(sbom_bytes),
            "sha256": hashlib.sha256(sbom_bytes).hexdigest(),
        },
        "worker_dependency": worker_dependency,
    }
    return summary, evidence


def verify_archive(path: Path) -> dict[str, Any]:
    return inspect_archive(path)[0]


def verify_archive_pair(worker: Path, development: Path) -> dict[str, Any]:
    worker_summary, worker_evidence = inspect_archive(worker)
    development_summary, development_evidence = inspect_archive(development)
    if worker_summary["package"] != "templarity-worker" or development_summary["package"] != "templarity-development":
        raise PackageError("worker/development package pair mismatch")
    expected_dependency = {
        "schema": "templarity.t4.3-worker-bundle-dependency.v1",
        "name": worker.name, "bytes": worker_summary["bytes"], "sha256": worker_summary["sha256"],
        "required": True, "bundled": False,
        "sbom_document_namespace": worker_evidence["sbom"]["document_namespace"],
        "sbom_bytes": worker_evidence["sbom"]["bytes"],
        "sbom_sha256": worker_evidence["sbom"]["sha256"],
    }
    if development_evidence["worker_dependency"] != expected_dependency:
        raise PackageError("development dependency does not identify the supplied worker archive and SBOM")
    return {
        "schema": "templarity.t4.3-bundle-pair-verification.v1",
        "worker": worker_summary, "development": development_summary,
    }


def source_inventory(inputs: dict[str, Any]) -> list[Path]:
    command = ["git", "ls-files", "--", *inputs["development_source_roots"]]
    paths = subprocess.check_output(command, cwd=ROOT, text=True).splitlines()
    excludes = tuple(value.rstrip("/") + "/" for value in inputs["development_excludes"])
    selected = [Path(value) for value in paths if not value.startswith(excludes)]
    if not selected or len(selected) != len(set(selected)):
        raise PackageError("development source inventory is empty or duplicated")
    return selected


def package_git_evidence() -> dict[str, Any]:
    current_commit, current_tree = git_identity()
    commits = (*FROZEN_BASELINE_COMMITS, current_commit)
    baselines = {}
    for commit in dict.fromkeys(commits):
        baselines[commit] = {
            "commit": commit,
            "tree": subprocess.check_output(
                ["git", "rev-parse", f"{commit}^{{tree}}"], cwd=ROOT, text=True
            ).strip(),
            "artifacts": git_blob_inventory(commit),
        }
    return {
        "schema": "templarity.t4.3-package-git-evidence.v2",
        "purpose": "Git-blob identities used to reproduce frozen verifier path listings and byte comparisons without repository metadata",
        "current_commit": current_commit, "current_tree": current_tree,
        "aliases": {"origin/main": current_commit}, "baselines": baselines,
    }


def read_archive_member(path: Path, relative: str, maximum: int = 16 * 1024 * 1024) -> bytes:
    with tarfile.open(path, "r:gz") as archive:
        candidates = []
        for member in archive.getmembers():
            parts = PurePosixPath(member.name).parts
            if len(parts) >= 2 and PurePosixPath(*parts[1:]).as_posix() == relative:
                candidates.append(member)
        if len(candidates) != 1 or not candidates[0].isfile() or candidates[0].size > maximum:
            raise PackageError(f"archive member missing, ambiguous, or too large: {relative}")
        stream = archive.extractfile(candidates[0])
        if stream is None:
            raise PackageError(f"unreadable archive member: {relative}")
        return stream.read()


def worker_readme(name: str) -> bytes:
    return f"""# Templarity worker candidate bundle

`{name}` reconstructs the qualified Linux x86_64 / CPython 3.14.4 worker environment. It is independently versioned from the native library and does not contain CPython, an OS, or a virtual environment.

Install into a fresh external CPython 3.14.4 environment without an index:

```sh
python -m pip install --no-index --find-links ./wheels --require-hashes -r ./requirements/worker-requirements.txt
```

Provisioning is a deployment operation. The installed worker does not install packages, create environments, search `PATH`, or access the network. A host selects the absolute `templarity-worker` executable with `ExplicitExecutable`. The manifest, SBOM, and provenance are unsigned reproducibility evidence, not runtime or registry authority.

Windows is not qualified. Stable release naming and synchronization with native package versions are not promised.
""".encode()


def development_readme(name: str, worker_name: str, worker_sha: str) -> bytes:
    return f"""# Templarity development candidate bundle

`{name}` is an independently versioned Linux x86_64 / CPython 3.14.4 validator and fixture tree. It depends on exact worker bundle `{worker_name}` (`sha256:{worker_sha}`); worker runtime wheels are deliberately not duplicated.

Install `requirements/development-requirements.txt` from `wheels/` with `--no-index --require-hashes`. Use the exact worker bundle wheelhouse separately for the frozen reference environment and installed-worker T3.3/T3.5 qualification. `tools/t4_3/qualify_development_bundle.py` documents and drives package-aware qualification without requiring `.git`; frozen byte identities remain checked from retained manifests and the bundle manifest.

Retained Mistral/Mixtral tokenizer configuration files and oracles are admitted development evidence, not runtime tokenizer assets or model-support material. The package contains no native library, production C++ source, model weights, inference assets, repository metadata, or runtime network facility.

Windows is unqualified. SBOM and provenance records are unsigned distribution evidence, not dispatch or registry authority.
""".encode()


def provenance_record(
    package: str, version: str, platform: str, manifest_bytes: bytes, inputs: dict[str, Any],
    wheels: list[dict[str, Any]], commands: list[str], worker_dependency: dict[str, Any] | None = None,
) -> dict[str, Any]:
    commit, tree = git_identity()
    result = {
        "schema": "templarity.t4.3-unsigned-provenance.v1", "unsigned": True,
        "trust_limitation": "distribution and reproducibility evidence; not a signature, independent trust authority, runtime authority, or registry authority",
        "source_git": {"repository": "https://github.com/templarity/Templarity.git", "commit": commit, "tree": tree},
        "package": {"name": package, "version": version, "platform": platform},
        "build_environment": {
            "python": sys.version.split()[0], "implementation": sys.implementation.name,
            "os": "linux", "architecture": "x86_64",
            "source_date_epoch": inputs["source_date_epoch"],
        },
        "build_tools": inputs["build_tools"], "input_descriptor": {**artifact(INPUTS_PATH, "packaging/t4.3/package-inputs.json")},
        "transformers_source": inputs["transformers"], "generated_wheels": wheels,
        "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(), "build_commands": commands,
        "phases": {"acquisition": "network permitted before assembly for exact hash-locked artifacts and exact source revision", "assembly": "offline", "qualification": "offline"},
    }
    if worker_dependency is not None:
        result["worker_bundle_dependency"] = worker_dependency
    return result


def assemble_worker(args: argparse.Namespace, inputs: dict[str, Any]) -> None:
    require_clean_git(ROOT, "Templarity")
    runtime_lock = ROOT / "profiles" / inputs["profile"] / "qualification-requirements-linux-x86_64-cpython-3.14.txt"
    locks = parse_locked_requirements(runtime_lock)
    records = verify_wheelhouse(args.runtime_wheels, locks)
    generated = sorted(args.generated_wheels.glob("*.whl"))
    by_name = {normalize_name(wheel_metadata(path)[0]): path for path in generated}
    if set(by_name) != {"templarity-worker", "transformers"}:
        raise PackageError("generated worker wheel set mismatch")
    transformer_source = args.transformers_source
    transformer_commit, transformer_tree = require_clean_git(transformer_source, "Transformers")
    if transformer_commit != inputs["transformers"]["commit"]:
        raise PackageError("Transformers commit mismatch")
    if transformer_tree != inputs["transformers"]["tree"]:
        raise PackageError("Transformers tree mismatch")
    for item in inputs["transformers"]["retained_source_files"]:
        path = transformer_source / item["path"]
        if path.stat().st_size != item["bytes"] or sha256_file(path) != item["sha256"]:
            raise PackageError(f"Transformers retained source mismatch: {item['path']}")
    scratch = Path(tempfile.mkdtemp(prefix="templarity-t4.3-worker-stage-", dir=args.scratch))
    try:
        for record in records:
            copy_regular(args.runtime_wheels / record["path"], scratch / "wheels" / record["path"])
        generated_records = []
        for project, wheel in sorted(by_name.items()):
            name, version, license_members, names = wheel_metadata(wheel)
            copy_regular(wheel, scratch / "wheels" / wheel.name)
            generated_records.append({**artifact(wheel), "name": name, "normalized_name": project, "version": version, "license_members": license_members})
            if project == "transformers":
                expected = {item["path"]: item for item in inputs["transformers"]["retained_source_files"] if item["path"].startswith("src/transformers/")}
                with zipfile.ZipFile(wheel) as archive:
                    installed = {}
                    for source_path, item in expected.items():
                        member = source_path.removeprefix("src/")
                        data = archive.read(member)
                        installed[member] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                        if installed[member] != {"bytes": item["bytes"], "sha256": item["sha256"]}:
                            raise PackageError(f"Transformers installed file mismatch: {member}")
                    generated_records[-1]["installed_source_files"] = installed
        components = license_components(records, args.runtime_wheels, args.source_distributions, scratch, inputs)
        transformer_record = next(item for item in generated_records if item["normalized_name"] == "transformers")
        transformer_license = extract_license(by_name["transformers"], transformer_record["license_members"][0], scratch, "transformers", "Apache-2.0")
        components.append({
            "name": "transformers", "normalized_name": "transformers", "version": transformer_record["version"],
            "artifact": {key: transformer_record[key] for key in ("path", "bytes", "sha256")},
            "source_url": f"https://github.com/huggingface/transformers/tree/{inputs['transformers']['commit']}",
            "license_expression": "Apache-2.0", "license_files": [transformer_license],
            "upstream_notice": {"present_in_exact_source_tree": False, "bundle_path": None},
        })
        worker_record = next(item for item in generated_records if item["normalized_name"] == "templarity-worker")
        copy_regular(ROOT / "LICENSE_1_0.txt", scratch / "licenses/templarity/LICENSE_1_0.txt")
        copy_regular(ROOT / "COPYRIGHT.txt", scratch / "COPYRIGHT.txt")
        notice = "Templarity worker candidate bundle\n\nNo upstream NOTICE file was present in the exact Transformers source tree or bundled runtime wheels. Applicable copyright and attribution text is retained in the exact license files under licenses/.\n"
        write_new(scratch / "NOTICE.txt", notice.encode())
        lock_lines = []
        for record in sorted(records + generated_records, key=lambda item: item["normalized_name"]):
            lock_lines.append(f"{record['name']}=={record['version']} --hash=sha256:{record['sha256']}")
        write_new(scratch / "requirements/worker-requirements.txt", ("\n".join(lock_lines) + "\n--only-binary=:all:\n").encode())
        reference_records = records + [transformer_record]
        reference_lines = [
            f"{record['name']}=={record['version']} --hash=sha256:{record['sha256']}"
            for record in sorted(reference_records, key=lambda item: item["normalized_name"])
        ]
        write_new(scratch / "requirements/reference-requirements.txt", ("\n".join(reference_lines) + "\n--only-binary=:all:\n").encode())
        write_new(scratch / "README.md", worker_readme(args.output.name))
        write_new(scratch / "third-party-components.json", canonical_json({"schema": "templarity.t4.3-third-party-components.v1", "components": components}))
        namespace_seed = hashlib.sha256("".join(item["sha256"] for item in records + generated_records).encode()).hexdigest()
        worker_component = {
            "name": "templarity-worker", "normalized_name": "templarity-worker", "version": worker_record["version"],
            "artifact": {key: worker_record[key] for key in ("path", "bytes", "sha256")},
            "source_url": f"https://github.com/templarity/Templarity/tree/{git_identity()[0]}/worker",
            "license_expression": "BSL-1.0",
            "license_files": [{"bundle_path": "licenses/templarity/LICENSE_1_0.txt"}],
            "copyright_text": TEMPLARITY_COPYRIGHT,
        }
        write_new(scratch / "sbom.spdx.json", canonical_json(spdx_document("templarity-worker", inputs["package_version"], namespace_seed, components + [worker_component])))
        manifest = make_manifest(scratch, "templarity-worker", inputs["package_version"], inputs["platform"])
        manifest_bytes = canonical_json(manifest); write_new(scratch / MANIFEST, manifest_bytes)
        provenance = provenance_record("templarity-worker", inputs["package_version"], inputs["platform"], manifest_bytes, inputs, generated_records, [
            "pip download --no-deps --require-hashes -r frozen-runtime-requirements", "git fetch exact Transformers commit and verify tree",
            f"SOURCE_DATE_EPOCH={inputs['source_date_epoch']} pip wheel --no-index --no-deps --no-build-isolation exact Transformers source",
            f"SOURCE_DATE_EPOCH={inputs['source_date_epoch']} pip wheel --no-index --no-deps --no-build-isolation worker/",
            "python tools/t4_3/package_bundles.py assemble-worker ...",
        ])
        provenance["worker_implementation_identity"] = read_json(ROOT / "worker/package-manifest.json")["worker_implementation_identity"]
        provenance["reference_environment_identity"] = read_json(ROOT / "worker/package-manifest.json")["reference_environment_identity"]
        write_new(scratch / PROVENANCE, canonical_json(provenance))
        write_archive(scratch, args.output, args.output.name.removesuffix(".tar.gz"))
    finally:
        shutil.rmtree(scratch)
    print(json.dumps(verify_archive(args.output), sort_keys=True))


def assemble_development(args: argparse.Namespace, inputs: dict[str, Any]) -> None:
    require_clean_git(ROOT, "Templarity")
    dependency_lock = read_json(ROOT / "qualification/t0.3/dependency-lock.json")
    locks = {normalize_name(item["project"]): item["sha256"] for item in dependency_lock["distributions"]}
    records = verify_wheelhouse(args.development_wheels, locks)
    worker_identity = artifact(args.worker_bundle)
    worker_expected = f"templarity-worker-{inputs['package_version']}-{inputs['platform']}.tar.gz"
    if args.worker_bundle.name != worker_expected:
        raise PackageError("worker bundle filename mismatch")
    verify_archive(args.worker_bundle)
    worker_sbom_bytes = read_archive_member(args.worker_bundle, "sbom.spdx.json")
    worker_sbom = json.loads(worker_sbom_bytes)
    worker_sbom_sha256 = hashlib.sha256(worker_sbom_bytes).hexdigest()
    scratch = Path(tempfile.mkdtemp(prefix="templarity-t4.3-development-stage-", dir=args.scratch))
    try:
        source_records = []
        for relative in source_inventory(inputs):
            source = ROOT / relative
            mode = 0o755 if relative.as_posix() == "tools/run_with_deadline.sh" else 0o644
            copy_regular(source, scratch / "tree" / relative, mode)
            source_records.append(artifact(source, f"tree/{relative.as_posix()}"))
        for record in records:
            copy_regular(args.development_wheels / record["path"], scratch / "wheels" / record["path"])
        components = license_components(records, args.development_wheels, args.source_distributions, scratch, inputs)
        copy_regular(ROOT / "LICENSE_1_0.txt", scratch / "licenses/templarity/LICENSE_1_0.txt")
        copy_regular(ROOT / "LICENSES/Apache-2.0.txt", scratch / "licenses/model-evidence/Apache-2.0.txt")
        notice = """Templarity development evidence attribution

The admitted tokenizer_config.json evidence comes from these official Mistral AI repositories at exact revisions:
- https://huggingface.co/mistralai/Mistral-7B-Instruct-v0.1 at ec5deb64f2c6e6fa90c1abf74a91d5c93a9669ca
- https://huggingface.co/mistralai/Mistral-7B-Instruct-v0.2 at 63a8b081895390a26e140280378bc85ec8bce07a
- https://huggingface.co/mistralai/Mixtral-8x7B-Instruct-v0.1 at eba92302a2861cdc0098cc54bc9f17cb2c47eb61

The exact admission records report no upstream NOTICE file and require retention of repository, revision, tree, source path, README, source-container, decoded-template, Apache-2.0 attribution, and redistribution identities. Those records are retained under tree/fixtures/t1.2/sources/.

No upstream NOTICE file was present in the exact qualification dependency wheels. Their applicable attribution is retained in licenses/.
"""
        write_new(scratch / "NOTICE.txt", notice.encode())
        requirements = (ROOT / "qualification/t0.3/requirements.txt").read_bytes()
        write_new(scratch / "requirements/development-requirements.txt", requirements)
        dependency = {
            "name": args.worker_bundle.name, "bytes": worker_identity["bytes"],
            "sha256": worker_identity["sha256"], "required": True, "bundled": False,
            "sbom_document_namespace": worker_sbom["documentNamespace"],
            "sbom_bytes": len(worker_sbom_bytes), "sbom_sha256": worker_sbom_sha256,
        }
        write_new(scratch / "package-git-evidence.json", canonical_json(package_git_evidence()))
        write_new(scratch / "worker-bundle-dependency.json", canonical_json({"schema": "templarity.t4.3-worker-bundle-dependency.v1", **dependency}))
        write_new(scratch / "README.md", development_readme(args.output.name, args.worker_bundle.name, worker_identity["sha256"]))
        write_new(scratch / "third-party-components.json", canonical_json({"schema": "templarity.t4.3-third-party-components.v1", "components": components}))
        namespace_seed = hashlib.sha256("".join(item["sha256"] for item in source_records + records).encode()).hexdigest()
        sbom = spdx_document("templarity-development", inputs["package_version"], namespace_seed, components, source_records)
        sbom["externalDocumentRefs"] = [{
            "externalDocumentId": "DocumentRef-Worker-SBOM",
            "spdxDocument": worker_sbom["documentNamespace"],
            "checksum": {"algorithm": "SHA256", "checksumValue": worker_sbom_sha256},
        }]
        sbom["relationships"].append({"spdxElementId": "SPDXRef-Bundle", "relationshipType": "DEPENDS_ON", "relatedSpdxElement": "DocumentRef-Worker-SBOM:SPDXRef-Bundle"})
        write_new(scratch / "sbom.spdx.json", canonical_json(sbom))
        manifest = make_manifest(scratch, "templarity-development", inputs["package_version"], inputs["platform"])
        manifest_bytes = canonical_json(manifest); write_new(scratch / MANIFEST, manifest_bytes)
        provenance = provenance_record("templarity-development", inputs["package_version"], inputs["platform"], manifest_bytes, inputs, [], [
            "pip download --no-deps --require-hashes -r qualification/t0.3/requirements.txt", "python tools/t4_3/package_bundles.py assemble-development ...",
        ], dependency)
        write_new(scratch / PROVENANCE, canonical_json(provenance))
        write_archive(scratch, args.output, args.output.name.removesuffix(".tar.gz"))
    finally:
        shutil.rmtree(scratch)
    print(json.dumps(verify_archive_pair(args.worker_bundle, args.output), sort_keys=True))


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    worker = sub.add_parser("assemble-worker")
    worker.add_argument("--runtime-wheels", type=Path, required=True)
    worker.add_argument("--generated-wheels", type=Path, required=True)
    worker.add_argument("--source-distributions", type=Path, required=True)
    worker.add_argument("--transformers-source", type=Path, required=True)
    worker.add_argument("--scratch", type=Path, required=True)
    worker.add_argument("--output", type=Path, required=True)
    development = sub.add_parser("assemble-development")
    development.add_argument("--development-wheels", type=Path, required=True)
    development.add_argument("--source-distributions", type=Path, required=True)
    development.add_argument("--worker-bundle", type=Path, required=True)
    development.add_argument("--scratch", type=Path, required=True)
    development.add_argument("--output", type=Path, required=True)
    verify = sub.add_parser("verify")
    verify.add_argument("archive", type=Path)
    pair = sub.add_parser("verify-pair")
    pair.add_argument("--worker", type=Path, required=True)
    pair.add_argument("--development", type=Path, required=True)
    args = parser.parse_args()
    inputs = read_json(INPUTS_PATH)
    if args.command == "assemble-worker": assemble_worker(args, inputs)
    elif args.command == "assemble-development": assemble_development(args, inputs)
    elif args.command == "verify": print(json.dumps(verify_archive(args.archive), indent=2, sort_keys=True))
    else: print(json.dumps(verify_archive_pair(args.worker, args.development), indent=2, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (OSError, PackageError, ValueError, json.JSONDecodeError, zipfile.BadZipFile, tarfile.TarError) as error:
        raise SystemExit(f"error: {error}")
