"""Offline verifier for the retained T0.1 qualification probe."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import sys


EVIDENCE_DIRECTORY = Path(__file__).resolve().parent
PROBE_PATH = EVIDENCE_DIRECTORY / "probe.py"
EXPECTED_OUTPUT_PATH = EVIDENCE_DIRECTORY / "expected-output.json"
EXPECTED_PROBE_SHA256 = "8180b49c51789aa6f3c44bf0997b75c03a0e1bb00b25caa83a4631258380991c"
EXPECTED_OUTPUT_SHA256 = "9be4d35a6f675c81cdb2060410a3d604a38fc70d01d337fca32317d2660418d0"
ALLOWED_HASH_SEEDS = {"1", "987654"}

# Each path represents a distinct retained observation family. Exact output
# comparison checks every value; these paths additionally make an empty or
# accidentally gutted probe an explicit failure.
REQUIRED_RESULT_PATHS = (
    ("python", "implementation"),
    ("python", "version"),
    ("platform", "system"),
    ("environment", "distributions"),
    ("environment", "optional_presence"),
    ("transformers", "installed_source_files"),
    ("jinja", "environment_class"),
    ("jinja", "extensions"),
    ("jinja", "globals"),
    ("jinja", "filters"),
    ("jinja", "tests"),
    ("jinja", "undefined_empty"),
    ("jinja", "undefined_arithmetic_error"),
    ("jinja", "whitespace_output"),
    ("jinja", "unicode_json"),
    ("jinja", "ordered_items"),
    ("jinja", "public_method_output"),
    ("jinja", "known_mutable_method_error"),
    ("jinja", "raise_exception_error"),
    ("jinja", "strftime_now_uses_runtime_date"),
    ("jinja", "generation_indices"),
    ("wrapper", "tokenizer_selection"),
    ("wrapper", "processor_selection"),
    ("wrapper", "processor_normalized_render"),
    ("wrapper", "generation_prompt"),
    ("wrapper", "continued_string"),
    ("wrapper", "continued_list"),
    ("wrapper", "mutually_exclusive_options_error"),
    ("wrapper", "callable_tool_schema"),
    ("wrapper", "invalid_tool_error"),
    ("wrapper", "invalid_document_error"),
)


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def fail(message: str) -> None:
    raise SystemExit(f"qualification verification failed: {message}")


def reject_network(event: str, _arguments: tuple[object, ...]) -> None:
    if event.startswith("socket."):
        raise RuntimeError(f"network operation rejected during qualification: {event}")


def require_path(result: object, path: tuple[str, ...]) -> None:
    current = result
    for component in path:
        if not isinstance(current, dict) or component not in current:
            fail(f"probe result omitted required check {'.'.join(path)}")
        current = current[component]


def main() -> None:
    if os.environ.get("LC_ALL") != "C":
        fail("LC_ALL must be C")
    if os.environ.get("TZ") != "UTC":
        fail("TZ must be UTC")
    if os.environ.get("PYTHONHASHSEED") not in ALLOWED_HASH_SEEDS:
        fail("PYTHONHASHSEED must be 1 or 987654")
    if not REQUIRED_RESULT_PATHS:
        fail("no qualification checks selected")

    probe_source = PROBE_PATH.read_bytes()
    if sha256_bytes(probe_source) != EXPECTED_PROBE_SHA256:
        fail("probe source digest mismatch")

    expected_output = EXPECTED_OUTPUT_PATH.read_bytes()
    if sha256_bytes(expected_output) != EXPECTED_OUTPUT_SHA256:
        fail("expected output digest mismatch")

    sys.dont_write_bytecode = True
    sys.addaudithook(reject_network)
    captured = io.StringIO()
    with contextlib.redirect_stdout(captured):
        runpy.run_path(str(PROBE_PATH), run_name="__main__")
    actual_output = captured.getvalue().encode("utf-8")

    if actual_output != expected_output:
        fail(
            "probe output mismatch: expected "
            f"{EXPECTED_OUTPUT_SHA256}, got {sha256_bytes(actual_output)}"
        )

    result = json.loads(actual_output)
    if result.get("schema") != "templarity.t0.1-probe-result.v1":
        fail("unexpected or missing probe result schema")

    checks_executed = 0
    for result_path in REQUIRED_RESULT_PATHS:
        require_path(result, result_path)
        checks_executed += 1
    if checks_executed == 0:
        fail("probe executed no checks")

    print(
        f"PASS: {checks_executed} required result checks; "
        f"normalized output sha256:{sha256_bytes(actual_output)}"
    )


if __name__ == "__main__":
    main()
