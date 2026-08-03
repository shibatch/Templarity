"""Closed T1.4 qualification and normalized observation capture."""

from __future__ import annotations

import argparse
from copy import deepcopy
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Callable
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "t1_4"))
sys.path.insert(0, str(ROOT / "tools" / "t1_1"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import ContractError, canonical_json_bytes, exercise_network_guard, install_network_guard, sha256_bytes, strict_json_bytes  # type: ignore[import-not-found]
import publish_registry_candidate as publisher  # type: ignore[import-not-found]
import build_reproducibility_report as report_builder  # type: ignore[import-not-found]


BASE_COMMIT = "d184ad22179ca7aba379d5a36995443dcf7a9c63"
OBSERVATION_FILES = [ROOT / report_builder.OBSERVATION_PATHS[key] for key in report_builder.CONFIGURATIONS]


class QualificationError(AssertionError):
    pass


def load(path: Path) -> Any:
    return strict_json_bytes(path.read_bytes())


def expect_rejection(operation: Callable[[], Any]) -> None:
    try:
        operation()
    except (ContractError, QualificationError, OSError, ValueError):
        return
    raise QualificationError("operation unexpectedly succeeded")


def expect_rejection_before_read(operation: Callable[[], Any]) -> None:
    with mock.patch.object(Path, "read_bytes", side_effect=QualificationError("read_bytes reached")):
        try:
            operation()
        except ContractError:
            return
    raise QualificationError("file was not rejected before read_bytes")


def record_identity(value: dict[str, Any], field: str) -> str:
    return sha256_bytes(canonical_json_bytes({key: item for key, item in value.items() if key != field}, newline=False))


def make_observation(package: publisher.GeneratedPackage, slot: str, network_rejected: bool) -> dict[str, Any]:
    if slot not in {"A", "B"}:
        raise ContractError("unknown qualification environment slot")
    seed = os.environ["PYTHONHASHSEED"]
    observation = {
        "schema": "templarity.t1.4-observation.v1", "semantic_version": 1,
        "environment_slot": slot, "python_hash_seed": seed,
        "compatibility_profile": package.context.compatibility_profile,
        "profile_identity": package.context.profile_identity,
        "environment_lock_identity": package.context.environment_lock_identity,
        "t1_4_contract_identity": package.context.contract_identity,
        "publisher_tool_identity": package.context.publisher_tool_identity,
        "authenticated_t1_3_inputs": package.context.upstream_identities,
        "artifacts": [
            {"path": publisher.PACKAGE_PATHS[0], "bytes": len(package.artifacts[publisher.PACKAGE_PATHS[0]]), "sha256": hashlib.sha256(package.artifacts[publisher.PACKAGE_PATHS[0]]).hexdigest(), "semantic_identity": package.candidate["record_identity"]},
            {"path": publisher.PACKAGE_PATHS[1], "bytes": len(package.artifacts[publisher.PACKAGE_PATHS[1]]), "sha256": hashlib.sha256(package.artifacts[publisher.PACKAGE_PATHS[1]]).hexdigest(), "semantic_identity": package.package_manifest["package_identity"]},
        ],
        "execution": {"offline": True, "network_rejected": network_rejected, "serialization": "canonical_utf8_sorted_keys_minimal_separators_literal_unicode_one_final_newline", "publication": "complete_directory_atomic_no_replace"},
        "result": "pass", "observation_identity": "sha256:" + "0" * 64,
    }
    observation["observation_identity"] = record_identity(observation, "observation_identity")
    publisher.checked_json_shape(observation, maximum_depth=package.context.bounds["json_depth"], maximum_nodes=package.context.bounds["json_nodes"])
    publisher._require_all_strings(observation, package.context.bounds["string_utf8_bytes"])
    encoded = canonical_json_bytes(observation, newline=True)
    publisher.require_maximum(len(encoded), package.context.bounds["observation_json_bytes"], "observation JSON byte limit exceeded")
    return observation


def publish_observation(observation: dict[str, Any], output: Path) -> None:
    report_builder.publish_report(observation, output)


def capture_observation(slot: str, output: Path, scratch: Path) -> dict[str, Any]:
    package_output = scratch / "positive-package"
    package = publisher.publish_registry_candidate(package_output)
    network_rejected = exercise_network_guard()
    if not network_rejected:
        raise QualificationError("network audit rejection unavailable")
    observation = make_observation(package, slot, network_rejected)
    publish_observation(observation, output)
    return observation


def validate_residue(root: Path) -> None:
    forbidden = []
    for path in root.rglob("*"):
        if path.name == "__pycache__" or path.suffix in {".pyc", ".pyo"} or path.name.startswith("templarity-t1.4-publication-") or path.name.startswith("templarity-t1.4-report-"):
            forbidden.append(path)
    if forbidden:
        raise ContractError("generated residue present")


def _schema_process(schema_path: Path, instance_path: Path) -> subprocess.CompletedProcess[bytes]:
    script = r'''
import json, pathlib, sys
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
root=pathlib.Path(sys.argv[1]); schema_path=pathlib.Path(sys.argv[2]); instance_path=pathlib.Path(sys.argv[3])
schemas=[]
for path in sorted((root/'schemas').glob('templarity.t1.4-*.schema.json')):
    value=json.loads(path.read_text(encoding='utf-8')); Draft202012Validator.check_schema(value); schemas.append(value)
registry=Registry()
for value in schemas:
    registry=registry.with_resource(value['$id'],Resource.from_contents(value))
schema=json.loads(schema_path.read_text(encoding='utf-8')); instance=json.loads(instance_path.read_text(encoding='utf-8'))
Draft202012Validator(schema,registry=registry).validate(instance)
'''
    return subprocess.run(["/usr/bin/python3", "-c", script, str(ROOT), str(schema_path), str(instance_path)], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, check=False)


def validate_schema(schema_name: str, value: dict[str, Any], scratch: Path, *, expect_success: bool) -> None:
    scratch.mkdir(parents=True, exist_ok=True)
    instance = scratch / "schema-instance.json"
    instance.write_bytes(canonical_json_bytes(value, newline=True))
    result = _schema_process(ROOT / "schemas" / schema_name, instance)
    if (result.returncode == 0) != expect_success:
        raise QualificationError("Draft 2020-12 schema outcome mismatch: " + result.stderr.decode("utf-8", "replace")[:500])


def check_schemas(scratch: Path) -> int:
    instances = [
        ("templarity.t1.4-registry-candidate.v1.schema.json", load(ROOT / "fixtures/t1.4/registry-candidate.json")),
        ("templarity.t1.4-package-manifest.v1.schema.json", load(ROOT / "fixtures/t1.4/package-manifest.json")),
        *[("templarity.t1.4-observation.v1.schema.json", load(path)) for path in OBSERVATION_FILES],
        ("templarity.t1.4-reproducibility-report.v1.schema.json", load(ROOT / "qualification/t1.4/reproducibility-report.json")),
    ]
    for schema, value in instances:
        validate_schema(schema, value, scratch, expect_success=True)
    return 4 + len(instances)


def clone_repository(scratch: Path, name: str) -> Path:
    target = scratch / name
    shutil.copytree(ROOT, target, ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc", "*.pyo"))
    return target


def mutate_contract_case(case_id: str, scratch: Path) -> None:
    root = clone_repository(scratch, case_id)
    path = root / "contracts/t1.4/contract-manifest.json"
    value = json.loads(path.read_text())
    if case_id == "missing-contract-artifact":
        value["artifacts"].pop()
    elif case_id == "contract-path-escape":
        value["artifacts"][0]["path"] = "../outside.json"
    elif case_id == "contract-artifact-hash":
        value["artifacts"][0]["sha256"] = "0" * 64
    elif case_id == "aggregate-contract-identity":
        value["contract_identity"] = "sha256:" + "0" * 64
    else:
        raise QualificationError("unknown contract negative")
    path.write_bytes(canonical_json_bytes(value, newline=True))
    expect_rejection(lambda: publisher.authenticate_contract(root, publisher.InvocationReader(root)))


def mutate_upstream_case(case_id: str, scratch: Path) -> None:
    root = clone_repository(scratch, case_id)
    mapping = {
        "t1-3-contract-file": "contracts/t1.3/contract-manifest.json",
        "t1-3-candidate-file": "fixtures/t1.3/candidate-group.json",
        "analysis-report-file": "fixtures/t1.3/reports/mistral-7b-instruct-v0.1.json",
        "normalizer-file": "contracts/t0.2/normalizers/none-v1.json",
        "capability-file": "contracts/t0.3/capability-bits.json",
        "missing-upstream-report": "fixtures/t1.3/reports/mistral-7b-instruct-v0.2.json",
    }
    path = root / mapping[case_id]
    if case_id == "missing-upstream-report":
        path.unlink()
    else:
        path.write_bytes(path.read_bytes() + b"\n")
    expect_rejection(lambda: publisher.create_context(root))


def candidate_case(case_id: str, base: publisher.AuthenticatedContext, scratch: Path) -> None:
    group = deepcopy(base.candidate_group)
    if case_id == "duplicate-provenance":
        group["members"].append(deepcopy(group["members"][0]))
    elif case_id == "missing-provenance":
        group["members"].pop()
    elif case_id == "capability-tuple-one-over":
        group["requirements_context"]["renderer_derived_capability_sets"].append(["StringContent"])
    else:
        raise QualificationError("unknown candidate negative")
    expect_rejection(lambda: publisher.make_candidate(replace(base, candidate_group=group)))


def _observation_inputs() -> list[tuple[Path, bytes]]:
    return [(path, path.read_bytes()) for path in OBSERVATION_FILES]


def report_case(case_id: str, package: publisher.GeneratedPackage) -> None:
    inputs = _observation_inputs()
    if case_id == "report-missing-configuration":
        inputs.pop()
    elif case_id == "report-fifth-observation":
        inputs.append(inputs[0])
    elif case_id == "report-duplicate-configuration":
        inputs[-1] = inputs[0]
    elif case_id == "report-noncanonical-observation":
        value = strict_json_bytes(inputs[-1][1])
        inputs[-1] = (inputs[-1][0], json.dumps(value, indent=2, sort_keys=True).encode("utf-8") + b"\n")
    elif case_id in {
        "report-synchronized-unknown-field", "report-synchronized-contract-forgery",
        "report-synchronized-output-forgery", "report-observation-type",
    }:
        mutated = []
        for path, data in inputs:
            value = strict_json_bytes(data)
            if case_id == "report-synchronized-unknown-field": value["unknown"] = "self-consistent"
            elif case_id == "report-synchronized-contract-forgery": value["t1_4_contract_identity"] = "sha256:" + "1" * 64
            elif case_id == "report-synchronized-output-forgery": value["artifacts"][0]["sha256"] = "2" * 64
            else: value["semantic_version"] = True
            value["observation_identity"] = record_identity(value, "observation_identity")
            mutated.append((path, canonical_json_bytes(value, newline=True)))
        inputs = mutated
    else:
        value = strict_json_bytes(inputs[-1][1])
        if case_id == "report-unknown-configuration": value["environment_slot"] = "C"
        elif case_id == "report-failed-observation": value["result"] = "failed"
        elif case_id == "report-mixed-contract": value["t1_4_contract_identity"] = "sha256:" + "1" * 64
        elif case_id == "report-output-disagreement": value["artifacts"][0]["sha256"] = "2" * 64
        elif case_id == "report-bad-observation-identity": value["observation_identity"] = "sha256:" + "3" * 64
        else: raise QualificationError("unknown report negative")
        if case_id != "report-bad-observation-identity":
            value["observation_identity"] = record_identity(value, "observation_identity")
        inputs[-1] = (inputs[-1][0], canonical_json_bytes(value, newline=True))
    expect_rejection(lambda: report_builder.make_report(inputs, package))


def schema_case(case_id: str, scratch: Path) -> None:
    candidate = load(ROOT / "fixtures/t1.4/registry-candidate.json")
    if case_id == "duplicate-json-key":
        expect_rejection(lambda: strict_json_bytes(b'{"x":1,"x":2}'))
        return
    if case_id == "invalid-utf8":
        expect_rejection(lambda: strict_json_bytes(b'"\xff"'))
        return
    if case_id == "duplicate-future-lookup-key":
        manifest = load(ROOT / "fixtures/t1.4/package-manifest.json")
        manifest["registry_candidate_entries"] = 2
        manifest["artifacts"].append(deepcopy(manifest["artifacts"][0]))
        validate_schema("templarity.t1.4-package-manifest.v1.schema.json", manifest, scratch, expect_success=False)
        return
    if case_id == "candidate-unknown-field": candidate["unknown"] = 1
    elif case_id == "affirmative-native-formatter-status": candidate["publication_state"]["native_formatter"] = "implemented"
    elif case_id == "invented-formatter-identifier": candidate["publication_state"]["formatter_identifier"] = "fake"
    elif case_id == "invented-supported-capabilities": candidate["capability_evidence"]["supported_capabilities"] = ["StringContent"]
    else: raise QualificationError("unknown schema negative")
    validate_schema("templarity.t1.4-registry-candidate.v1.schema.json", candidate, scratch, expect_success=False)


def publication_case(case_id: str, package: publisher.GeneratedPackage, scratch: Path) -> None:
    destination = scratch / (case_id + "-output")
    maximum = package.context.bounds["publication_directory_bytes"]
    if case_id == "existing-destination":
        destination.mkdir(); expect_rejection(lambda: publisher.publish_artifacts(package.artifacts, destination, maximum))
    elif case_id == "raced-destination":
        expect_rejection(lambda: publisher.publish_artifacts(package.artifacts, destination, maximum, lambda: destination.mkdir()))
    elif case_id == "partial-write":
        original = Path.write_bytes; calls = 0
        def fail_second(path: Path, data: bytes) -> int:
            nonlocal calls
            calls += 1
            if calls == 2: raise OSError("controlled write failure")
            return original(path, data)
        with mock.patch.object(Path, "write_bytes", fail_second):
            expect_rejection(lambda: publisher.publish_artifacts(package.artifacts, destination, maximum))
        if destination.exists(): raise QualificationError("partial package published")
    elif case_id == "outside-temp-destination":
        expect_rejection(lambda: publisher.publish_artifacts(package.artifacts, ROOT / "forbidden-output", maximum))
    elif case_id == "network-rejection":
        if not exercise_network_guard(): raise QualificationError("network operation was not rejected")
    elif case_id == "generated-residue":
        residue = ROOT / "templarity-t1.4-publication-controlled"; residue.mkdir()
        try: expect_rejection(lambda: validate_residue(ROOT))
        finally: residue.rmdir()
    else: raise QualificationError("unknown publication negative")


def check_negative_cases(scratch: Path, context: publisher.AuthenticatedContext, package: publisher.GeneratedPackage) -> tuple[int, dict[str, int]]:
    scratch.mkdir(parents=True, exist_ok=True)
    inventory = load(ROOT / "qualification/t1.4/negative-cases.json")
    counts: dict[str, int] = {}
    executed: list[str] = []
    for item in inventory["cases"]:
        case_id, category = item["id"], item["category"]
        case_scratch = scratch / case_id; case_scratch.mkdir()
        if category == "strict_json_schema": schema_case(case_id, case_scratch)
        elif category == "contract": mutate_contract_case(case_id, case_scratch)
        elif category == "upstream": mutate_upstream_case(case_id, case_scratch)
        elif category == "candidate": candidate_case(case_id, context, case_scratch)
        elif category == "report": report_case(case_id, package)
        elif category == "publication": publication_case(case_id, package, case_scratch)
        else: raise QualificationError("unknown negative category")
        counts[category] = counts.get(category, 0) + 1
        executed.append(case_id)
    declared = [item["id"] for item in inventory["cases"]]
    if executed != declared or not executed:
        raise QualificationError("negative inventory execution mismatch")
    return len(executed), counts


def _write_clone_bound(root: Path, name: str, maximum: int) -> None:
    bounds_path = root / "contracts/t1.4/bounds.json"
    bounds = load(ROOT / "contracts/t1.4/bounds.json")
    bounds[name] = maximum
    bounds_path.write_bytes(canonical_json_bytes(bounds, newline=True))
    manifest_path = root / "contracts/t1.4/contract-manifest.json"
    manifest = load(manifest_path)
    for entry in manifest["artifacts"]:
        data = (root / entry["path"]).read_bytes()
        entry["bytes"] = len(data)
        entry["sha256"] = hashlib.sha256(data).hexdigest()
    listing = b"".join(
        (entry["path"] + "\0" + entry["sha256"] + "\n").encode("utf-8")
        for entry in manifest["artifacts"]
    )
    manifest["contract_identity"] = sha256_bytes(listing)
    manifest_path.write_bytes(canonical_json_bytes(manifest, newline=True))


def _minimum_generate_bound(root: Path, name: str, current: int) -> int:
    lower, upper = 0, current
    while lower < upper:
        middle = (lower + upper) // 2
        _write_clone_bound(root, name, middle)
        try:
            publisher.generate_package(root)
        except ContractError:
            lower = middle + 1
        else:
            upper = middle
    return lower


def _exercise_generation_bound(root: Path, name: str, current: int) -> None:
    exact = current if name in {"contract_artifacts", "provenance_members", "upstream_files"} else _minimum_generate_bound(root, name, current)
    if exact <= 0:
        raise QualificationError("invalid exact generation bound")
    _write_clone_bound(root, name, exact)
    publisher.generate_package(root)
    _write_clone_bound(root, name, exact - 1)
    expect_rejection(lambda: publisher.generate_package(root))


def check_bounds(package: publisher.GeneratedPackage, scratch: Path) -> int:
    root = clone_repository(scratch, "bounds-root")
    generation_bounds = (
        "aggregate_input_bytes", "candidate_json_bytes", "capabilities_per_tuple",
        "capability_tuples", "contract_artifacts", "json_depth", "json_nodes",
        "manifest_artifacts", "manifest_path_utf8_bytes", "package_manifest_json_bytes",
        "provenance_members", "registry_candidate_entries", "string_utf8_bytes",
        "upstream_files",
    )
    for name in generation_bounds:
        _exercise_generation_bound(root, name, package.context.bounds[name])

    observation = make_observation(package, "A", True)
    observation_size = len(canonical_json_bytes(observation, newline=True))
    exact_observation = replace(package.context, bounds={**package.context.bounds, "observation_json_bytes": observation_size})
    make_observation(replace(package, context=exact_observation), "A", True)
    over_observation = replace(package.context, bounds={**package.context.bounds, "observation_json_bytes": observation_size - 1})
    expect_rejection(lambda: make_observation(replace(package, context=over_observation), "A", True))

    inputs = _observation_inputs()
    report = report_builder.make_report(inputs, package)
    report_size = len(canonical_json_bytes(report, newline=True))
    exact_report = replace(package.context, bounds={**package.context.bounds, "reproducibility_report_json_bytes": report_size})
    report_builder.make_report(inputs, replace(package, context=exact_report))
    over_report = replace(package.context, bounds={**package.context.bounds, "reproducibility_report_json_bytes": report_size - 1})
    expect_rejection(lambda: report_builder.make_report(inputs, replace(package, context=over_report)))

    publication_size = sum(map(len, package.artifacts.values()))
    publisher.publish_artifacts(package.artifacts, scratch / "exact-publication-bound", publication_size)
    expect_rejection(lambda: publisher.publish_artifacts(package.artifacts, scratch / "over-publication-bound", publication_size - 1))
    return len(generation_bounds) + 3


def check_pre_read_file_bounds(package: publisher.GeneratedPackage, scratch: Path) -> int:
    scratch.mkdir(parents=True, exist_ok=True)

    bootstrap = scratch / "bootstrap-one-over.json"
    with bootstrap.open("wb") as stream:
        stream.truncate(publisher.BOOTSTRAP_FILE_BYTES + 1)
    bootstrap_reader = publisher.InvocationReader(scratch)
    expect_rejection_before_read(lambda: bootstrap_reader.read(bootstrap.name))

    declared = scratch / "declared-size-one-over.json"
    with declared.open("wb") as stream:
        stream.truncate(5)
    declared_reader = publisher.InvocationReader(scratch)
    declared_reader.set_authenticated_aggregate_maximum(100)
    expect_rejection_before_read(lambda: declared_reader.read(declared.name, 4))

    prefix = scratch / "aggregate-prefix.json"
    prefix.write_bytes(b"null")
    aggregate = scratch / "aggregate-one-over.json"
    with aggregate.open("wb") as stream:
        stream.truncate(7)
    aggregate_reader = publisher.InvocationReader(scratch)
    aggregate_reader.set_authenticated_aggregate_maximum(10)
    aggregate_reader.read(prefix.name, 4)
    expect_rejection_before_read(lambda: aggregate_reader.read(aggregate.name))

    observation = scratch / "observation-one-over.json"
    with observation.open("wb") as stream:
        stream.truncate(package.context.bounds["observation_json_bytes"] + 1)
    expect_rejection_before_read(
        lambda: report_builder.read_observations(
            [observation], package.context.bounds["observation_json_bytes"]
        )
    )
    return 4


def check_retained(package: publisher.GeneratedPackage) -> int:
    for relative, expected in package.artifacts.items():
        actual = (ROOT / relative).read_bytes()
        if actual != expected:
            raise QualificationError("retained package reconstruction mismatch")
    candidate = load(ROOT / publisher.PACKAGE_PATHS[0]); manifest = load(ROOT / publisher.PACKAGE_PATHS[1])
    if candidate["record_identity"] != record_identity(candidate, "record_identity") or manifest["package_identity"] != record_identity(manifest, "package_identity"):
        raise QualificationError("retained package semantic identity mismatch")
    observations = _observation_inputs()
    report = report_builder.make_report(observations, package)
    if canonical_json_bytes(report, newline=True) != (ROOT / "qualification/t1.4/reproducibility-report.json").read_bytes():
        raise QualificationError("retained reproducibility report mismatch")
    return 3


def check_manifests() -> int:
    total = 0
    for path in (ROOT / "fixtures/t1.4/package-manifest.json", ROOT / "qualification/t1.4/evidence-manifest.json"):
        manifest = load(path)
        seen = set()
        for item in manifest["artifacts"]:
            if item["path"] in seen: raise QualificationError("duplicate manifest path")
            seen.add(item["path"])
            data = (ROOT / item["path"]).read_bytes()
            if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
                raise QualificationError("manifest artifact mismatch")
            total += 1
    return total


def generate_single_pass_package() -> tuple[publisher.GeneratedPackage, int]:
    calls: list[str] = []
    original = publisher.InvocationReader.read
    def counted(reader: publisher.InvocationReader, relative: str, maximum: int | None = None) -> bytes:
        calls.append(relative)
        return original(reader, relative, maximum)
    with mock.patch.object(publisher.InvocationReader, "read", counted):
        package = publisher.generate_package()
    if len(calls) != 19 or len(set(calls)) != 19:
        raise QualificationError("direct artifact single-pass mismatch")
    return package, len(calls)


def check_publication_modes(package: publisher.GeneratedPackage, scratch: Path) -> int:
    destination = scratch / "mode-package"
    publisher.publish_artifacts(package.artifacts, destination, package.context.bounds["publication_directory_bytes"])
    expected_files = [destination / path for path in publisher.PACKAGE_PATHS]
    if any(path.stat().st_mode & 0o777 != 0o644 for path in expected_files):
        raise QualificationError("published artifact mode mismatch")
    if any(path.parent.stat().st_mode & 0o777 != 0o755 for path in expected_files):
        raise QualificationError("published directory mode mismatch")
    return len(expected_files) + 1


def check_mode_selection() -> int:
    script = str(ROOT / "qualification/t1.4/verify.py")
    environment = os.environ.copy()
    commands = [[sys.executable, script], [sys.executable, script, "--mode", "unknown"], [sys.executable, script, "--mode", "observation"]]
    for command in commands:
        result = subprocess.run(command, cwd=ROOT, env=environment, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15, check=False)
        if result.returncode == 0: raise QualificationError("missing or unknown mode selection accepted")
    return len(commands)


def check_frozen() -> int:
    frozen = ["contracts/t0.2", "contracts/t0.3", "contracts/t1.1", "contracts/t1.2", "contracts/t1.3", "fixtures/t0.2", "fixtures/t0.3", "fixtures/t1.1", "fixtures/t1.2", "fixtures/t1.3", "qualification/t0.3", "qualification/t1.1", "qualification/t1.2", "qualification/t1.3", "tools/t1_1", "tools/t1_2", "tools/t1_3", "profiles/hf-transformers-b3a36037-cpython314-jinja316-v1", "qualification/hf-transformers-b3a36037-cpython314-jinja316-v1"]
    changed = subprocess.check_output(["git", "diff", "--name-only", BASE_COMMIT, "--", *frozen], cwd=ROOT, text=True).splitlines()
    if changed: raise QualificationError("frozen T0.1-T1.3 artifact changed")
    tracked = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", BASE_COMMIT, "--", *frozen], cwd=ROOT, text=True).splitlines()
    if not tracked: raise QualificationError("frozen selection is empty")
    return len(tracked)


def full_qualification(scratch: Path) -> dict[str, Any]:
    validate_residue(ROOT)
    package, direct_reads = generate_single_pass_package()
    negative_total, negative_categories = check_negative_cases(scratch / "negatives", package.context, package)
    checks = {
        "schemas_and_instances": check_schemas(scratch / "schemas"),
        "bounds_exact_and_one_over": check_bounds(package, scratch / "bounds"),
        "pre_read_file_bounds": check_pre_read_file_bounds(package, scratch / "pre-read"),
        "single_pass_direct_reads": direct_reads,
        "retained_reconstruction": check_retained(package),
        "negative_cases": negative_total,
        "negative_categories": negative_categories,
        "publication_modes": check_publication_modes(package, scratch),
        "mode_selection": check_mode_selection(),
        "manifests": check_manifests(),
        "frozen_artifacts": check_frozen(),
        "network_rejection": 1 if exercise_network_guard() else 0,
        "residue": 1,
    }
    if checks["network_rejection"] != 1:
        raise QualificationError("network audit rejection unavailable")
    return {"schema": "templarity.t1.4-qualification-output.v1", "mode": "full", "checks": checks, "result": "pass"}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("full", "observation"), required=True)
    parser.add_argument("--environment-slot", choices=("A", "B"))
    parser.add_argument("--observation-output", type=Path)
    args = parser.parse_args()
    if args.mode == "observation" and (args.environment_slot is None or args.observation_output is None):
        parser.error("observation mode requires --environment-slot and --observation-output")
    if args.mode == "full" and (args.environment_slot is not None or args.observation_output is not None):
        parser.error("full mode does not accept observation arguments")
    sys.dont_write_bytecode = True
    publisher.require_environment()
    install_network_guard()
    scratch_parent = Path.home() / "tmp"; scratch_parent.mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix="templarity-t1.4-qualification-", dir=scratch_parent))
    try:
        if args.mode == "observation":
            observation = capture_observation(args.environment_slot, args.observation_output, scratch)
            output = {"schema": "templarity.t1.4-qualification-output.v1", "mode": "observation", "configuration": {"environment_slot": observation["environment_slot"], "python_hash_seed": observation["python_hash_seed"]}, "candidate_identity": observation["artifacts"][0]["semantic_identity"], "package_identity": observation["artifacts"][1]["semantic_identity"], "result": "pass"}
        else:
            output = full_qualification(scratch)
            expected_path = ROOT / "qualification/t1.4/expected-output.json"
            if expected_path.exists() and load(expected_path) != output:
                raise QualificationError("expected qualification output mismatch")
        print(json.dumps(output, indent=2, sort_keys=True))
    finally:
        shutil.rmtree(scratch)


if __name__ == "__main__":
    main()
