#!/usr/bin/env python3
"""Fail-closed exact-file template-source admission and publication tool."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import sys
from typing import Any
from urllib.parse import urlsplit

from common import (
    ROOT,
    ContractError,
    canonical_json_bytes,
    read_bounded_file,
    require_exact_keys,
    require_relative_file,
    require_scratch_root,
    safe_unlink,
    sha256_bytes,
    strict_json_bytes,
    strict_utf8,
)


PROFILE_ID = "hf-transformers-b3a36037-cpython314-jinja316-v1"
SHA256_PATTERN = re.compile(r"sha256:[0-9a-f]{64}\Z")
GIT_PATTERN = re.compile(r"[0-9a-f]{40}\Z")
SERIALIZATION = {
    "canonicalization":"UTF-8 JSON, lexicographically sorted keys, minimal separators, literal Unicode",
    "identity_payload":"canonical complete record excluding provenance_record_identity, without trailing newline",
    "final_newline":True,
}


def load_policy_and_bounds() -> tuple[dict[str, Any], dict[str, int]]:
    policy = strict_json_bytes((ROOT / "contracts/t1.1/admission-policy.json").read_bytes())
    bounds = strict_json_bytes((ROOT / "contracts/t1.1/development-bounds.json").read_bytes())["admission"]
    require_exact_keys(
        policy,
        {"schema", "semantic_version", "scope", "allowed_spdx_licenses", "excluded_repository_patterns", "qualification_only_exclusion", "license_label_rule", "decision_rule", "failure_rule"},
    )
    if policy["schema"] != "templarity.template-source-admission-policy.v1" or policy["semantic_version"] != 1:
        raise ContractError("admission policy identity mismatch")
    return policy, bounds


def require_text(value: Any, bounds: dict[str, int]) -> str:
    if not isinstance(value, str) or not value or "\x00" in value or len(value.encode("utf-8")) > bounds["text_field_utf8_bytes"]:
        raise ContractError("required text invalid")
    return value


def require_sha256(value: Any) -> str:
    if not isinstance(value, str) or SHA256_PATTERN.fullmatch(value) is None:
        raise ContractError("SHA-256 identity malformed")
    return value


def verify_file_identity(root: Path, relative: Any, count: Any, identity: Any, maximum: int, *, utf8: bool) -> bytes:
    path = require_relative_file(root, relative)
    data = read_bounded_file(path, maximum)
    if utf8:
        strict_utf8(data)
    if not isinstance(count, int) or isinstance(count, bool) or count != len(data):
        raise ContractError("evidence byte count mismatch")
    if require_sha256(identity) != sha256_bytes(data):
        raise ContractError("evidence digest mismatch")
    return data


def identity_payload(record: dict[str, Any]) -> bytes:
    payload = {key: value for key, value in record.items() if key != "provenance_record_identity"}
    return canonical_json_bytes(payload, newline=False)


def validate_record(record: Any, evidence_root: Path) -> bytes:
    policy, bounds = load_policy_and_bounds()
    required = {
        "schema", "semantic_version", "official_repository", "source", "license",
        "copyright_and_attribution", "notice", "access", "evidence_recording",
        "admission_decision", "reference_profile_identity", "serialization",
        "provenance_record_identity",
    }
    value = require_exact_keys(record, required)
    if value["schema"] != "templarity.template-source-admission.v1" or value["semantic_version"] != 1:
        raise ContractError("admission record version mismatch")
    repository = require_exact_keys(value["official_repository"], {"url", "revision_kind", "revision", "tree_identity", "source_path"})
    url = require_text(repository["url"], bounds)
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path in {"", "/"}:
        raise ContractError("official repository identity malformed")
    if any(re.search(pattern, url, flags=re.IGNORECASE) for pattern in policy["excluded_repository_patterns"]):
        raise ContractError("repository is policy-excluded")
    if repository["revision_kind"] != "git_commit" or not isinstance(repository["revision"], str) or GIT_PATTERN.fullmatch(repository["revision"]) is None:
        raise ContractError("immutable revision required")
    if not isinstance(repository["tree_identity"], str) or GIT_PATTERN.fullmatch(repository["tree_identity"]) is None:
        raise ContractError("immutable tree identity required")
    source_path = repository["source_path"]
    require_relative_file(evidence_root, source_path)

    source = require_exact_keys(value["source"], {"storage_form", "decoding", "decoded_utf8_bytes", "sha256"})
    if source["storage_form"] != "standalone_utf8" or source["decoding"] != "strict_utf8_no_bom_no_normalization":
        raise ContractError("source storage or decoding rule unsupported")
    verify_file_identity(evidence_root, source_path, source["decoded_utf8_bytes"], source["sha256"], bounds["evidence_file_bytes"], utf8=True)

    license_record = require_exact_keys(value["license"], {"spdx_identifier", "evidence_path", "evidence_bytes", "evidence_sha256", "coverage_basis"})
    license_id = require_text(license_record["spdx_identifier"], bounds)
    if license_id not in policy["allowed_spdx_licenses"]:
        raise ContractError("license is outside the allowlist")
    verify_file_identity(evidence_root, license_record["evidence_path"], license_record["evidence_bytes"], license_record["evidence_sha256"], bounds["evidence_file_bytes"], utf8=True)
    coverage = require_text(license_record["coverage_basis"], bounds)
    if source_path not in coverage:
        raise ContractError("license coverage basis does not name the exact source path")

    attribution = require_exact_keys(value["copyright_and_attribution"], {"copyright_notices", "attribution_text", "attribution_decision"})
    notices = attribution["copyright_notices"]
    if not isinstance(notices, list) or not 1 <= len(notices) <= bounds["copyright_notices"]:
        raise ContractError("copyright notice decision missing")
    for notice_text in notices:
        require_text(notice_text, bounds)
    require_text(attribution["attribution_text"], bounds)
    if attribution["attribution_decision"] not in {"retain", "not_required_with_recorded_basis"}:
        raise ContractError("attribution decision missing")

    notice = value["notice"]
    if not isinstance(notice, dict) or "status" not in notice:
        raise ContractError("notice decision missing")
    if notice["status"] == "present":
        require_exact_keys(notice, {"status", "path", "bytes", "sha256", "handling"})
        verify_file_identity(evidence_root, notice["path"], notice["bytes"], notice["sha256"], bounds["evidence_file_bytes"], utf8=True)
        require_text(notice["handling"], bounds)
    elif notice["status"] == "authenticated_absence":
        require_exact_keys(notice, {"status", "tree_evidence_path", "tree_evidence_bytes", "tree_evidence_sha256", "checked_notice_paths", "basis"})
        tree_data = verify_file_identity(evidence_root, notice["tree_evidence_path"], notice["tree_evidence_bytes"], notice["tree_evidence_sha256"], bounds["evidence_file_bytes"], utf8=True)
        tree = require_exact_keys(strict_json_bytes(tree_data), {"schema", "revision", "tree_identity", "paths"})
        if tree["schema"] != "templarity.synthetic-tree-evidence.v1" or tree["revision"] != repository["revision"] or tree["tree_identity"] != repository["tree_identity"]:
            raise ContractError("notice absence tree evidence inconsistent")
        checked = notice["checked_notice_paths"]
        if not isinstance(checked, list) or not 1 <= len(checked) <= bounds["checked_notice_paths"] or len(set(checked)) != len(checked):
            raise ContractError("checked notice path set invalid")
        tree_paths = tree["paths"]
        if not isinstance(tree_paths, list) or any(not isinstance(item, str) for item in tree_paths):
            raise ContractError("tree evidence path inventory invalid")
        for checked_path in checked:
            require_relative_file(evidence_root, checked_path)
            if checked_path in tree_paths:
                raise ContractError("explicit notice absence contradicts tree evidence")
        require_text(notice["basis"], bounds)
    else:
        raise ContractError("notice decision invalid")

    access = require_exact_keys(value["access"], {"classification", "public", "gated"})
    if access != {"classification":"public_ungated", "public":True, "gated":False}:
        raise ContractError("source is not public and ungated")
    recording = require_exact_keys(value["evidence_recording"], {"recorded_by", "mechanical_scope"})
    if recording != {"recorded_by":"templarity-admission-tool-v1", "mechanical_scope":"local exact-byte, path, access, allowlist, and record-consistency checks only"}:
        raise ContractError("mechanical evidence scope mismatch")
    decision = require_exact_keys(value["admission_decision"], {"decision", "policy_judgment", "legal_judgment_source"})
    if decision["decision"] != "admitted":
        raise ContractError("source is not explicitly admitted")
    require_text(decision["policy_judgment"], bounds)
    if decision["legal_judgment_source"] != "explicit human record; never inferred by tooling from a repository label":
        raise ContractError("legal or policy judgment source missing")
    if value["reference_profile_identity"] != PROFILE_ID:
        raise ContractError("unsupported reference profile identity")
    if value["serialization"] != SERIALIZATION:
        raise ContractError("serialization contract mismatch")
    expected_identity = sha256_bytes(identity_payload(value))
    if require_sha256(value["provenance_record_identity"]) != expected_identity:
        raise ContractError("provenance record identity mismatch")
    canonical = canonical_json_bytes(value, newline=True)
    if len(canonical) > bounds["record_json_bytes"]:
        raise ContractError("canonical admission record byte limit exceeded")
    return canonical


def publish_record(record: Any, evidence_root: Path, output: Path, *, qualification_fail_after_bytes: int | None = None) -> bytes:
    canonical = validate_record(record, evidence_root)
    if output.exists():
        raise ContractError("publication target already exists")
    staging_root = require_scratch_root(
        Path.home() / "tmp" / f"templarity-t1.1-publication-{os.getpid()}"
    )
    staging = staging_root / "admission-record.json"
    descriptor: int | None = None
    linked = False
    try:
        descriptor = os.open(staging, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        offset = 0
        while offset < len(canonical):
            if qualification_fail_after_bytes is not None and offset >= qualification_fail_after_bytes:
                raise OSError("injected publication failure")
            limit = len(canonical)
            if qualification_fail_after_bytes is not None:
                limit = min(limit, qualification_fail_after_bytes)
            written = os.write(descriptor, canonical[offset:limit])
            if written <= 0:
                raise OSError("short publication write")
            offset += written
        os.fchmod(descriptor, 0o644)
        os.fsync(descriptor)
        os.close(descriptor)
        descriptor = None
        os.link(staging, output)
        linked = True
        directory = os.open(output.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
        return canonical
    except OSError as error:
        if descriptor is not None:
            os.close(descriptor)
        if linked:
            safe_unlink(output)
        raise ContractError("admission publication failed atomically") from error
    finally:
        safe_unlink(staging)
        try:
            staging_root.rmdir()
        except FileNotFoundError:
            pass
        except OSError as error:
            raise ContractError("publication scratch cleanup failed") from error


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--record", required=True, type=Path)
    parser.add_argument("--evidence-root", required=True, type=Path)
    parser.add_argument("--publish", type=Path)
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    try:
        bounds = load_policy_and_bounds()[1]
        record = strict_json_bytes(read_bounded_file(args.record, bounds["record_json_bytes"]))
        if args.publish is None:
            canonical = validate_record(record, args.evidence_root)
        else:
            canonical = publish_record(record, args.evidence_root, args.publish)
        sys.stdout.write(f"PASS: {record['provenance_record_identity']} {len(canonical)} bytes\n")
    except ContractError as error:
        sys.stderr.write(f"ERROR: {error}\n")
        raise SystemExit(2) from None


if __name__ == "__main__":
    main()
