#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "worker/package-manifest.json"


class Failure(Exception):
    pass


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def normalized_main(data: bytes) -> bytes:
    replacement = b'WORKER = "<SELF>"'
    lines = data.splitlines(keepends=True)
    matches = [index for index, line in enumerate(lines) if line.startswith(b"WORKER = ")]
    if len(matches) != 1:
        raise Failure("worker identity assignment is not unique")
    ending = b"\n" if lines[matches[0]].endswith(b"\n") else b""
    lines[matches[0]] = replacement + ending
    return b"".join(lines)


def verify_package() -> dict[str, object]:
    manifest = json.loads(MANIFEST.read_bytes())
    if manifest.get("schema") != "templarity.worker-package-manifest.v1":
        raise Failure("worker manifest schema mismatch")
    digests: dict[str, str] = {}
    for artifact in manifest["artifacts"]:
        path = ROOT / artifact["path"]
        data = path.read_bytes()
        if len(data) != artifact["bytes"]:
            raise Failure(f"worker artifact byte count mismatch: {artifact['path']}")
        if "normalized_sha256" in artifact:
            digest = sha256(normalized_main(data))
            expected = artifact["normalized_sha256"]
        else:
            digest = sha256(data)
            expected = artifact["sha256"]
        if digest != expected:
            raise Failure(f"worker artifact digest mismatch: {artifact['path']}")
        digests[artifact["path"]] = digest
    descriptor = manifest["identity_basis"]["descriptor"].encode()
    identity = "urn:templarity:worker:sha256:" + sha256(descriptor)
    if identity != manifest["worker_implementation_identity"]:
        raise Failure("worker implementation identity mismatch")
    main = (ROOT / "worker/templarity_worker/main.py").read_text(encoding="utf-8")
    declared = re.search(r'^WORKER = "([^"]+)"$', main, re.MULTILINE)
    if declared is None or declared.group(1) != identity:
        raise Failure("worker source does not declare calculated identity")
    return manifest


def verify_environment(python: Path, worker: Path, manifest: dict[str, object]) -> None:
    if not python.is_absolute() or not worker.is_absolute() or not worker.is_file():
        raise Failure("qualification paths must be existing absolute files")
    program = """
import hashlib, importlib.metadata, json, pathlib, sys, transformers, templarity_worker.main as worker_module
root = pathlib.Path(transformers.__file__).parent
sources = {}
for relative in ('utils/chat_template_utils.py','tokenization_utils_base.py','processing_utils.py','utils/import_utils.py','__init__.py','dependency_versions_table.py'):
    data = (root / relative).read_bytes()
    sources[relative] = [len(data), hashlib.sha256(data).hexdigest()]
class ReturnedNone:
    def render_jinja_template(self, **_kwargs):
        return None
post_render_type_error_escaped = False
try:
    worker_module.invoke_reference(ReturnedNone(), {'messages':[]}, '', {}, False, False)
except TypeError:
    post_render_type_error_escaped = True
print(json.dumps({'python':list(sys.version_info[:3]),'implementation':sys.implementation.name,
 'versions':{name:importlib.metadata.version(name) for name in ('Jinja2','MarkupSafe','transformers','templarity-worker')},
 'sources':sources,'worker_file':worker_module.__file__,'worker_identity':worker_module.WORKER,
 'supported_bits':list(worker_module.SUPPORTED_BITS),
 'post_render_type_error_escaped':post_render_type_error_escaped},sort_keys=True,separators=(',',':')))
    """
    completed = subprocess.run([str(python), "-c", program], check=True, text=True,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    observed = json.loads(completed.stdout)
    expected_sources = {
        "utils/chat_template_utils.py": [26143, "3125114cf05646e7bc526ec30a6838da15bc9aa4591e42527e1012eaca3d276d"],
        "tokenization_utils_base.py": [182540, "97341112deb0fddb89aeba99289f30f75bdc126530e43e2544a673d0df826df3"],
        "processing_utils.py": [118640, "77386cb128481c3bc5bd330f6a6687d69822e9eacb8072d2f3c3fc930f426483"],
        "utils/import_utils.py": [120482, "e318738bfb300c41a34b687ce59243737fd3dd7c285549b61fd4a5c7bcb177f9"],
        "__init__.py": [41741, "ef4501a91ea73c54e6cf7957ce4bd466b332c0458e8eb45dec5178e652300e3f"],
        "dependency_versions_table.py": [3142, "d66078bb8ae54ddcad853a8659355f7760a4478ebd98c89093f0a39b810ef23a"],
    }
    if observed["implementation"] != "cpython" or observed["python"] != [3, 14, 4]:
        raise Failure("worker Python identity mismatch")
    if observed["versions"] != {"Jinja2":"3.1.6","MarkupSafe":"3.0.3",
                                "templarity-worker":"0.1.0","transformers":"5.15.0.dev0"}:
        raise Failure("worker distribution identity mismatch")
    if observed["sources"] != expected_sources:
        raise Failure("worker Transformers source identity mismatch")
    if observed["supported_bits"] != [0, 1, 2, 3, 9, 11, 33, 65, 8193]:
        raise Failure("worker requirements-tuple inventory mismatch")
    if observed["post_render_type_error_escaped"] is not True:
        raise Failure("post-render TypeError was normalized as a template failure")
    installed_main = Path(observed["worker_file"]).read_bytes()
    artifact = next(item for item in manifest["artifacts"]
                    if item["path"] == "worker/templarity_worker/main.py")
    if sha256(normalized_main(installed_main)) != artifact["normalized_sha256"] or \
            observed["worker_identity"] != manifest["worker_implementation_identity"]:
        raise Failure("installed worker implementation identity mismatch")
    first_line = worker.read_bytes().splitlines()[0]
    if first_line != b"#!" + str(python).encode():
        raise Failure("worker executable does not bind the qualified Python")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--python", type=Path)
    parser.add_argument("--worker", type=Path)
    arguments = parser.parse_args()
    manifest = verify_package()
    if (arguments.python is None) != (arguments.worker is None):
        raise Failure("--python and --worker must be supplied together")
    if arguments.python is not None:
        verify_environment(arguments.python, arguments.worker, manifest)
    print("PASS: T3.3 worker package and environment qualification")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Failure as error:
        print(f"FAIL: {error}", file=sys.stderr)
        raise SystemExit(1) from None
