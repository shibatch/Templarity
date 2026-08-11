#!/usr/bin/env python3
"""Run retained qualification from an extracted T4.3 development tree."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


class QualificationError(RuntimeError):
    pass


def run(command: list[str], root: Path, environment: dict[str, str]) -> None:
    print("+", " ".join(command), flush=True)
    result = subprocess.run(command, cwd=root, env=environment, timeout=600, check=False)
    if result.returncode:
        raise QualificationError(f"qualification command failed ({result.returncode}): {' '.join(command)}")


def write_git_shim(directory: Path, evidence_path: Path) -> Path:
    shim = directory / "git"
    source = r'''#!/usr/bin/env python3
import json, os, pathlib, sys
evidence=json.loads(pathlib.Path(os.environ["TEMPLARITY_PACKAGE_GIT_EVIDENCE"]).read_text())
args=sys.argv[1:]
if args and args[0]=="diff":
    raise SystemExit(0)
if args and args[0]=="ls-files":
    paths=evidence["current_paths"]
elif len(args)>=4 and args[:3]==["ls-tree","-r","--name-only"]:
    paths=evidence["historical_paths"].get(args[3],[])
else:
    print("package git shim rejected unsupported command",file=sys.stderr); raise SystemExit(2)
selectors=args[args.index("--")+1:] if "--" in args else []
def selected(path):
    return not selectors or any(path==value.rstrip("/") or path.startswith(value.rstrip("/")+"/") for value in selectors)
for path in paths:
    if selected(path): print(path)
'''
    shim.write_text(source, encoding="utf-8")
    shim.chmod(0o755)
    return shim


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle-root", required=True, type=Path, help="extracted development bundle top directory")
    parser.add_argument("--reference-python", required=True, type=Path)
    parser.add_argument("--validator-python", required=True, type=Path)
    parser.add_argument("--worker-python", required=True, type=Path)
    parser.add_argument("--worker", required=True, type=Path)
    parser.add_argument("--library", required=True, type=Path)
    parser.add_argument("--nonexistent-worker", required=True, type=Path)
    args = parser.parse_args()
    bundle = args.bundle_root.resolve(); root = bundle / "tree"
    evidence = bundle / "package-git-evidence.json"
    if not root.is_dir() or (root / ".git").exists() or not evidence.is_file():
        raise QualificationError("not a closed extracted development bundle")
    scratch_parent = Path.home() / "tmp"; scratch_parent.mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix="templarity-t4.3-package-qualification-", dir=scratch_parent))
    try:
        shim_dir = scratch / "bin"; shim_dir.mkdir()
        write_git_shim(shim_dir, evidence)
        package_home = scratch / "home"; (package_home / "tmp").mkdir(parents=True)
        environment = {
            **os.environ, "LC_ALL": "C", "TZ": "UTC", "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONHASHSEED": "1", "TEMPLARITY_PACKAGE_GIT_EVIDENCE": str(evidence),
            "HOME": str(package_home), "PATH": str(shim_dir) + os.pathsep + os.environ.get("PATH", ""),
        }
        reference = str(args.reference_python.absolute()); validator = str(args.validator_python.absolute())
        worker_python = str(args.worker_python.absolute()); worker = str(args.worker.absolute()); library = str(args.library.absolute())
        run([reference, "qualification/hf-transformers-b3a36037-cpython314-jinja316-v1/verify_probe.py"], root, environment)
        run([reference, "qualification/t1.1/verify.py"], root, environment)
        run([reference, "qualification/t1.2/verify.py"], root, environment)
        run([reference, "qualification/t1.3/verify.py", "--mode", "full"], root, environment)
        run([reference, "qualification/t1.4/verify.py", "--mode", "full"], root, environment)
        t0_3_checks = "schemas,valid_messages,invalid_case_inventory,executable_schema_mutations,contexts,capabilities,numeric_maps,limits,framing,transition_inventory,header,dependencies,manifests,frozen_baseline"
        run([validator, "qualification/t0.3/verify_contract.py", "--checks", t0_3_checks], root, environment)
        run([reference, "qualification/t3.3/verify.py", "--python", worker_python, "--worker", worker], root, environment)
        run([reference, "qualification/t3.5/verify.py", "--mode", "full", "--library", library, "--worker", worker, "--nonexistent-worker", str(args.nonexistent_worker.resolve())], root, environment)
    finally:
        shutil.rmtree(scratch)
    print(json.dumps({"schema": "templarity.t4.3-development-qualification.v1", "checks": 8, "result": "pass"}, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (OSError, QualificationError, subprocess.SubprocessError) as error:
        raise SystemExit(f"qualification failed: {error}")
