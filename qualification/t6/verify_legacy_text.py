#!/usr/bin/env python3
"""Compare the admitted T1.2 text corpus with the v0.2 managed renderer."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True

ABSENT, NULL, FALSE, TRUE, FIELD = range(5)
NATIVE = 1
COMPARED = 3
ERRORS = {
    "jinja2.exceptions.UndefinedError": ("UndefinedUse", "UndefinedOperation"),
    "builtins.TypeError": ("TemplateEvaluation", "InvalidOperation"),
    "jinja2.exceptions.TemplateError": ("TemplateControlled", "RaisedByTemplate"),
}
TOKENIZER_JSON = (
    1795188, "11c08db21487c885d8c792180f0be237f6a261b89a46f128a6a80a3aa4bd1720",
)
GENERATION_CONFIGS = {
    "mistral-7b-instruct-v0.1": (
        116, "afcf2a1da583dbeb66bb367a759713901e23ce19ed83ed8f5a21b0e877addd5b"),
    "mistral-7b-instruct-v0.2": (
        111, "104f69e9625993a0839aff79b17f7a0aa73b0954ef8f7e7665aa50b5ef1d4454"),
    "mixtral-8x7b-instruct-v0.1": (
        116, "40e6ecbcedfc2b67b7fa8ba37216c9546c18c00242020b2b34f0b58c3558f680"),
}


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def project(request: dict) -> dict:
    """Project the retained v1 inputs without creating or coercing missing values."""
    options = request["options"]
    if options.keys() - {"add_generation_prompt", "continue_final_message"}:
        raise ValueError("unexpected legacy option")
    context = {"messages": request["messages"]}
    for special in request["special_tokens"]:
        context[special["name"]] = special["value"]

    generation = ABSENT
    if "add_generation_prompt" in options:
        generation = {None: NULL, False: FALSE, True: TRUE}[options["add_generation_prompt"]]
    continuation = ABSENT
    field = ""
    if "continue_final_message" in options:
        setting = options["continue_final_message"]
        if setting is None:
            continuation = NULL
        elif setting["enabled"]:
            continuation = FIELD
            field = setting["final_field"]
        else:
            continuation = FALSE
    return {
        "source": request["template"]["bundle"]["source"],
        "context": json.dumps(context, ensure_ascii=False, separators=(",", ":")).encode(),
        "generation": generation,
        "continuation": continuation,
        "continuation_field": field,
        "tokenizer": request["tokenizer_identity"],
    }


def check_token_ids(slug: str, directory: Path, probe: Path,
                    rendered: list[tuple[str, str]]) -> int:
    from tokenizers import Tokenizer, __version__

    if __version__ != "0.22.2":
        raise RuntimeError("host parity needs reference tokenizers 0.22.2")
    source_config = ROOT / "fixtures/t1.2/sources" / slug / "tokenizer_config.json"
    if (directory / "chat_template.jinja").exists():
        raise RuntimeError(f"{slug}: tokenizer-only input has a template override")
    if (directory / source_config.name).read_bytes() != source_config.read_bytes():
        raise RuntimeError(f"{slug}: tokenizer_config.json differs from admitted input")
    for name, (size, sha256) in (
        ("tokenizer.json", TOKENIZER_JSON),
        ("generation_config.json", GENERATION_CONFIGS[slug]),
    ):
        path = directory / name
        if path.stat().st_size != size or hashlib.sha256(path.read_bytes()).hexdigest() != sha256:
            raise RuntimeError(f"{slug}: tokenizer input identity differs: {name}")

    reference = Tokenizer.from_file(str(directory / "tokenizer.json"))
    subjects = [*rendered, ("bos-atomic", "<s>"), ("eos-atomic", "</s>")]
    texts = [text for _, text in subjects]
    expected = [reference.encode(text, add_special_tokens=False).ids for text in texts]
    if expected[-2:] != [[1], [2]]:
        raise RuntimeError(f"{slug}: reference BOS/EOS are not the expected atomic tokens")
    response = subprocess.run(
        [probe, directory], input=json.dumps(texts), text=True,
        stdout=subprocess.PIPE, check=True, timeout=20,
    )
    for (case, _), observed, tokens in zip(subjects, json.loads(response.stdout), expected, strict=True):
        if observed != tokens:
            raise RuntimeError(f"{slug}/{case}: complete host token ID sequence differs")
    return len(subjects)


def check_context_system_message(abi, native, compared, source: str) -> None:
    """Check variable binding outside the frozen v0.1 request shape."""
    user = {"role": "user", "content": "Hello"}
    for name, messages, instruction, expected in (
        ("context", [user], "Important instruction", "<s> [INST] Important instruction\n\nHello [/INST]"),
        ("empty-context", [user], "", "<s> [INST] \n\nHello [/INST]"),
        ("null-context", [user], None, None),
        ("leading-system", [{"role": "system", "content": "Leading instruction"}, user],
         "Ignored", "<s> [INST] Leading instruction\n\nHello [/INST]"),
        ("missing-leading-content", [{"role": "system"}, user], "Ignored", "<s> [INST] Hello [/INST]"),
    ):
        context = {"bos_token": "<s>", "system_message": instruction, "messages": messages}
        request, keep = native.make_request(
            source=source, operation=f"system-message-{name}".encode(), context=json.dumps(context).encode())
        for arm, policy, backend in (
            (native, abi.NATIVE_ONLY, NATIVE),
            (compared, abi.ALLOW_PYTHON, NATIVE),
            (compared, abi.COMPARE, COMPARED),
        ):
            request.fallback_policy = policy
            if expected is None:
                arm.failure(request, "TemplateEvaluation", "InvalidOperation", abi.VIEW_PRESENT)
            else:
                result, info = arm.success(request)
                try:
                    abi.require(abi.raw(info.rendered_utf8) == expected.encode() and info.backend == backend,
                                f"{name}: context system_message or backend differs for policy {policy}")
                finally:
                    arm.lib.templarity_v0_2_result_release(result)


def verify(library: Path, managed_root: Path, tokenizer_inputs: Path | None,
           host_probe: Path | None) -> None:
    oracle = load_module("t6_t12", ROOT / "qualification/t1.2/verify.py")
    abi = load_module("t6_abi", ROOT / "qualification/t4.5.4/verify.py")
    oracle.check_admissions()
    # The admitted records and reference captures are reused, not regenerated.
    oracle.check_manifest_file("fixtures/t1.2/fixture-manifest.json")
    for slug, (revision, _) in oracle.SOURCES.items():
        path = ROOT / "fixtures/t1.2/oracles" / f"{slug}.json"
        data = path.read_bytes()
        record = oracle.strict_json_bytes(data)
        oracle.validate_oracle(record, slug, data)
        source_hash = bytes.fromhex(record["source"]["decoded_template_identity"].removeprefix("sha256:"))
        api = abi.Api(library, managed_root)
        native = abi.Api(library, None)
        successes = failures = 0
        rendered = []
        try:
            for case in record["cases"]:
                try:
                    operation = f"t6-{case['id']}".encode()
                    projected = project(case["request"])
                    request, keep = native.make_request(operation=operation, policy=abi.NATIVE_ONLY,
                                                        **projected)
                    outcome = case["outcome"]
                    if outcome["kind"] == "error":
                        category, detail = ERRORS[outcome["error"]["exception_type"]]
                        native.failure(request, category, detail, abi.VIEW_PRESENT)
                        request.fallback_policy = abi.COMPARE
                        api.failure(request, category, detail, abi.VIEW_PRESENT)
                        failures += 1
                        continue
                    expected = outcome["result"]["rendered_utf8"].encode()
                    for arm, policy, backend in ((native, abi.NATIVE_ONLY, NATIVE),
                                                 (api, abi.COMPARE, COMPARED)):
                        request.fallback_policy = policy
                        result, info = arm.success(request)
                        try:
                            observed = abi.raw(info.rendered_utf8)
                            abi.require(observed == expected, "rendered bytes differ")
                            abi.require(info.backend == backend, "unexpected backend")
                            abi.require(abi.raw(info.operation_id) == operation and
                                        info.template_kind == abi.SINGLE and
                                        bytes(info.selected_source_sha256.bytes) == source_hash and
                                        bytes(info.rendered_sha256.bytes) == hashlib.sha256(expected).digest(),
                                        "result correlation differs")
                            tokenization = outcome["result"]["tokenization_contract"]
                            abi.require(abi.raw(info.tokenizer_identity) == projected["tokenizer"].encode() and
                                        info.add_special_tokens == int(tokenization["add_special_tokens"]) and
                                        info.generation_spans.count == 0,
                                        "host handoff differs")
                        finally:
                            arm.lib.templarity_v0_2_result_release(result)
                    rendered.append((case["id"], expected.decode()))
                    successes += 1
                except Exception as error:
                    raise RuntimeError(f"{slug}/{case['id']}: {error}") from error
            try:
                # The authenticated tokenizer container provides the exact separately
                # tested source without altering the historical request/fixture inventory.
                config = ROOT / "fixtures/t1.2/sources" / slug / "tokenizer_config.json"
                source = oracle.strict_json_bytes(config.read_bytes())["chat_template"]
                check_context_system_message(abi, native, api, source)
            except Exception as error:
                raise RuntimeError(f"{slug}/system_message: {error}") from error
        finally:
            native.release()
            api.release()
        host = ""
        if tokenizer_inputs is not None and host_probe is not None:
            count = check_token_ids(slug, tokenizer_inputs / slug, host_probe, rendered)
            host = f", {count} exact host token sequences"
        print(f"{slug}@{revision}: {successes} byte matches, {failures} classified errors{host}; "
              "5 system_message regressions", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--managed-root", type=Path, required=True)
    parser.add_argument("--tokenizer-inputs", type=Path)
    parser.add_argument("--host-tokenizer-probe", type=Path)
    args = parser.parse_args()
    if (args.tokenizer_inputs is None) != (args.host_tokenizer_probe is None):
        parser.error("tokenizer inputs and a host tokenizer probe must be supplied together")
    verify(
        args.library.resolve(strict=True),
        args.managed_root.resolve(strict=True),
        args.tokenizer_inputs.resolve(strict=True) if args.tokenizer_inputs else None,
        args.host_tokenizer_probe.resolve(strict=True) if args.host_tokenizer_probe else None,
    )


if __name__ == "__main__":
    main()
