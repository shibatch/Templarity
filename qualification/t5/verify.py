#!/usr/bin/env python3
"""Qualify parent-owned selection using an offline wheelhouse and real ABI."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile


REPO = Path(__file__).resolve().parents[2]
DEADLINE = REPO / "tools/run_with_deadline.sh"


def run(*args, environment=None):
    return subprocess.run(
        [DEADLINE, "120", *args], env=environment, check=True,
        stdout=subprocess.PIPE, text=True,
    ).stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interpreter", required=True, type=Path)
    parser.add_argument("--wheelhouse", required=True, type=Path)
    args = parser.parse_args()
    scratch = Path.home() / "tmp"
    scratch.mkdir(exist_ok=True)
    env = os.environ.copy()
    for name in ("DESTDIR", "TEMPLARITY_CPACK_STAGING", "T5_INTERPRETER", "T5_WHEELHOUSE"):
        env.pop(name, None)

    with tempfile.TemporaryDirectory(prefix="templarity-t5-verify.", dir=scratch) as work:
        root = Path(work)
        build, deferred, ready = (root / name for name in ("build", "deferred", "ready"))
        run(
            "cmake", "-S", REPO / "qualification/t5/embedded-parent", "-B", build,
            "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Debug",
            f"-DTEMPLARITY_SOURCE_DIR={REPO}", "-DTEMPLARITY_FALLBACK_POLICY=REQUIRED",
            f"-DTEMPLARITY_FALLBACK_INTERPRETER={root / 'unavailable'}",
            "-DCMAKE_INSTALL_DATADIR=resources",
            "-DCMAKE_INSTALL_LIBEXECDIR=helpers",
            environment=env,
        )
        run("cmake", "--build", build, "--parallel", str(os.cpu_count() or 1), environment=env)
        run("cmake", "--install", build, "--prefix", deferred, environment=env)
        consumer = deferred / "bin/t5_consumer"
        relative = run(consumer, "--print-managed-root-relative", environment=env).strip()
        expected = "resources/Templarity/private-fallback-v0.2"
        if relative != expected or (deferred / expected).exists():
            raise RuntimeError("support-only registration provisioned or mislocated the root")
        run(consumer, environment=env)

        install_env = env | {
            "T5_INTERPRETER": str(args.interpreter.resolve(strict=True)),
            "T5_WHEELHOUSE": str(args.wheelhouse.resolve(strict=True)),
        }
        run("cmake", "--install", build, "--prefix", ready, environment=install_env)
        for _ in range(2):
            run(ready / "bin/t5_consumer", "--render-prefix", ready, environment=env)
    print("T5 embedded parent: support-only native install and two destination-backed ABI renders passed")


if __name__ == "__main__":
    main()
