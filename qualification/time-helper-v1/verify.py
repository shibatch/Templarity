#!/usr/bin/env python3
"""Verify the effective strftime_now successor through the real ABI worker."""

from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import importlib.util
import json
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
            "direct-engine checks require the specified managed-root Python")
    contract = json.loads((ROOT / "contracts/time-helper-v1/contract.json").read_text())
    require(contract["schema"] == "templarity.abi-v0.2-time-helper-amendment.v1",
            "time-helper contract schema drift")
    require(contract["effective_rule"]["global"] == "strftime_now" and
            contract["effective_rule"]["call"] ==
            "datetime.now().strftime(format) at each executed call",
            "time-helper behavior drift")
    require(contract["effective_rule"]["signature"] ==
            "one required positional-or-keyword argument named format; format_value is not an accepted keyword",
            "time-helper keyword signature drift")
    old = json.loads((ROOT / "contracts/t4.5.8/release-lock.json").read_text())
    lock = json.loads((ROOT / "contracts/time-helper-v1/release-lock.json").read_text())
    require(lock["cells"] == old["cells"] and lock["platform"] == old["platform"] and
            lock["interpreter"] == old["interpreter"],
            "dependency or platform policy changed with the helper")
    provision = load("time_helper_provision", ROOT / "provisioning/provision.py")
    policy = provision.verify_support_policy(
        ROOT / "contracts/t4.5.6/support-policy.json")
    provision.verify_lock(ROOT / "contracts/time-helper-v1/release-lock.json",
                          ROOT / "worker_v0_2/templarity_worker", policy)

    legacy = load("time_helper_abi", ROOT / "qualification/t4.5.4/verify.py")
    api = legacy.Api(library, managed_root)
    try:
        source = "{{ strftime_now('literal') }}"
        request, keep = api.make_request(source=source)
        result, info = api.success(request, "literal")
        require(bytes(info.selected_source_sha256.bytes) ==
                hashlib.sha256(source.encode()).digest(),
                "selected source hash mismatch")
        require(bytes(info.rendered_sha256.bytes) ==
                hashlib.sha256(b"literal").digest(),
                "rendered hash mismatch")
        api.lib.templarity_v0_2_result_release(result)

        source = "{{ strftime_now(format='literal') }}"
        request, keep = api.make_request(source=source)
        result, info = api.success(request, "literal")
        api.lib.templarity_v0_2_result_release(result)

        before = datetime.now().strftime("%Y-%m-%d")
        request, keep = api.make_request(source="{{ strftime_now('%Y-%m-%d') }}")
        result, info = api.success(request)
        rendered = legacy.raw(info.rendered_utf8).decode()
        after = datetime.now().strftime("%Y-%m-%d")
        require(rendered in {before, after},
                f"worker date {rendered!r} differs from local clock bracket")
        require(bytes(info.rendered_sha256.bytes) ==
                hashlib.sha256(rendered.encode()).digest(),
                "dynamic rendered hash mismatch")
        api.lib.templarity_v0_2_result_release(result)

        request, keep = api.make_request(source="{{ strftime_now(1) }}")
        api.failure(request, "TemplateEvaluation", "InvalidOperation", 1)
        request, keep = api.make_request(
            source="{{ strftime_now(format_value='literal') }}")
        api.failure(request, "TemplateEvaluation", "InvalidOperation", 1)
        request, keep = api.make_request(
            source="{{ strftime_now('%Y') }}", policy=legacy.NATIVE_ONLY)
        api.failure(request, "FallbackDisabled", "DisabledByPolicy", 1)
        request, keep = api.make_request(source="{{ [1]|random }}")
        api.failure(request, "UnsupportedEnvironment", "RandomUnavailable", 1)
    finally:
        api.release()

    from templarity_worker import engine, main as worker_main

    package_dir = Path(sysconfig.get_path("purelib")).resolve() / "templarity_worker"
    require(package_dir.is_relative_to(managed_root),
            "managed-root site-packages escapes the specified root")
    locked_files = {
        Path(item["path"]).name: item
        for item in lock["worker_artifact"]["files"]
    }
    for module, name in ((engine, "engine.py"), (worker_main, "main.py")):
        module_path = Path(module.__file__).resolve()
        require(module_path == package_dir / name,
                f"direct-engine module {name} is not from the specified managed root")
        data = module_path.read_bytes()
        require(len(data) == locked_files[name]["bytes"] and
                hashlib.sha256(data).hexdigest() == locked_files[name]["sha256"],
                f"direct-engine module {name} differs from the current release lock")

    LIMITS = worker_main.LIMITS

    class FakeMoment:
        def __init__(self, sequence: int) -> None:
            self.sequence = sequence

        def strftime(self, _format: str) -> str:
            return str(self.sequence)

    class FakeClock:
        calls = 0

        @classmethod
        def now(cls) -> FakeMoment:
            cls.calls += 1
            return FakeMoment(cls.calls)

    real_clock = engine.datetime
    try:
        engine.datetime = FakeClock
        repeated = engine.make_environment(LIMITS)
        template = repeated.from_string(
            "{{ strftime_now('%Y') }}|{{ strftime_now('%Y') }}")
        rendered, _spans = engine.render_bounded(repeated, template, {}, LIMITS)
        require(rendered == "1|2" and FakeClock.calls == 2,
                "helper must read the clock at each executed call")
    finally:
        engine.datetime = real_clock

    tiny = dict(LIMITS, rendered_utf8=3)
    environment = engine.make_environment(tiny)
    template = environment.from_string("{{ strftime_now('long') }}")
    try:
        engine.render_bounded(environment, template, {}, tiny)
    except engine.LogicalFailure as error:
        require((error.category, error.detail) == ("ResourceLimit", "RenderedUtf8"),
                "helper output used the wrong bound failure")
    else:
        raise RuntimeError("helper output bypassed rendered UTF-8 bound")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--managed-root", type=Path, required=True)
    args = parser.parse_args()
    verify(args.library.resolve(), args.managed_root.resolve())
    print("strftime_now successor: lock, real ABI, local clock, errors, and bounds passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
