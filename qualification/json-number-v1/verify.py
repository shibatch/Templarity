#!/usr/bin/env python3
"""Verify the effective finite JSON-number successor through the real ABI worker."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys
import sysconfig


ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def require(value: bool, message: str) -> None:
    if not value:
        raise RuntimeError(message)


def verify(library: Path, managed_root: Path) -> None:
    require(Path(sys.prefix).resolve() == managed_root,
            "qualification requires the specified managed-root Python")
    contract_path = ROOT / "contracts/json-number-v1/contract.json"
    contract = json.loads(contract_path.read_text())
    require(contract["schema"] == "templarity.abi-v0.2-json-number-amendment.v1",
            "JSON-number contract schema drift")
    predecessor = contract["cumulative_predecessor"]
    predecessor_path = ROOT / predecessor["path"]
    require(hashlib.sha256(predecessor_path.read_bytes()).hexdigest() ==
            predecessor["sha256"], "cumulative predecessor drift")

    prior_lock = json.loads((ROOT / "contracts/time-helper-v1/release-lock.json").read_text())
    lock = json.loads((ROOT / "contracts/json-number-v1/release-lock.json").read_text())
    require(lock["cells"] == prior_lock["cells"] and
            lock["platform"] == prior_lock["platform"] and
            lock["interpreter"] == prior_lock["interpreter"],
            "dependency or platform policy changed with JSON numbers")
    provision = load("json_number_provision", ROOT / "provisioning/provision.py")
    policy = provision.verify_support_policy(ROOT / "contracts/t4.5.6/support-policy.json")
    provision.verify_lock(ROOT / "contracts/json-number-v1/release-lock.json",
                          ROOT / "worker_v0_2/templarity_worker", policy)

    # Structural regression: neither conversion nor zero-significand inspection
    # may precede the parser's length guard, even if later code masks its error.
    parser_source = (ROOT / "src/json.cpp").read_text()
    number_body = parser_source.split("Status number(Value &output) {", 1)[1].split(
        "Status array(", 1)[0]
    guard = number_body.index("if (token.size() > limits_.maximum_number_token)")
    rejection = number_body.index("return kNumberTokenLimit;", guard)
    require(rejection < number_body.index("nonzero_significand(token)") and
            rejection < number_body.index("std::from_chars"),
            "parser number-token bound must precede significand inspection and conversion")

    from templarity_worker import engine, main as worker_main

    package_dir = Path(sysconfig.get_path("purelib")).resolve() / "templarity_worker"
    require(package_dir.is_relative_to(managed_root),
            "managed-root site-packages escapes the specified root")
    locked_files = {
        Path(item["path"]).name: item for item in lock["worker_artifact"]["files"]
    }
    for module, name in ((engine, "engine.py"), (worker_main, "main.py")):
        module_path = Path(module.__file__).resolve()
        require(module_path == package_dir / name,
                f"worker module {name} is not from the specified managed root")
        data = module_path.read_bytes()
        require(len(data) == locked_files[name]["bytes"] and
                hashlib.sha256(data).hexdigest() == locked_files[name]["sha256"],
                f"worker module {name} differs from the current release lock")

    legacy = load("json_number_abi", ROOT / "qualification/t4.5.4/verify.py")
    api = legacy.Api(library, managed_root)
    successes = [
        (b'{"value":1.0}', "1.0"),
        (b'{"value":-0.0}', "-0.0"),
        (b'{"value":1e-7}', "1e-07"),
        (b'{"value":1E+2}', "100.0"),
        (b'{"value":1.2300}', "1.23"),
        (b'{"value":-0.000e+700}', "-0.0"),
        (b'{"value":1.7976931348623157e308}', "1.7976931348623157e+308"),
        (b'{"value":5e-324}', "5e-324"),
    ]
    invalid = [b'{"value":-0}', b'{"value":1e309}', b'{"value":1e-4000}']
    try:
        for context, expected in successes:
            request, keep = api.make_request(source="{{ value }}", context=context)
            result, info = api.success(request, expected)
            require(bytes(info.rendered_sha256.bytes) ==
                    hashlib.sha256(expected.encode()).digest(),
                    "rendered number hash mismatch")
            api.lib.templarity_v0_2_result_release(result)

        request, keep = api.make_request(
            source="{{ value }}", context=b'{"value":1e-7}', policy=legacy.NATIVE_ONLY)
        api.failure(request, "FallbackDisabled", "DisabledByPolicy", 1)
        for context in invalid:
            request, keep = api.make_request(source="{{ value }}", context=context)
            api.failure(request, "InvalidRequest", "InvalidNumber", 1)

        exact_token = b"1." + b"0" * 765 + b"1"
        require(len(exact_token) == 768, "exact number-token test setup drift")
        request, keep = api.make_request(
            source="{{ value }}", context=b'{"value":' + exact_token + b'}',
            policy=legacy.NATIVE_ONLY)
        api.failure(request, "FallbackDisabled", "DisabledByPolicy", 1)
        request, keep = api.make_request(
            source="{{ value }}", context=b'{"value":' + exact_token + b'}')
        result, info = api.success(request, "1.0")
        api.lib.templarity_v0_2_result_release(result)
        long_token = exact_token + b"1"
        require(len(long_token) == 769, "number-token test setup drift")
        request, keep = api.make_request(
            source="{{ value }}", context=b'{"value":' + long_token + b'}',
            policy=legacy.NATIVE_ONLY)
        api.failure(request, "ResourceLimit", "NumberToken", 1)
    finally:
        api.release()

    limits = worker_main.LIMITS
    require(engine.strict_decode(b'{"value":' + exact_token + b'}', limits)["value"] == 1.0,
            "direct worker rejected exact-fit number token")
    for context, expected in successes:
        decoded = engine.strict_decode(context, limits)
        value = decoded["value"]
        require(type(value) is float and str(value) == expected,
                f"direct worker decoded {context!r} as {value!r}")
    require(math.copysign(1.0, engine.strict_decode(b'{"value":-0.0}', limits)["value"]) < 0,
            "direct worker lost negative-zero sign")
    for context in invalid:
        try:
            engine.strict_decode(context, limits)
        except engine.LogicalFailure as error:
            require((error.category, error.detail) == ("InvalidRequest", "InvalidNumber"),
                    f"direct worker used wrong failure for {context!r}")
        else:
            raise RuntimeError(f"direct worker accepted {context!r}")
    try:
        engine.strict_decode(b'{"value":' + long_token + b'}', limits)
    except engine.LogicalFailure as error:
        require((error.category, error.detail) == ("ResourceLimit", "NumberToken"),
                "direct worker used wrong number-token limit failure")
    else:
        raise RuntimeError("direct worker accepted an over-limit number token")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--managed-root", type=Path, required=True)
    args = parser.parse_args()
    verify(args.library.resolve(), args.managed_root.resolve())
    print("finite JSON-number successor: contract, lock, native ingress, and worker passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
