"""Publish the closed development-only T1.4 registry-candidate package."""

from __future__ import annotations

import argparse
import ctypes
from dataclasses import dataclass
import errno
import hashlib
import os
from pathlib import Path
import shutil
import sys
import tempfile
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "t1_1"))

from common import (  # type: ignore[import-not-found]
    ContractError,
    canonical_json_bytes,
    checked_json_shape,
    install_network_guard,
    read_bounded_file,
    require_relative_file,
    sha256_bytes,
    strict_json_bytes,
)
import reference_runner  # type: ignore[import-not-found]


ROOT = Path(__file__).resolve().parents[2]
PROFILE = "hf-transformers-b3a36037-cpython314-jinja316-v1"
CONTRACT_PATHS = (
    "contracts/t1.4/bounds.json",
    "contracts/t1.4/registry-candidate-policy-v1.json",
    "schemas/templarity.t1.4-registry-candidate.v1.schema.json",
    "schemas/templarity.t1.4-package-manifest.v1.schema.json",
    "schemas/templarity.t1.4-observation.v1.schema.json",
    "schemas/templarity.t1.4-reproducibility-report.v1.schema.json",
    "tools/t1_4/publish_registry_candidate.py",
)
PACKAGE_PATHS = (
    "fixtures/t1.4/registry-candidate.json",
    "fixtures/t1.4/package-manifest.json",
)
BOOTSTRAP_FILE_BYTES = 64 * 1024
BOOTSTRAP_AGGREGATE_BYTES = 64 * 1024


@dataclass(frozen=True)
class AuthenticatedContext:
    root: Path
    bounds: dict[str, Any]
    policy: dict[str, Any]
    contract_identity: str
    publisher_tool_identity: str
    compatibility_profile: str
    profile_identity: str
    environment_lock_identity: str
    upstream_identities: dict[str, str]
    candidate_group: dict[str, Any]
    reports: tuple[dict[str, Any], ...]
    normalizer_contract: dict[str, Any]


@dataclass(frozen=True)
class GeneratedPackage:
    context: AuthenticatedContext
    candidate: dict[str, Any]
    package_manifest: dict[str, Any]
    artifacts: dict[str, bytes]


class InvocationReader:
    """Read each directly consumed repository artifact at most once."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.seen: set[str] = set()
        self.total_bytes = 0
        self.aggregate_maximum = BOOTSTRAP_AGGREGATE_BYTES
        self.bootstrap = True

    def set_authenticated_aggregate_maximum(self, maximum: int) -> None:
        if type(maximum) is not int or maximum < self.total_bytes:
            raise ContractError("aggregate input byte limit exceeded")
        self.aggregate_maximum = maximum
        self.bootstrap = False

    def read(self, relative: str, maximum: int | None = None) -> bytes:
        if relative in self.seen:
            raise ContractError("repository artifact read more than once")
        path = require_relative_file(self.root, relative)
        remaining = self.aggregate_maximum - self.total_bytes
        ceiling = min(remaining, BOOTSTRAP_FILE_BYTES) if self.bootstrap else remaining
        if maximum is not None:
            if type(maximum) is not int or maximum < 0:
                raise ContractError("invalid repository artifact byte limit")
            ceiling = min(ceiling, maximum)
        data = read_bounded_file(path, ceiling)
        self.seen.add(relative)
        self.total_bytes += len(data)
        return data


def require_environment() -> None:
    if (
        os.environ.get("LC_ALL") != "C"
        or os.environ.get("TZ") != "UTC"
        or os.environ.get("PYTHONDONTWRITEBYTECODE") != "1"
        or os.environ.get("PYTHONHASHSEED") not in {"1", "987654"}
    ):
        raise ContractError("publication locale, timezone, bytecode, and hash seed must be fixed")


def require_maximum(actual: int, maximum: int, message: str) -> None:
    if actual > maximum:
        raise ContractError(message)


def _manifest_entry(value: Any, path_limit: int, *, closed: bool = False) -> dict[str, Any]:
    if (
        not isinstance(value, dict)
        or not {"path", "bytes", "sha256"} <= set(value)
        or (closed and set(value) != {"path", "bytes", "sha256"})
        or not isinstance(value.get("path"), str)
        or type(value.get("bytes")) is not int
        or value["bytes"] < 0
        or not isinstance(value.get("sha256"), str)
        or len(value["sha256"]) != 64
        or any(character not in "0123456789abcdef" for character in value["sha256"])
    ):
        raise ContractError("invalid manifest entry")
    require_maximum(len(value["path"].encode("utf-8")), path_limit, "manifest path byte limit exceeded")
    return value


def _parse_json(data: bytes, bounds: dict[str, Any]) -> Any:
    return strict_json_bytes(data, maximum_depth=bounds["json_depth"], maximum_nodes=bounds["json_nodes"])


def _verify_expected_bytes(data: bytes, expected: dict[str, Any]) -> None:
    if len(data) != expected["bytes"] or hashlib.sha256(data).hexdigest() != expected["sha256"]:
        raise ContractError("retained artifact identity mismatch")


def authenticate_contract(root: Path, reader: InvocationReader) -> tuple[dict[str, Any], dict[str, bytes], str, str]:
    manifest_data = reader.read("contracts/t1.4/contract-manifest.json")
    manifest = strict_json_bytes(manifest_data)
    if manifest.get("schema") != "templarity.t1.4-contract-manifest.v1" or manifest.get("semantic_version") != 1:
        raise ContractError("T1.4 contract manifest version mismatch")
    entries = manifest.get("artifacts")
    if not isinstance(entries, list) or len(entries) != 7:
        raise ContractError("T1.4 contract manifest inventory mismatch")
    artifact_bytes: dict[str, bytes] = {}
    paths: list[str] = []
    for raw_entry in entries:
        entry = _manifest_entry(raw_entry, 160, closed=True)
        paths.append(entry["path"])
        data = reader.read(entry["path"], entry["bytes"])
        _verify_expected_bytes(data, entry)
        artifact_bytes[entry["path"]] = data
    if tuple(paths) != CONTRACT_PATHS or len(set(paths)) != len(paths):
        raise ContractError("T1.4 contract manifest inventory mismatch")
    listing = b"".join((entry["path"] + "\0" + entry["sha256"] + "\n").encode("utf-8") for entry in entries)
    contract_identity = sha256_bytes(listing)
    if manifest.get("contract_identity") != contract_identity:
        raise ContractError("T1.4 aggregate contract identity mismatch")
    publisher_entry = next(entry for entry in entries if entry["path"] == "tools/t1_4/publish_registry_candidate.py")
    return manifest, artifact_bytes, contract_identity, "sha256:" + publisher_entry["sha256"]


def _validate_manifest_paths(root: Path, artifacts: Any, bounds: dict[str, Any]) -> list[dict[str, Any]]:
    if not isinstance(artifacts, list):
        raise ContractError("manifest artifact inventory is not an array")
    require_maximum(len(artifacts), bounds["manifest_artifacts"], "manifest artifact count limit exceeded")
    result: list[dict[str, Any]] = []
    paths: list[str] = []
    for raw in artifacts:
        entry = _manifest_entry(raw, bounds["manifest_path_utf8_bytes"])
        require_relative_file(root, entry["path"])
        paths.append(entry["path"])
        result.append(entry)
    if len(paths) != len(set(paths)):
        raise ContractError("duplicate manifest path")
    return result


def _verify_record_identity(value: dict[str, Any], field: str) -> None:
    payload = {key: item for key, item in value.items() if key != field}
    if value.get(field) != sha256_bytes(canonical_json_bytes(payload, newline=False)):
        raise ContractError("record identity mismatch")


def authenticate_inputs(
    root: Path,
    reader: InvocationReader,
    bounds: dict[str, Any],
    policy: dict[str, Any],
) -> tuple[dict[str, str], dict[str, Any], tuple[dict[str, Any], ...], dict[str, Any]]:
    frozen = policy["frozen_inputs"]
    upstream_data: dict[str, bytes] = {}
    ordered = [
        frozen["t1_3_contract_manifest"], frozen["t1_3_fixture_manifest"],
        frozen["t1_3_qualification_manifest"], frozen["t1_3_candidate_group"],
        *policy["analysis_reports"], frozen["normalizer_manifest"],
        frozen["normalizer_contract"], frozen["capability_manifest"], frozen["capability_bits"],
    ]
    if len(ordered) != bounds["upstream_files"] or len({item["path"] for item in ordered}) != len(ordered):
        raise ContractError("upstream file inventory mismatch")
    for expected in ordered:
        data = reader.read(expected["path"], expected["bytes"])
        _verify_expected_bytes(data, expected)
        upstream_data[expected["path"]] = data

    t13_contract = _parse_json(upstream_data[frozen["t1_3_contract_manifest"]["path"]], bounds)
    contract_entries = _validate_manifest_paths(root, t13_contract.get("artifacts"), bounds)
    listing = b"".join((item["path"] + "\0" + item["sha256"] + "\n").encode("utf-8") for item in contract_entries)
    if t13_contract.get("contract_identity") != sha256_bytes(listing) or t13_contract["contract_identity"] != frozen["t1_3_contract_manifest"]["contract_identity"]:
        raise ContractError("T1.3 contract identity mismatch")

    fixture_manifest = _parse_json(upstream_data[frozen["t1_3_fixture_manifest"]["path"]], bounds)
    fixture_entries = _validate_manifest_paths(root, fixture_manifest.get("artifacts"), bounds)
    fixture_by_path = {item["path"]: item for item in fixture_entries}
    qualification_manifest = _parse_json(upstream_data[frozen["t1_3_qualification_manifest"]["path"]], bounds)
    _validate_manifest_paths(root, qualification_manifest.get("artifacts"), bounds)

    group = _parse_json(upstream_data[frozen["t1_3_candidate_group"]["path"]], bounds)
    _verify_record_identity(group, "record_identity")
    if group["record_identity"] != frozen["t1_3_candidate_group"]["record_identity"]:
        raise ContractError("T1.3 candidate-group identity mismatch")
    group_entry = fixture_by_path.get(frozen["t1_3_candidate_group"]["path"])
    if group_entry != {key: frozen["t1_3_candidate_group"][key] for key in ("path", "bytes", "sha256")}:
        raise ContractError("T1.3 candidate-group manifest correlation mismatch")

    reports: list[dict[str, Any]] = []
    for expected in policy["analysis_reports"]:
        if fixture_by_path.get(expected["path"]) != expected:
            raise ContractError("T1.3 analysis-report manifest correlation mismatch")
        report = _parse_json(upstream_data[expected["path"]], bounds)
        _verify_record_identity(report, "report_identity")
        reports.append(report)

    normalizer_manifest = _parse_json(upstream_data[frozen["normalizer_manifest"]["path"]], bounds)
    normalizer_entries = _validate_manifest_paths(root, normalizer_manifest.get("artifacts"), bounds)
    expected_normalizer = frozen["normalizer_contract"]
    if not any({key: item[key] for key in ("path", "bytes", "sha256")} == {key: expected_normalizer[key] for key in ("path", "bytes", "sha256")} for item in normalizer_entries):
        raise ContractError("normalizer contract manifest correlation mismatch")
    normalizer_contract = _parse_json(upstream_data[expected_normalizer["path"]], bounds)
    if sha256_bytes(upstream_data[expected_normalizer["path"]]) != expected_normalizer["identity"]:
        raise ContractError("normalizer contract identity mismatch")

    capability_manifest = _parse_json(upstream_data[frozen["capability_manifest"]["path"]], bounds)
    capability_entries = _validate_manifest_paths(root, capability_manifest.get("artifacts"), bounds)
    expected_bits = frozen["capability_bits"]
    if not any({key: item[key] for key in ("path", "bytes", "sha256")} == expected_bits for item in capability_entries):
        raise ContractError("capability contract manifest correlation mismatch")
    capability_bits = _parse_json(upstream_data[expected_bits["path"]], bounds)
    known_capabilities = {item["name"] for item in capability_bits["capabilities"]}
    tuples = group["requirements_context"]["renderer_derived_capability_sets"]
    if any(not set(item) <= known_capabilities for item in tuples):
        raise ContractError("unknown exercised capability")

    identities = {
        "contract_identity": t13_contract["contract_identity"],
        "contract_manifest_sha256": frozen["t1_3_contract_manifest"]["sha256"],
        "fixture_manifest_sha256": frozen["t1_3_fixture_manifest"]["sha256"],
        "qualification_manifest_sha256": frozen["t1_3_qualification_manifest"]["sha256"],
        "candidate_group_identity": group["record_identity"],
        "candidate_group_sha256": frozen["t1_3_candidate_group"]["sha256"],
    }
    return identities, group, tuple(reports), normalizer_contract


def _require_all_strings(value: Any, maximum: int) -> None:
    stack = [value]
    while stack:
        current = stack.pop()
        if isinstance(current, str):
            require_maximum(len(current.encode("utf-8")), maximum, "string byte limit exceeded")
        elif isinstance(current, dict):
            stack.extend(current.keys())
            stack.extend(current.values())
        elif isinstance(current, list):
            stack.extend(current)


def create_context(root: Path = ROOT) -> AuthenticatedContext:
    require_environment()
    reader = InvocationReader(root)
    _manifest, contract_artifacts, contract_identity, tool_identity = authenticate_contract(root, reader)
    bounds = strict_json_bytes(contract_artifacts["contracts/t1.4/bounds.json"])
    if bounds.get("schema") != "templarity.t1.4-development-bounds.v1" or bounds.get("contract_artifacts") != len(CONTRACT_PATHS):
        raise ContractError("T1.4 bounds contract mismatch")
    reader.set_authenticated_aggregate_maximum(bounds["aggregate_input_bytes"])
    policy = strict_json_bytes(contract_artifacts["contracts/t1.4/registry-candidate-policy-v1.json"])
    if policy.get("schema") != "templarity.t1.4-registry-candidate-policy.v1" or policy.get("semantic_version") != 1:
        raise ContractError("T1.4 candidate policy mismatch")
    reference_runner.verify_environment()
    upstream, group, reports, normalizer_contract = authenticate_inputs(root, reader, bounds, policy)
    require_maximum(reader.total_bytes, bounds["aggregate_input_bytes"], "aggregate input byte limit exceeded")
    checked_json_shape(policy, maximum_depth=bounds["json_depth"], maximum_nodes=bounds["json_nodes"])
    _require_all_strings(policy, bounds["string_utf8_bytes"])
    if group["requirements_context"]["compatibility_profile"] != PROFILE:
        raise ContractError("candidate compatibility profile mismatch")
    first_environment = reports[0]["analysis_environment"]
    if any(report["analysis_environment"] != first_environment for report in reports):
        raise ContractError("analysis environment mismatch")
    return AuthenticatedContext(
        root=root, bounds=bounds, policy=policy, contract_identity=contract_identity,
        publisher_tool_identity=tool_identity, compatibility_profile=PROFILE,
        profile_identity=first_environment["profile_identity"],
        environment_lock_identity=first_environment["reference_environment_identity"],
        upstream_identities=upstream, candidate_group=group, reports=reports,
        normalizer_contract=normalizer_contract,
    )


def make_candidate(context: AuthenticatedContext) -> dict[str, Any]:
    group = context.candidate_group
    reports_by_path = {path: report for path, report in zip((item["path"] for item in context.policy["analysis_reports"]), context.reports)}
    members = group["members"]
    if len(members) != context.bounds["provenance_members"]:
        raise ContractError("provenance member count mismatch")
    if len({(item["repository_url"], item["revision"], item["source_path"]) for item in members}) != len(members):
        raise ContractError("duplicate future lookup provenance")
    surfaces = []
    candidate_members = []
    for member in members:
        report = reports_by_path.get(member["analysis_report_path"])
        if report is None or report["report_identity"] != member["analysis_report_identity"] or report["source"]["slug"] != member["slug"]:
            raise ContractError("analysis report member correlation mismatch")
        expected_canonical = {
            key: group["canonicalization"][key]
            for key in ("ast_root_identity", "canonical_identity", "canonicalizer_identity", "canonicalizer_version")
        }
        expected_canonical["canonical_preimage_schema"] = "templarity.t1.3-canonical-ast.v1"
        if (
            report["canonicalization"] != expected_canonical
            or report["analysis_environment"]["parser_identity"] != group["canonicalization"]["parser_identity"]
            or report["source"]["raw_identity"] != group["canonicalization"]["raw_identity"]
        ):
            raise ContractError("analysis canonicalization correlation mismatch")
        if report["requirements_context"] != group["requirements_context"]:
            raise ContractError("analysis requirements correlation mismatch")
        surfaces.append(report["ast_surface"])
        candidate_members.append({
            "slug": member["slug"], "repository_url": member["repository_url"],
            "revision": member["revision"], "tree_identity": member["tree_identity"],
            "source_path": member["source_path"], "source_container_identity": member["source_container_identity"],
            "admission_record_identity": member["admission_record_identity"],
            "analysis_report": {"path": member["analysis_report_path"], "identity": member["analysis_report_identity"]},
            "oracle_record": {"path": member["oracle_record_path"], "identity": member["oracle_record_identity"]},
        })
    if any(surface != surfaces[0] for surface in surfaces[1:]):
        raise ContractError("analysis surface mismatch")
    tuples = group["requirements_context"]["renderer_derived_capability_sets"]
    require_maximum(len(tuples), context.bounds["capability_tuples"], "capability tuple count limit exceeded")
    if any(len(item) > context.bounds["capabilities_per_tuple"] for item in tuples):
        raise ContractError("capabilities per tuple limit exceeded")
    canonicalization = group["canonicalization"]
    direct = surfaces[0]
    candidate = {
        "schema": "templarity.t1.4-registry-candidate.v1", "semantic_version": 1,
        "package_semantic_version": context.policy["package_semantic_version"],
        "scope": context.policy["scope"], "serialization": context.policy["serialization"],
        "publication_state": context.policy["candidate_state"],
        "requirements": {
            "compatibility_profile": group["requirements_context"]["compatibility_profile"],
            "render_input_normalizer_identity": group["requirements_context"]["render_input_normalizer_identity"],
            "normalizer_contract": context.policy["frozen_inputs"]["normalizer_contract"],
            "processor_identity": group["requirements_context"]["processor_identity"],
        },
        "identity_evidence": {
            "raw_identity": canonicalization["raw_identity"], "canonical_identity": canonicalization["canonical_identity"],
            "canonicalizer_version": canonicalization["canonicalizer_version"], "canonicalizer_identity": canonicalization["canonicalizer_identity"],
            "parser_identity": canonicalization["parser_identity"], "ast_root_identity": canonicalization["ast_root_identity"],
            "t1_3_candidate_group_identity": group["record_identity"],
        },
        "capability_evidence": {"kind": "renderer_derived_exercised_tuples_only", "tuples": tuples, "supported_capabilities_claim": "none"},
        "template_surface_observation": {
            "kind": "authenticated_t1_3_direct_observation",
            "analysis_report_paths": [item["analysis_report_path"] for item in members],
            "node_count": direct["node_count"], "maximum_node_depth": direct["maximum_node_depth"],
            "node_type_counts": direct["node_type_counts"], "special_token_occurrences": direct["special_token_occurrences"],
            "call_occurrences": direct["call_occurrences"], "derived_unique_filters": direct["derived_unique_filters"],
            "derived_unique_tests": direct["derived_unique_tests"], "unsupported_surface": direct["unsupported_surface"],
            "unresolved_surface": direct["unresolved_surface"], "native_requirement_interpretation": "not_established",
        },
        "equivalence_evidence": {
            "capture_plan_path": group["equivalence_evidence"]["capture_plan_path"],
            "capture_plan_identity": group["equivalence_evidence"]["capture_plan_identity"],
            "equivalence_report_path": group["equivalence_evidence"]["equivalence_report_path"],
            "equivalence_report_identity": group["equivalence_evidence"]["equivalence_report_identity"],
            "exercised_case_count": len(group["equivalence_evidence"]["exercised_case_ids"]),
            "oracle_outcome_count": group["equivalence_evidence"]["oracle_outcome_count"],
            "result": group["equivalence_evidence"]["result"], "scope_limit": group["equivalence_evidence"]["scope_limit"],
        },
        "provenance_members": candidate_members, "limitations": context.policy["limitations"],
        "record_identity": "sha256:" + "0" * 64,
    }
    candidate["record_identity"] = sha256_bytes(canonical_json_bytes({key: value for key, value in candidate.items() if key != "record_identity"}, newline=False))
    checked_json_shape(candidate, maximum_depth=context.bounds["json_depth"], maximum_nodes=context.bounds["json_nodes"])
    _require_all_strings(candidate, context.bounds["string_utf8_bytes"])
    return candidate


def make_package_manifest(context: AuthenticatedContext, candidate: dict[str, Any], candidate_bytes: bytes) -> dict[str, Any]:
    require_maximum(1, context.bounds["registry_candidate_entries"], "registry candidate entry count limit exceeded")
    manifest = {
        "schema": "templarity.t1.4-package-manifest.v1", "semantic_version": 1,
        "package_semantic_version": context.policy["package_semantic_version"], "scope": context.policy["scope"],
        "serialization": context.policy["serialization"], "registry_candidate_entries": 1,
        "provenance_members": len(candidate["provenance_members"]),
        "artifacts": [{"path": PACKAGE_PATHS[0], "bytes": len(candidate_bytes), "sha256": hashlib.sha256(candidate_bytes).hexdigest(), "record_identity": candidate["record_identity"]}],
        "package_identity": "sha256:" + "0" * 64,
    }
    manifest["package_identity"] = sha256_bytes(canonical_json_bytes({key: value for key, value in manifest.items() if key != "package_identity"}, newline=False))
    return manifest


def generate_package(root: Path = ROOT) -> GeneratedPackage:
    context = create_context(root)
    candidate = make_candidate(context)
    candidate_bytes = canonical_json_bytes(candidate, newline=True)
    require_maximum(len(candidate_bytes), context.bounds["candidate_json_bytes"], "candidate JSON byte limit exceeded")
    manifest = make_package_manifest(context, candidate, candidate_bytes)
    checked_json_shape(manifest, maximum_depth=context.bounds["json_depth"], maximum_nodes=context.bounds["json_nodes"])
    _require_all_strings(manifest, context.bounds["string_utf8_bytes"])
    manifest_bytes = canonical_json_bytes(manifest, newline=True)
    require_maximum(len(manifest_bytes), context.bounds["package_manifest_json_bytes"], "package manifest JSON byte limit exceeded")
    artifacts = {PACKAGE_PATHS[0]: candidate_bytes, PACKAGE_PATHS[1]: manifest_bytes}
    require_maximum(sum(map(len, artifacts.values())), context.bounds["publication_directory_bytes"], "publication directory byte limit exceeded")
    return GeneratedPackage(context, candidate, manifest, artifacts)


def _rename_noreplace(source: Path, destination: Path) -> None:
    libc = ctypes.CDLL(None, use_errno=True)
    try:
        renameat2 = libc.renameat2
    except AttributeError as error:
        raise ContractError("atomic no-replace publication unavailable") from error
    renameat2.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    renameat2.restype = ctypes.c_int
    if renameat2(-100, os.fsencode(source), -100, os.fsencode(destination), 1) != 0:
        value = ctypes.get_errno()
        if value == errno.EEXIST:
            raise ContractError("registry-candidate output already exists")
        raise ContractError(f"atomic no-replace publication failed: errno {value}")


def publish_artifacts(artifacts: dict[str, bytes], output: Path, maximum: int, after_preflight: Callable[[], None] | None = None) -> None:
    allowed = (Path.home() / "tmp").resolve()
    destination = output.resolve(strict=False)
    if destination == allowed or not destination.is_relative_to(allowed):
        raise ContractError("publication destination must be below ~/tmp")
    if output.exists():
        raise ContractError("registry-candidate output already exists")
    output.parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="templarity-t1.4-publication-", dir=allowed))
    stage = work / "package"
    try:
        for relative, data in artifacts.items():
            target = stage / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            target.chmod(0o644)
        for directory in sorted((path for path in stage.rglob("*") if path.is_dir()), reverse=True):
            directory.chmod(0o755)
        stage.chmod(0o755)
        files = sorted(path for path in stage.rglob("*") if path.is_file())
        require_maximum(sum(path.stat().st_size for path in files), maximum, "publication directory byte limit exceeded")
        if after_preflight is not None:
            after_preflight()
        _rename_noreplace(stage, output)
    finally:
        shutil.rmtree(work)


def publish_registry_candidate(output: Path, root: Path = ROOT, after_preflight: Callable[[], None] | None = None) -> GeneratedPackage:
    package = generate_package(root)
    publish_artifacts(package.artifacts, output, package.context.bounds["publication_directory_bytes"], after_preflight)
    return package


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    install_network_guard()
    try:
        package = publish_registry_candidate(args.output)
        print(f"PASS: candidate {package.candidate['record_identity']} published without dispatch authority")
    except ContractError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(2) from None


if __name__ == "__main__":
    main()
