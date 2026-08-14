#!/usr/bin/env python3
"""Run one authenticated side of the T4.5.1 comparison."""

from __future__ import annotations

import argparse
import contextlib
import io
import importlib.util
import importlib.metadata
import os
from pathlib import Path
import platform
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools/t4_5_1"
sys.path.insert(0, str(TOOLS))

from common import (  # noqa: E402
    InvestigationError,
    canonical_json_bytes,
    load_json,
    qualified_exception,
    sha256_bytes,
    utf8_spans,
    validate_case_bounds,
)


PROFILE = "hf-transformers-b3a36037-cpython314-jinja316-v1"
REFERENCE_ENVIRONMENT = "sha256:676956624f9b84319598a57c76b47deafde42188c8105bf5c38305ec9d13ef49"


def install_network_guard() -> None:
    def reject(event: str, _arguments: tuple[object, ...]) -> None:
        if event.startswith("socket."):
            raise RuntimeError("network operation rejected")

    sys.addaudithook(reject)


class RejectTransformersImports:
    def find_spec(self, fullname: str, _path: Any = None, _target: Any = None) -> None:
        if fullname == "transformers" or fullname.startswith("transformers."):
            raise ImportError("Transformers import rejected in Jinja2-only candidate")
        return None


def deterministic_environment(side: str) -> None:
    locale = os.environ.get("LC_ALL")
    timezone = os.environ.get("TZ")
    reference_environment = locale == "C" and timezone == "UTC"
    candidate_environment = locale in {"C", "C.UTF-8"} and timezone in {
        "UTC", "Pacific/Honolulu"
    }
    if (
        (side == "reference" and not reference_environment)
        or (side == "candidate" and not candidate_environment)
        or os.environ.get("PYTHONDONTWRITEBYTECODE") != "1"
        or os.environ.get("PYTHONHASHSEED") not in {"1", "987654"}
    ):
        raise InvestigationError("deterministic locale, timezone, bytecode, and hash seed are required")


def authenticate_reference() -> Any:
    verifier_path = (
        ROOT
        / "qualification/hf-transformers-b3a36037-cpython314-jinja316-v1/verify_probe.py"
    )
    verifier_spec = importlib.util.spec_from_file_location(
        "templarity_t0_1_verify_probe", verifier_path
    )
    if verifier_spec is None or verifier_spec.loader is None:
        raise InvestigationError("cannot load retained reference authenticator")
    verifier = importlib.util.module_from_spec(verifier_spec)
    verifier_spec.loader.exec_module(verifier)
    with contextlib.redirect_stdout(io.StringIO()):
        verifier.main()
    from transformers.utils import chat_template_utils

    return chat_template_utils


def authenticate_candidate() -> dict[str, Any]:
    manifest_path = ROOT / "qualification/t4.5.1/candidate-environment.json"
    manifest = load_json(manifest_path, maximum_bytes=131_072)
    payload = {key: value for key, value in manifest.items() if key != "environment_identity"}
    if manifest.get("environment_identity") != sha256_bytes(canonical_json_bytes(payload, newline=False)):
        raise InvestigationError("candidate environment identity mismatch")
    if sys.implementation.name != "cpython" or platform.python_version() != manifest["python"]["version"]:
        raise InvestigationError("candidate interpreter version mismatch")
    if sys.version != manifest["python"]["build"]:
        raise InvestigationError("candidate interpreter build mismatch")
    operating_system = platform.freedesktop_os_release()
    if (
        platform.system() != manifest["platform"]["system"]
        or platform.machine() != manifest["platform"]["machine"]
        or platform.libc_ver()[1] != manifest["platform"]["glibc"]
        or f"{operating_system.get('NAME')} {operating_system.get('VERSION_ID')}"
        != manifest["platform"]["distribution"]
    ):
        raise InvestigationError("candidate platform mismatch")
    executable = Path(sys.executable).resolve().read_bytes()
    if sha256_bytes(executable) != manifest["python"]["executable_sha256"]:
        raise InvestigationError("candidate interpreter executable mismatch")
    installed = sorted(
        [distribution.metadata["Name"], distribution.version]
        for distribution in importlib.metadata.distributions()
        if distribution.metadata.get("Name") is not None
    )
    if installed != manifest["installed_distributions"]:
        raise InvestigationError("candidate distribution set mismatch")
    distribution_trees = []
    for project in ("Jinja2", "MarkupSafe"):
        distribution = importlib.metadata.distribution(project)
        files = distribution.files
        if files is None:
            raise InvestigationError(f"candidate distribution has no RECORD: {project}")
        lines = []
        total_bytes = 0
        for relative in sorted(files, key=lambda item: str(item)):
            if relative.is_absolute() or ".." in relative.parts:
                raise InvestigationError(f"candidate distribution path escapes environment: {project}")
            data = Path(distribution.locate_file(relative)).read_bytes()
            digest = sha256_bytes(data).removeprefix("sha256:")
            total_bytes += len(data)
            lines.append(f"{relative}\0{len(data)}\0{digest}\n")
        distribution_trees.append({
            "project": project,
            "file_count": len(lines),
            "bytes": total_bytes,
            "tree_identity": sha256_bytes("".join(lines).encode("utf-8")),
        })
    if distribution_trees != manifest["installed_distribution_trees"]:
        raise InvestigationError("candidate installed distribution tree mismatch")
    if importlib.util.find_spec("transformers") is not None:
        raise InvestigationError("Transformers is importable in candidate environment")
    try:
        importlib.metadata.distribution("transformers")
    except importlib.metadata.PackageNotFoundError:
        pass
    else:
        raise InvestigationError("Transformers distribution is installed in candidate environment")
    site = Path(importlib.util.find_spec("jinja2").origin).parent.parent
    for item in manifest["installed_source_files"]:
        data = (site / item["path"]).read_bytes()
        if len(data) != item["bytes"] or sha256_bytes(data) != item["sha256"]:
            raise InvestigationError(f"candidate installed source mismatch: {item['path']}")
    sys.meta_path.insert(0, RejectTransformersImports())
    return manifest


def normalize_policy(value: Any) -> Any:
    if value is None or type(value) in {str, int, float, bool}:
        return value
    if type(value) is dict:
        return {name: normalize_policy(item) for name, item in value.items()}
    if type(value) in {list, tuple}:
        return [normalize_policy(item) for item in value]
    return f"{type(value).__module__}.{type(value).__name__}"


def environment_observation(environment: Any) -> dict[str, Any]:
    return {
        "environment_class": f"{type(environment).__module__}.{type(environment).__name__}",
        "undefined_class": f"{environment.undefined.__module__}.{environment.undefined.__name__}",
        "autoescape": environment.autoescape,
        "trim_blocks": environment.trim_blocks,
        "lstrip_blocks": environment.lstrip_blocks,
        "loader": None if environment.loader is None else f"{type(environment.loader).__module__}.{type(environment.loader).__name__}",
        "extensions": sorted(type(extension).__name__ for extension in environment.extensions.values()),
        "globals": sorted(environment.globals),
        "filters": sorted(environment.filters),
        "tests": sorted(environment.tests),
        "policies": {name: normalize_policy(value) for name, value in sorted(environment.policies.items())},
    }


def source_text(case: dict[str, Any]) -> str:
    template = case["template"]
    if template["kind"] == "single":
        return template["source"]
    raise InvestigationError("reference side does not support named bundles")


def render_reference(case: dict[str, Any], ctu: Any, bounds: dict[str, int]) -> dict[str, Any]:
    validate_case_bounds(case, bounds)
    continuation = case.get("continue_final_message", False)
    add_generation_prompt = case.get("add_generation_prompt", False)
    track = case.get("track_generation", False)
    if continuation and add_generation_prompt:
        raise ValueError(
            "continue_final_message and add_generation_prompt are not compatible. "
            "Use continue_final_message when you want the model to continue the final "
            "message, and add_generation_prompt when you want to add a header that will "
            "prompt it to start a new assistant message instead."
        )
    if continuation and track:
        raise ValueError("continue_final_message is not compatible with return_assistant_tokens_mask.")
    rendered, indices = ctu.render_jinja_template(
        conversations=[case.get("messages", [])],
        tools=case.get("tools"),
        documents=case.get("documents"),
        chat_template=source_text(case),
        return_assistant_tokens_mask=track,
        continue_final_message=continuation,
        add_generation_prompt=add_generation_prompt,
        **case.get("context", {}),
    )
    if len(rendered) != 1:
        raise InvestigationError("reference returned an unexpected conversation count")
    size = len(rendered[0].encode("utf-8"))
    if size > bounds["rendered_utf8_bytes"]:
        raise InvestigationError("rendered UTF-8 byte bound exceeded")
    spans = indices[0] if track else []
    return {
        "rendered_utf8": rendered[0],
        "rendered_utf8_bytes": size,
        "generation_character_spans": [list(item) for item in spans],
        "selected_template": None,
    }


def retained_cases() -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    oracle = load_json(
        ROOT / "fixtures/t1.2/oracles/mistral-7b-instruct-v0.1.json",
        maximum_bytes=2_000_000,
    )
    cases = []
    expected: dict[str, dict[str, Any]] = {}
    for item in oracle["cases"]:
        request = item["request"]
        options = request["options"]
        context = {token["name"]: token["value"] for token in request["special_tokens"]}
        case: dict[str, Any] = {
            "id": "retained-t1.2/" + item["id"],
            "category": "retained_t1_2",
            "execution": "both",
            "expected_relation": "equal",
            "template": {
                "kind": "single",
                "source": request["template"]["bundle"]["source"],
            },
            "messages": request["messages"],
            "context": context,
        }
        if "add_generation_prompt" in options:
            case["add_generation_prompt"] = options["add_generation_prompt"]
        if "continue_final_message" in options:
            option = options["continue_final_message"]
            case["continue_final_message"] = (
                option["final_field"] if type(option) is dict and option["enabled"] else False
            )
        cases.append(case)
        expected[case["id"]] = item["outcome"]
    return cases, expected


def execute(side: str, cases: list[dict[str, Any]], bounds: dict[str, int], renderer: Any) -> list[dict[str, Any]]:
    observations = []
    for case in cases:
        execution = case["execution"]
        if execution not in {"both", side}:
            continue
        try:
            if side == "reference":
                value = render_reference(case, renderer, bounds)
            else:
                value = renderer(case, bounds=bounds)
        except Exception as error:
            outcome: dict[str, Any] = {"kind": "error", "error": qualified_exception(error)}
        else:
            spans = value["generation_character_spans"]
            value["generation_utf8_byte_spans"] = utf8_spans(
                value["rendered_utf8"], [tuple(item) for item in spans]
            )
            outcome = {"kind": "success", "observation": value}
        observations.append(
            {
                "id": case["id"],
                "category": case["category"],
                "outcome": outcome,
            }
        )
    return observations


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--side", required=True, choices=("reference", "candidate"))
    parser.add_argument("--cases", type=Path, required=True)
    arguments = parser.parse_args()
    deterministic_environment(arguments.side)
    install_network_guard()
    bounds = load_json(ROOT / "contracts/t4.5.1/bounds.json", maximum_bytes=65_536)
    inventory = load_json(arguments.cases, maximum_bytes=bounds["case_inventory_json_bytes"])
    additional = inventory["cases"]
    retained, retained_expected = retained_cases()
    cases = retained + additional
    if len(cases) > bounds["cases"]:
        raise InvestigationError("case-count bound exceeded")
    if arguments.side == "reference":
        ctu = authenticate_reference()
        probe_template = ctu._compile_jinja_template("{{ value }}")
        renderer = ctu
        environment = environment_observation(probe_template.environment)
        environment_identity = REFERENCE_ENVIRONMENT
    else:
        candidate_environment = authenticate_candidate()
        from candidate import make_environment, render_case

        renderer = render_case
        environment = environment_observation(make_environment())
        environment_identity = candidate_environment["environment_identity"]
    observations = execute(
        arguments.side,
        cases,
        bounds,
        renderer,
    )
    result = {
        "schema": "templarity.t4.5.1-side-observation.v1",
        "side": arguments.side,
        "environment_identity": environment_identity,
        "environment": environment,
        "retained_t1_2_expected": retained_expected if arguments.side == "reference" else None,
        "observations": observations,
    }
    output = canonical_json_bytes(result)
    if len(output) > bounds["side_observation_json_bytes"]:
        raise InvestigationError("side-observation bound exceeded")
    sys.stdout.buffer.write(output)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except InvestigationError as error:
        print(f"FAIL: {error}", file=sys.stderr)
        raise SystemExit(1) from None
