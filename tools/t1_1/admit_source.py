#!/usr/bin/env python3
"""Fail-closed exact-file template-source admission and publication tool."""

from __future__ import annotations

import argparse
import hashlib
from importlib import metadata
import math
import os
from pathlib import Path
import re
import sys
import tempfile
from typing import Any
from urllib.parse import urlsplit

from huggingface_hub import ModelCard
from huggingface_hub import repocard as hub_repocard
import yaml

from common import (
    ROOT,
    ContractError,
    canonical_json_bytes,
    checked_json_shape,
    exercise_network_guard,
    install_network_guard,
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
ADMISSION_POLICY_SHA256 = "sha256:3c56554e037d49d2ca46c4a5adbfa18b3601c6de392bb538c7201b18e2508555"
DEVELOPMENT_BOUNDS_SHA256 = "sha256:d2c3abf8778013afd854f4b16abdaefe281efb1875368b295117777cf1e36943"
MODEL_CARD_PARSER_SHA256 = "sha256:9d74d1f6f3b8f39e941beb80ce03c1496be41b0b7e9e7499a95ff091d2e62fc6"
REDISTRIBUTION_SHA256 = "sha256:6af1ef4e8b542e8cd6cccb57c91d813b32354824e6dd190d77177bda4cbe4b0f"
APACHE_LICENSE_SHA256 = "sha256:cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30"
ADMISSION_SCHEMA_SHA256 = "sha256:2cefdb543cd803d8025d8c3751e1230f825b5cc3d60cc8d3df9d192ee5c08648"
TREE_EVIDENCE_SCHEMA_SHA256 = "sha256:a96f0a33d6a2e2f7d47dfc8a083a66a435bc7e095975989a770e7f746a63701c"
ADMISSION_CONTRACT_IDENTITY = "sha256:2d8796d21fcff6d94aeacdef7b4cfefd0129e79dc23ac5d83e5302e532d4bbe0"
LEGACY_ADMISSION_CONTRACT_IDENTITY = "sha256:a3b0f37f05d8df41cd36833c4c790247bd29e1a8a85d9ef5f3b97f3b14cb3f6c"
SHA256_PATTERN = re.compile(r"sha256:[0-9a-f]{64}\Z")
GIT_PATTERN = re.compile(r"[0-9a-f]{40}\Z")
SERIALIZATION = {
    "canonicalization":"UTF-8 JSON, lexicographically sorted keys, minimal separators, literal Unicode",
    "identity_payload":"canonical complete record excluding provenance_record_identity, without trailing newline",
    "final_newline":True,
}
_NETWORK_GUARD_INSTALLED = False


def ensure_network_guard() -> None:
    global _NETWORK_GUARD_INSTALLED
    if not _NETWORK_GUARD_INSTALLED:
        install_network_guard()
        _NETWORK_GUARD_INSTALLED = True


def load_policy_and_bounds() -> tuple[dict[str, Any], dict[str, int]]:
    policy_bytes = (ROOT / "contracts/t1.1/admission-policy-v2.json").read_bytes()
    bounds_bytes = (ROOT / "contracts/t1.1/development-bounds-v2.json").read_bytes()
    parser_bytes = (ROOT / "contracts/t1.1/model-card-parser-v2.json").read_bytes()
    redistribution_bytes = (ROOT / "contracts/t1.1/apache-2.0-redistribution-v2.json").read_bytes()
    apache_license_bytes = (ROOT / "LICENSES/Apache-2.0.txt").read_bytes()
    schema_bytes = (ROOT / "schemas/templarity.template-source-admission.v2.schema.json").read_bytes()
    tree_schema_bytes = (ROOT / "schemas/templarity.repository-tree-evidence.v1.schema.json").read_bytes()
    if (
        sha256_bytes(policy_bytes) != ADMISSION_POLICY_SHA256
        or sha256_bytes(bounds_bytes) != DEVELOPMENT_BOUNDS_SHA256
        or sha256_bytes(parser_bytes) != MODEL_CARD_PARSER_SHA256
        or sha256_bytes(redistribution_bytes) != REDISTRIBUTION_SHA256
        or sha256_bytes(apache_license_bytes) != APACHE_LICENSE_SHA256
        or sha256_bytes(schema_bytes) != ADMISSION_SCHEMA_SHA256
        or sha256_bytes(tree_schema_bytes) != TREE_EVIDENCE_SCHEMA_SHA256
    ):
        raise ContractError("T1.1 admission contract artifact mismatch")
    policy = strict_json_bytes(policy_bytes)
    bounds = strict_json_bytes(bounds_bytes)["admission"]
    require_exact_keys(
        policy,
        {"schema", "semantic_version", "scope", "allowed_spdx_licenses", "license_evidence_kinds", "repository_authority_classifications", "model_card_required_authority", "model_card_path", "model_card_declared_license", "root_license_candidates", "notice_candidate_rules", "excluded_repository_patterns", "qualification_only_exclusion", "license_declaration_rule", "root_license_rule", "human_judgment_rule", "decision_rule", "failure_rule"},
    )
    if (
        policy["schema"] != "templarity.template-source-admission-policy.v2"
        or type(policy["semantic_version"]) is not int
        or policy["semantic_version"] != 2
    ):
        raise ContractError("admission policy identity mismatch")
    authenticate_model_card_parser(strict_json_bytes(parser_bytes))
    redistribution = strict_json_bytes(redistribution_bytes)
    if (
        redistribution.get("spdx_identifier") != "Apache-2.0"
        or redistribution.get("license_text", {}).get("sha256") != APACHE_LICENSE_SHA256.removeprefix("sha256:")
    ):
        raise ContractError("Apache-2.0 redistribution evidence mismatch")
    return policy, bounds


def authenticate_model_card_parser(parser_contract: Any) -> None:
    value = require_exact_keys(
        parser_contract,
        {"schema", "semantic_version", "scope", "library", "yaml_dependency", "installed_source_files", "authoritative_input", "metadata_rules", "primary_documentation"},
    )
    if value["schema"] != "templarity.t1.1-model-card-parser.v2" or value["semantic_version"] != 2:
        raise ContractError("model-card parser contract mismatch")
    try:
        versions_match = (
            metadata.version("huggingface_hub") == value["library"]["version"]
            and metadata.version("PyYAML") == value["yaml_dependency"]["version"]
        )
    except metadata.PackageNotFoundError as error:
        raise ContractError("model-card parser environment mismatch") from error
    if not versions_match:
        raise ContractError("model-card parser environment mismatch")
    package_root = Path(hub_repocard.__file__).resolve().parent
    for item in value["installed_source_files"]:
        path = package_root.parent / item["path"]
        data = read_bounded_file(path, 1048576)
        if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise ContractError("model-card parser implementation mismatch")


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


def require_record_version(record: Any, semantic_version: int) -> None:
    if (
        not isinstance(record, dict)
        or record.get("schema") != f"templarity.template-source-admission.v{semantic_version}"
        or type(record.get("semantic_version")) is not int
        or record["semantic_version"] != semantic_version
    ):
        raise ContractError("admission record version mismatch")


def verify_source(
    source: Any,
    evidence_root: Path,
    source_path: str,
    bounds: dict[str, int],
) -> None:
    if not isinstance(source, dict) or "storage_form" not in source:
        raise ContractError("source storage form missing")
    if source["storage_form"] == "standalone_utf8":
        value = require_exact_keys(
            source,
            {"storage_form", "decoding", "decoded_utf8_bytes", "sha256"},
        )
        if value["decoding"] != "strict_utf8_no_bom_no_normalization":
            raise ContractError("source storage or decoding rule unsupported")
        verify_file_identity(
            evidence_root,
            source_path,
            value["decoded_utf8_bytes"],
            value["sha256"],
            bounds["evidence_file_bytes"],
            utf8=True,
        )
        return
    if source["storage_form"] == "json_string_member":
        value = require_exact_keys(
            source,
            {
                "storage_form", "container_decoding", "container_bytes",
                "container_sha256", "member_selector", "decoded_utf8_bytes",
                "sha256",
            },
        )
        if value["container_decoding"] != "strict_utf8_json_no_bom":
            raise ContractError("source storage or decoding rule unsupported")
        container = verify_file_identity(
            evidence_root,
            source_path,
            value["container_bytes"],
            value["container_sha256"],
            bounds["evidence_file_bytes"],
            utf8=True,
        )
        decoded = strict_json_bytes(
            container,
            maximum_depth=bounds["json_nesting"],
            maximum_nodes=bounds["json_nodes"],
            opaque_numbers=True,
        )
        if not isinstance(decoded, dict):
            raise ContractError("source JSON container must be an object")
        selector = require_exact_keys(value["member_selector"], {"kind", "name"})
        if selector["kind"] != "top_level_member":
            raise ContractError("JSON member selection rule unsupported")
        member_name = require_text(selector["name"], bounds)
        if member_name not in decoded:
            raise ContractError("selected JSON member missing")
        template = decoded[member_name]
        if not isinstance(template, str):
            raise ContractError("selected JSON member must be a string")
        if "\x00" in template:
            raise ContractError("selected JSON member contains NUL")
        template_bytes = template.encode("utf-8")
        if (
            not isinstance(value["decoded_utf8_bytes"], int)
            or isinstance(value["decoded_utf8_bytes"], bool)
            or value["decoded_utf8_bytes"] != len(template_bytes)
        ):
            raise ContractError("decoded template byte count mismatch")
        if require_sha256(value["sha256"]) != sha256_bytes(template_bytes):
            raise ContractError("decoded template digest mismatch")
        return
    raise ContractError("source storage or decoding rule unsupported")


class _UniqueSafeLoader(yaml.SafeLoader):
    """Pinned SafeLoader with fail-closed duplicate mapping keys."""


def _construct_unique_mapping(loader: yaml.SafeLoader, node: yaml.MappingNode, deep: bool = False) -> dict[Any, Any]:
    mapping: dict[Any, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        try:
            duplicate = key in mapping
        except TypeError as error:
            raise ContractError("model-card metadata key invalid") from error
        if duplicate:
            raise ContractError("duplicate model-card metadata key")
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


_UniqueSafeLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    _construct_unique_mapping,
)


def check_model_card_metadata_shape(value: Any, bounds: dict[str, int]) -> None:
    stack: list[tuple[Any, int]] = [(value, 1)]
    seen_containers: set[int] = set()
    nodes = 0
    while stack:
        current, depth = stack.pop()
        nodes += 1
        if nodes > bounds["model_card_metadata_nodes"]:
            raise ContractError("model-card metadata node limit exceeded")
        if depth > bounds["model_card_metadata_nesting"]:
            raise ContractError("model-card metadata nesting limit exceeded")
        if isinstance(current, (dict, list)):
            identity = id(current)
            if identity in seen_containers:
                raise ContractError("model-card metadata aliases are forbidden")
            seen_containers.add(identity)
        if isinstance(current, dict):
            if any(not isinstance(key, str) or "\x00" in key for key in current):
                raise ContractError("model-card metadata key invalid")
            stack.extend((item, depth + 1) for item in current.values())
        elif isinstance(current, list):
            stack.extend((item, depth + 1) for item in current)
        elif isinstance(current, str):
            if "\x00" in current:
                raise ContractError("model-card metadata string invalid")
            try:
                current.encode("utf-8")
            except UnicodeEncodeError as error:
                raise ContractError("model-card metadata string invalid") from error
        elif isinstance(current, float):
            if not math.isfinite(current):
                raise ContractError("model-card metadata number invalid")
        elif not isinstance(current, (int, bool, type(None))):
            raise ContractError("model-card metadata value unsupported")


def parse_model_card(readme_bytes: bytes, bounds: dict[str, int]) -> dict[str, Any]:
    text = strict_utf8(readme_bytes)
    match = hub_repocard.REGEX_YAML_BLOCK.search(text)
    if match is None:
        raise ContractError("model-card metadata missing")
    try:
        raw_metadata = yaml.load(match.group(2), Loader=_UniqueSafeLoader)
    except ContractError:
        raise
    except (yaml.YAMLError, UnicodeError, ValueError, TypeError, RecursionError) as error:
        raise ContractError("model-card metadata malformed") from error
    if not isinstance(raw_metadata, dict):
        raise ContractError("model-card metadata malformed")
    check_model_card_metadata_shape(raw_metadata, bounds)
    try:
        card = ModelCard(text, ignore_metadata_errors=False)
    except (yaml.YAMLError, UnicodeError, ValueError, TypeError, RecursionError) as error:
        raise ContractError("model-card metadata malformed") from error
    parsed = card.data.to_dict()
    if not isinstance(parsed, dict):
        raise ContractError("model-card metadata malformed")
    return parsed


def validate_repository_tree(
    tree_record: Any,
    repository: dict[str, Any],
    evidence_root: Path,
    bounds: dict[str, int],
) -> list[str]:
    evidence = require_exact_keys(tree_record, {"evidence_path", "evidence_bytes", "evidence_sha256"})
    tree_data = verify_file_identity(
        evidence_root,
        evidence["evidence_path"],
        evidence["evidence_bytes"],
        evidence["evidence_sha256"],
        bounds["evidence_file_bytes"],
        utf8=True,
    )
    tree = require_exact_keys(
        strict_json_bytes(tree_data, maximum_depth=bounds["json_nesting"], maximum_nodes=bounds["json_nodes"]),
        {"schema", "repository_url", "revision", "tree_identity", "inventory_scope", "paths"},
    )
    if (
        tree["schema"] != "templarity.repository-tree-evidence.v1"
        or tree["repository_url"] != repository["url"]
        or tree["revision"] != repository["revision"]
        or tree["tree_identity"] != repository["tree_identity"]
    ):
        raise ContractError("repository tree evidence inconsistent")
    if tree["inventory_scope"] != "complete_recursive_tree":
        raise ContractError("repository tree inventory is not complete")
    paths = tree["paths"]
    if (
        not isinstance(paths, list)
        or any(not isinstance(item, str) for item in paths)
        or not paths
        or len(paths) > bounds["json_nodes"]
        or len(set(paths)) != len(paths)
    ):
        raise ContractError("tree evidence path inventory invalid")
    for path in paths:
        require_relative_file(evidence_root, path)
    if repository["source_path"] not in paths:
        raise ContractError("repository tree inventory omits required evidence path")
    return paths


def validate_record(record: Any, evidence_root: Path) -> bytes:
    ensure_network_guard()
    policy, bounds = load_policy_and_bounds()
    required = {
        "schema", "semantic_version", "official_repository", "repository_authority",
        "repository_tree", "source", "license", "license_review",
        "copyright_and_attribution", "notice", "access", "evidence_recording",
        "admission_decision", "reference_profile_identity", "serialization",
        "admission_contract_identity", "redistribution_obligations_identity",
        "provenance_record_identity",
    }
    value = require_exact_keys(record, required)
    checked_json_shape(
        value,
        maximum_depth=bounds["json_nesting"],
        maximum_nodes=bounds["json_nodes"],
    )
    require_record_version(value, 2)
    repository = require_exact_keys(value["official_repository"], {"url", "revision_kind", "revision", "tree_identity", "source_path"})
    url = require_text(repository["url"], bounds)
    try:
        parsed = urlsplit(url)
    except ValueError as error:
        raise ContractError("official repository identity malformed") from error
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

    authority = require_exact_keys(
        value["repository_authority"],
        {"classification", "repository_url", "revision", "reviewed_by", "decision_basis"},
    )
    if authority["classification"] not in policy["repository_authority_classifications"]:
        raise ContractError("repository authority classification invalid")
    if authority["repository_url"] != url or authority["revision"] != repository["revision"]:
        raise ContractError("repository authority evidence inconsistent")
    require_text(authority["reviewed_by"], bounds)
    require_text(authority["decision_basis"], bounds)

    access = require_exact_keys(value["access"], {"classification", "public", "gated"})
    if (
        access["classification"] != "public_ungated"
        or access["public"] is not True
        or access["gated"] is not False
    ):
        raise ContractError("source is not public and ungated")

    verify_source(value["source"], evidence_root, source_path, bounds)
    tree_paths = validate_repository_tree(
        value["repository_tree"], repository, evidence_root, bounds
    )

    review = require_exact_keys(
        value["license_review"],
        {
            "exact_file_coverage_decision", "conflicting_terms_decision",
            "per_file_terms_decision", "reviewed_by", "basis",
        },
    )
    if review["exact_file_coverage_decision"] != "approved":
        raise ContractError("exact-file license coverage not approved")
    if review["conflicting_terms_decision"] != "reviewed_no_conflict":
        raise ContractError("conflicting license terms not cleared")
    if review["per_file_terms_decision"] != "reviewed_no_conflict":
        raise ContractError("per-file license terms not cleared")
    require_text(review["reviewed_by"], bounds)
    require_text(review["basis"], bounds)

    license_value = value["license"]
    if not isinstance(license_value, dict) or "evidence_kind" not in license_value:
        raise ContractError("license evidence kind missing")
    evidence_kind = license_value["evidence_kind"]
    if evidence_kind not in policy["license_evidence_kinds"]:
        raise ContractError("license evidence kind unsupported")
    if evidence_kind == "in_tree_license_file":
        license_record = require_exact_keys(
            license_value,
            {
                "evidence_kind", "spdx_identifier", "evidence_path",
                "evidence_bytes", "evidence_sha256", "coverage_basis",
            },
        )
        verify_file_identity(
            evidence_root,
            license_record["evidence_path"],
            license_record["evidence_bytes"],
            license_record["evidence_sha256"],
            bounds["evidence_file_bytes"],
            utf8=True,
        )
        if license_record["evidence_path"] not in tree_paths:
            raise ContractError("repository tree omits license evidence")
    else:
        license_record = require_exact_keys(
            license_value,
            {
                "evidence_kind", "spdx_identifier", "model_card_path",
                "model_card_bytes", "model_card_sha256", "repository_url",
                "revision", "tree_identity", "declared_license", "coverage_basis",
            },
        )
        if authority["classification"] != policy["model_card_required_authority"]:
            raise ContractError("model-card route requires official publisher authority")
        if (
            license_record["repository_url"] != url
            or license_record["revision"] != repository["revision"]
            or license_record["tree_identity"] != repository["tree_identity"]
        ):
            raise ContractError("model-card repository identity inconsistent")
        if license_record["model_card_path"] != policy["model_card_path"]:
            raise ContractError("model-card path mismatch")
        if license_record["model_card_path"] not in tree_paths:
            raise ContractError("repository tree omits model-card evidence")
        root_candidates = policy["root_license_candidates"]
        if (
            not isinstance(root_candidates, list)
            or not 1 <= len(root_candidates) <= bounds["root_license_candidates"]
            or any(not isinstance(item, str) for item in root_candidates)
        ):
            raise ContractError("root license candidate policy invalid")
        if any(candidate in tree_paths for candidate in root_candidates):
            raise ContractError("root license candidate forbids model-card route")
        model_card_bytes = verify_file_identity(
            evidence_root,
            license_record["model_card_path"],
            license_record["model_card_bytes"],
            license_record["model_card_sha256"],
            bounds["model_card_utf8_bytes"],
            utf8=True,
        )
        metadata_value = parse_model_card(model_card_bytes, bounds)
        if "license" not in metadata_value:
            raise ContractError("model-card license metadata missing")
        if not isinstance(metadata_value["license"], str):
            raise ContractError("model-card license metadata must be a string")
        declared_license = metadata_value["license"]
        if declared_license != policy["model_card_declared_license"]:
            raise ContractError("model-card license is outside the allowlist")
        if license_record["declared_license"] != declared_license:
            raise ContractError("recorded model-card license inconsistent")
        if "license_name" in metadata_value:
            raise ContractError("model-card license_name conflicts with standard license")
        if "license_link" in metadata_value:
            raise ContractError("model-card license_link conflicts with standard license")

    license_id = require_text(license_record["spdx_identifier"], bounds)
    if license_id not in policy["allowed_spdx_licenses"]:
        raise ContractError("license is outside the allowlist")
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
        if notice["path"] not in tree_paths:
            raise ContractError("repository tree omits NOTICE evidence")
        require_text(notice["handling"], bounds)
    elif notice["status"] == "authenticated_absence":
        require_exact_keys(notice, {"status", "notice_candidate_rule", "checked_notice_paths", "basis"})
        candidate_rule = notice["notice_candidate_rule"]
        candidate_rules = policy["notice_candidate_rules"]
        if (
            not isinstance(candidate_rule, str)
            or not isinstance(candidate_rules, dict)
            or candidate_rule not in candidate_rules
        ):
            raise ContractError("notice candidate rule mismatch")
        checked = notice["checked_notice_paths"]
        if (
            not isinstance(checked, list)
            or any(not isinstance(item, str) for item in checked)
            or not 1 <= len(checked) <= bounds["checked_notice_paths"]
            or len(set(checked)) != len(checked)
        ):
            raise ContractError("checked notice path set invalid")
        for checked_path in checked:
            require_relative_file(evidence_root, checked_path)
            if checked_path in tree_paths:
                raise ContractError("explicit notice absence contradicts tree evidence")
        if checked != candidate_rules[candidate_rule]:
            raise ContractError("notice candidate rule mismatch")
        require_text(notice["basis"], bounds)
    else:
        raise ContractError("notice decision invalid")

    recording = require_exact_keys(value["evidence_recording"], {"recorded_by", "mechanical_scope"})
    if recording != {"recorded_by":"templarity-admission-tool-v2", "mechanical_scope":"local exact-byte, path, parser, access, allowlist, authority-record, human-decision, and record-consistency checks only"}:
        raise ContractError("mechanical evidence scope mismatch")
    decision = require_exact_keys(value["admission_decision"], {"decision", "policy_judgment", "legal_judgment_source"})
    if decision["decision"] != "admitted":
        raise ContractError("source is not explicitly admitted")
    require_text(decision["policy_judgment"], bounds)
    if decision["legal_judgment_source"] != "explicit human record; never inferred mechanically from repository metadata":
        raise ContractError("legal or policy judgment source missing")
    if value["reference_profile_identity"] != PROFILE_ID:
        raise ContractError("unsupported reference profile identity")
    if value["admission_contract_identity"] != ADMISSION_CONTRACT_IDENTITY:
        raise ContractError("admission contract identity mismatch")
    if value["redistribution_obligations_identity"] != REDISTRIBUTION_SHA256:
        raise ContractError("redistribution obligations identity mismatch")
    serialization = require_exact_keys(
        value["serialization"],
        {"canonicalization", "identity_payload", "final_newline"},
    )
    if (
        serialization["canonicalization"] != SERIALIZATION["canonicalization"]
        or serialization["identity_payload"] != SERIALIZATION["identity_payload"]
        or serialization["final_newline"] is not True
    ):
        raise ContractError("serialization contract mismatch")
    expected_identity = sha256_bytes(identity_payload(value))
    if require_sha256(value["provenance_record_identity"]) != expected_identity:
        raise ContractError("provenance record identity mismatch")
    canonical = canonical_json_bytes(value, newline=True)
    if len(canonical) > bounds["record_json_bytes"]:
        raise ContractError("canonical admission record byte limit exceeded")
    return canonical


def publish_record(
    record: Any,
    evidence_root: Path,
    output: Path,
    *,
    qualification_fail_after_bytes: int | None = None,
    qualification_fail_after_link: bool = False,
    qualification_output_device: int | None = None,
) -> bytes:
    canonical = validate_record(record, evidence_root)
    if output.exists():
        raise ContractError("publication target already exists")
    scratch_parent = (Path.home() / "tmp").resolve()
    scratch_parent.mkdir(parents=True, exist_ok=True)
    staging_root = require_scratch_root(
        Path(tempfile.mkdtemp(prefix="templarity-t1.1-publication-", dir=scratch_parent))
    )
    staging = staging_root / "admission-record.json"
    descriptor: int | None = None
    linked = False
    try:
        output_device = output.parent.stat().st_dev
        if qualification_output_device is not None:
            output_device = qualification_output_device
        if staging_root.stat().st_dev != output_device:
            raise ContractError("publication requires scratch and output on the same filesystem")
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
        if qualification_fail_after_link:
            raise OSError("injected post-link publication failure")
        directory = os.open(output.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
        return canonical
    except ContractError:
        raise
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
    parser.add_argument("--record", type=Path)
    parser.add_argument("--evidence-root", type=Path)
    parser.add_argument("--publish", type=Path)
    parser.add_argument("--self-test-network-guard", action="store_true")
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    ensure_network_guard()
    try:
        if args.self_test_network_guard:
            if args.record is not None or args.evidence_root is not None or not exercise_network_guard():
                raise ContractError("network guard self-test failed")
            sys.stdout.write("PASS: admission network operation rejected\n")
            return
        if args.record is None or args.evidence_root is None:
            raise ContractError("record and evidence root are required")
        bounds = load_policy_and_bounds()[1]
        record = strict_json_bytes(
            read_bounded_file(args.record, bounds["record_json_bytes"]),
            maximum_depth=bounds["json_nesting"],
            maximum_nodes=bounds["json_nodes"],
        )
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
