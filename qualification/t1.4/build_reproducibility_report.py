"""Build the T1.4 report from exactly four normalized positive observations."""

from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import sys
import tempfile
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "t1_4"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "t1_1"))

from common import ContractError, canonical_json_bytes, install_network_guard, read_bounded_file, require_exact_keys, sha256_bytes, strict_json_bytes  # type: ignore[import-not-found]
import publish_registry_candidate as publisher  # type: ignore[import-not-found]


ROOT = Path(__file__).resolve().parents[2]
CONFIGURATIONS = (("A", "1"), ("A", "987654"), ("B", "1"), ("B", "987654"))
OBSERVATION_PATHS = {
    ("A", "1"): "qualification/t1.4/observations/environment-a-seed-1.json",
    ("A", "987654"): "qualification/t1.4/observations/environment-a-seed-987654.json",
    ("B", "1"): "qualification/t1.4/observations/environment-b-seed-1.json",
    ("B", "987654"): "qualification/t1.4/observations/environment-b-seed-987654.json",
}


def _identity(value: dict[str, Any], field: str) -> str:
    payload = {key: item for key, item in value.items() if key != field}
    observed = sha256_bytes(canonical_json_bytes(payload, newline=False))
    if value.get(field) != observed:
        raise ContractError("observation identity mismatch")
    return observed


def _sha256_identity(value: Any, name: str) -> str:
    if (
        not isinstance(value, str)
        or len(value) != 71
        or not value.startswith("sha256:")
        or any(character not in "0123456789abcdef" for character in value[7:])
    ):
        raise ContractError(f"invalid {name}")
    return value


def _sha256_digest(value: Any, name: str) -> str:
    if (
        not isinstance(value, str)
        or len(value) != 64
        or any(character not in "0123456789abcdef" for character in value)
    ):
        raise ContractError(f"invalid {name}")
    return value


def _validate_observation(value: Any, data: bytes) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ContractError("observation must be an object")
    require_exact_keys(value, {
        "schema", "semantic_version", "environment_slot", "python_hash_seed",
        "compatibility_profile", "profile_identity", "environment_lock_identity",
        "t1_4_contract_identity", "publisher_tool_identity", "authenticated_t1_3_inputs",
        "artifacts", "execution", "result", "observation_identity",
    })
    if data != canonical_json_bytes(value, newline=True):
        raise ContractError("observation is not canonical JSON with one final newline")
    if (
        value["schema"] != "templarity.t1.4-observation.v1"
        or type(value["semantic_version"]) is not int
        or value["semantic_version"] != 1
        or not isinstance(value["environment_slot"], str)
        or not isinstance(value["python_hash_seed"], str)
        or not isinstance(value["compatibility_profile"], str)
        or value["result"] != "pass"
    ):
        raise ContractError("failed or unknown observation")
    for name in (
        "profile_identity", "environment_lock_identity", "t1_4_contract_identity",
        "publisher_tool_identity", "observation_identity",
    ):
        _sha256_identity(value[name], name)
    upstream = value["authenticated_t1_3_inputs"]
    if not isinstance(upstream, dict):
        raise ContractError("authenticated T1.3 inputs must be an object")
    require_exact_keys(upstream, {
        "contract_identity", "contract_manifest_sha256", "fixture_manifest_sha256",
        "qualification_manifest_sha256", "candidate_group_identity", "candidate_group_sha256",
    })
    for name in ("contract_identity", "candidate_group_identity"):
        _sha256_identity(upstream[name], name)
    for name in (
        "contract_manifest_sha256", "fixture_manifest_sha256", "qualification_manifest_sha256",
        "candidate_group_sha256",
    ):
        _sha256_digest(upstream[name], name)
    artifacts = value["artifacts"]
    if not isinstance(artifacts, list) or len(artifacts) != 2:
        raise ContractError("observation artifact inventory mismatch")
    for artifact in artifacts:
        if not isinstance(artifact, dict):
            raise ContractError("observation artifact must be an object")
        require_exact_keys(artifact, {"path", "bytes", "sha256", "semantic_identity"})
        if (
            not isinstance(artifact["path"], str)
            or type(artifact["bytes"]) is not int
            or artifact["bytes"] < 0
            or not isinstance(artifact["sha256"], str)
            or len(artifact["sha256"]) != 64
            or any(character not in "0123456789abcdef" for character in artifact["sha256"])
        ):
            raise ContractError("invalid observation artifact")
        _sha256_identity(artifact["semantic_identity"], "artifact semantic identity")
    execution = value["execution"]
    if not isinstance(execution, dict):
        raise ContractError("observation execution must be an object")
    require_exact_keys(execution, {"offline", "network_rejected", "serialization", "publication"})
    if type(execution["offline"]) is not bool or type(execution["network_rejected"]) is not bool:
        raise ContractError("observation execution booleans are invalid")
    if not isinstance(execution["serialization"], str) or not isinstance(execution["publication"], str):
        raise ContractError("observation execution strings are invalid")
    return value


def _expected_artifacts(package: publisher.GeneratedPackage) -> list[dict[str, Any]]:
    return [
        {
            "path": publisher.PACKAGE_PATHS[0],
            "bytes": len(package.artifacts[publisher.PACKAGE_PATHS[0]]),
            "sha256": hashlib.sha256(package.artifacts[publisher.PACKAGE_PATHS[0]]).hexdigest(),
            "semantic_identity": package.candidate["record_identity"],
        },
        {
            "path": publisher.PACKAGE_PATHS[1],
            "bytes": len(package.artifacts[publisher.PACKAGE_PATHS[1]]),
            "sha256": hashlib.sha256(package.artifacts[publisher.PACKAGE_PATHS[1]]).hexdigest(),
            "semantic_identity": package.package_manifest["package_identity"],
        },
    ]


def make_report(inputs: list[tuple[Path, bytes]], package: publisher.GeneratedPackage) -> dict[str, Any]:
    bounds = package.context.bounds
    if len(inputs) != 4:
        raise ContractError("exactly four observations are required")
    observations: dict[tuple[str, str], tuple[dict[str, Any], Path, bytes]] = {}
    common: dict[str, Any] | None = None
    artifact_baseline: list[dict[str, Any]] | None = None
    for path, data in inputs:
        publisher.require_maximum(len(data), bounds["observation_json_bytes"], "observation JSON byte limit exceeded")
        value = _validate_observation(
            strict_json_bytes(data, maximum_depth=bounds["json_depth"], maximum_nodes=bounds["json_nodes"]),
            data,
        )
        key = (value.get("environment_slot"), value.get("python_hash_seed"))
        if key not in CONFIGURATIONS:
            raise ContractError("unknown observation configuration")
        if key in observations:
            raise ContractError("duplicate observation configuration")
        _identity(value, "observation_identity")
        selected = {
            name: value[name]
            for name in (
                "compatibility_profile", "profile_identity", "environment_lock_identity",
                "t1_4_contract_identity", "publisher_tool_identity", "authenticated_t1_3_inputs",
            )
        }
        if common is None:
            common = selected
            artifact_baseline = value["artifacts"]
        elif selected != common:
            raise ContractError("mixed contract or input identity")
        if value["artifacts"] != artifact_baseline:
            raise ContractError("generated artifact disagreement")
        if value.get("execution") != {
            "offline": True, "network_rejected": True,
            "serialization": "canonical_utf8_sorted_keys_minimal_separators_literal_unicode_one_final_newline",
            "publication": "complete_directory_atomic_no_replace",
        }:
            raise ContractError("observation execution contract mismatch")
        observations[key] = (value, path, data)
    if tuple(sorted(observations, key=CONFIGURATIONS.index)) != CONFIGURATIONS:
        raise ContractError("required observation configuration missing")
    assert common is not None and artifact_baseline is not None
    expected_common = {
        "compatibility_profile": package.context.compatibility_profile,
        "profile_identity": package.context.profile_identity,
        "environment_lock_identity": package.context.environment_lock_identity,
        "t1_4_contract_identity": package.context.contract_identity,
        "publisher_tool_identity": package.context.publisher_tool_identity,
        "authenticated_t1_3_inputs": package.context.upstream_identities,
    }
    if common != expected_common:
        raise ContractError("observation does not match the authenticated current T1.4 context")
    if artifact_baseline != _expected_artifacts(package):
        raise ContractError("observation artifacts do not match the current publisher output")
    references = []
    for key in CONFIGURATIONS:
        value, _path, data = observations[key]
        references.append({
            "environment_slot": key[0], "python_hash_seed": key[1], "path": OBSERVATION_PATHS[key],
            "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "observation_identity": value["observation_identity"],
        })
    report = {
        "schema": "templarity.t1.4-reproducibility-report.v1", "semantic_version": 1,
        "scope": "offline reproducibility evidence for the development-only T1.4 registry-candidate package",
        **common,
        "required_configurations": [{"environment_slot": slot, "python_hash_seed": seed} for slot, seed in CONFIGURATIONS],
        "observations": references, "artifacts": artifact_baseline, "byte_identical": True,
        "determinism": {
            "serialization": "canonical UTF-8 JSON, sorted keys, minimal separators, literal Unicode, exactly one final newline",
            "publication": "complete directory, atomic no-replace",
            "execution": "offline with Python socket audit rejection",
        },
        "limitation": "This proves reproducible evidence publication only; it does not establish native formatting, native/Python parity, final token-ID parity, runtime lookup safety, support, or dispatch conformance.",
        "report_identity": "sha256:" + "0" * 64,
    }
    report["report_identity"] = sha256_bytes(canonical_json_bytes({key: item for key, item in report.items() if key != "report_identity"}, newline=False))
    publisher.checked_json_shape(report, maximum_depth=bounds["json_depth"], maximum_nodes=bounds["json_nodes"])
    publisher._require_all_strings(report, bounds["string_utf8_bytes"])
    encoded = canonical_json_bytes(report, newline=True)
    publisher.require_maximum(len(encoded), bounds["reproducibility_report_json_bytes"], "reproducibility report JSON byte limit exceeded")
    return report


def publish_report(report: dict[str, Any], output: Path) -> None:
    allowed = (Path.home() / "tmp").resolve()
    destination = output.resolve(strict=False)
    if destination == allowed or not destination.is_relative_to(allowed):
        raise ContractError("report destination must be below ~/tmp")
    if output.exists():
        raise ContractError("reproducibility report already exists")
    output.parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="templarity-t1.4-report-", dir=allowed))
    staged = work / "report.json"
    try:
        staged.write_bytes(canonical_json_bytes(report, newline=True))
        staged.chmod(0o644)
        try:
            os.link(staged, output)
        except FileExistsError as error:
            raise ContractError("reproducibility report already exists") from error
        except OSError as error:
            raise ContractError("atomic no-replace report publication failed") from error
    finally:
        shutil.rmtree(work)


def read_observations(paths: list[Path], maximum: int) -> list[tuple[Path, bytes]]:
    inputs = []
    seen: set[Path] = set()
    for path in paths:
        try:
            resolved = path.resolve(strict=True)
        except OSError as error:
            raise ContractError("invalid observation path") from error
        if resolved in seen:
            raise ContractError("duplicate observation path")
        seen.add(resolved)
        inputs.append((path, read_bounded_file(resolved, maximum)))
    return inputs


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--observation", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    publisher.require_environment()
    install_network_guard()
    package = publisher.generate_package()
    try:
        inputs = read_observations(args.observation, package.context.bounds["observation_json_bytes"])
        publish_report(make_report(inputs, package), args.output)
        print("PASS: four observations agree byte for byte")
    except ContractError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(2) from None


if __name__ == "__main__":
    main()
