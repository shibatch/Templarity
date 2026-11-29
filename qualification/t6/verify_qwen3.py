#!/usr/bin/env python3
"""Qualify exactly the admitted Qwen3 hybrid and Instruct-2507 templates."""

import argparse
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import sys


sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT / "tools/t1_1")]

from admit_source import validate_record
from common import strict_json_bytes
from verify_derived import PROFILE, msg, pinned_bytes, render_abi, render_reference, require
from verify_legacy_text import load_module


def cases():
    user = msg("user", " Café 世界 ")
    assistant = msg("assistant", "\nAnswer.")
    declaration = {"type": "function", "function": {"name": "lookup", "description": "Café",
                   "parameters": {"type": "object", "properties": {"語": {"type": "string"}}}}}
    wrapped = {"id": "one", "function": {"name": "lookup",
               "arguments": {"語": "quoted \"\\\t", "numbers": [-0.0, 1e-7, 1e16]}}}
    direct = {"name": "lookup", "arguments": '{"already":"encoded"}'}
    definitions = {"tools": [declaration]}
    for case in [
        ("default", [user], True, {}, None),
        ("without-generation-prompt", [user], False, {}, None),
        ("thinking-disabled", [user], True, {"enable_thinking": False}, None),
        ("thinking-null", [user], True, {"enable_thinking": None}, None),
        ("thinking-true", [user], True, {"enable_thinking": True}, None),
        ("system-and-history", [msg("system", " Be exact. "), user, assistant, user], True, {}, None),
        ("late-system", [user, msg("system", "Update"), assistant], False, {}, None),
        ("system-only", [msg("system", "")], True, {}, None),
        ("absent-and-null-content", [{"role": "user"}, msg("assistant", None)], True, {}, None),
        ("structured-content", [msg("user", [{"type": "text", "text": "ignored"}])], True, {}, None),
        ("unknown-role", [msg("other", "not a turn"), user], True, {}, None),
        ("thinking-after-query", [user, msg("assistant", "<think>\nplan\n</think>\n\nresult")], False, {}, None),
        ("thinking-before-query", [user, msg("assistant", "<think>hidden</think>\nresult"), user], True, {}, None),
        ("explicit-reasoning", [user, msg("assistant", "\nresult", reasoning_content="\nplan\n")], False, {}, None),
        ("no-user-turn", [msg("assistant", "answer", reasoning_content="hidden")], True, {}, None),
        ("wrapped-tool-response-user", [user, msg("assistant", "call", reasoning_content="plan"),
                                        msg("user", "<tool_response>x</tool_response>"), assistant],
         False, {}, None),
        ("pure-tools-preamble", [user], True, definitions, None),
        ("tools-and-system", [msg("system", " Set the context. "), user], True, definitions, None),
        ("multiple-tools-and-results", [user, msg("assistant", "", tool_calls=[wrapped, direct]),
                                        msg("tool", "résultat"), msg("tool", None), assistant],
         True, definitions, None),
        ("assistant-text-and-call", [user, msg("assistant", "Checking.",
                                                tool_calls=[{"name": "lookup", "arguments": None}])],
         True, definitions, None),
        ("null-system", [msg("system", None), user], True, definitions, "TypeError"),
        ("no-messages", [], True, {}, "UndefinedError"),
        ("missing-arguments", [user, msg("assistant", "", tool_calls=[{"name": "lookup"}])],
         True, definitions, "TypeError"),
    ]:
        yield case, {}
    partial = [user, msg("assistant", "\nCafé 世界  \t\n")]
    yield ("continue-with-whitespace", partial, False, {}, None), {
        "continuation": "content", "track_generation": False,
    }
    yield ("continue-conflicts-with-tracking", partial, False, {}, "ConflictWithGenerationTracking"), {
        "continuation": True,
    }
    yield ("continue-final-field-missing", [user, {"role": "assistant"}], False, {},
           ("ContinuationFailure", "SelectedFieldMissing", 0x1804)), {
        "continuation": True, "track_generation": False,
    }


def verify(inputs, probe, library, managed_root):
    from tokenizers import Tokenizer
    from transformers.utils import chat_template_utils as hf

    lock = strict_json_bytes((PROFILE / "environment-lock.json").read_bytes())
    for package in ("transformers", "Jinja2", "MarkupSafe", "tokenizers"):
        require(version(package) == lock["runtime_distributions"][package], f"wrong {package} version")
    profile = strict_json_bytes((PROFILE / "profile.json").read_bytes())
    helper = next(item for item in profile["source_authority"]["source_files"]
                  if item["path"].endswith("/utils/chat_template_utils.py"))
    pinned_bytes(Path(hf.__file__), {"bytes": helper["utf8_bytes"], "sha256": helper["sha256"]})
    abi = load_module("qwen3_abi", ROOT / "qualification/t4.5.4/verify.py")
    retained = ROOT / "fixtures/t6/qwen3"
    manifest = strict_json_bytes((retained / "manifest.json").read_bytes())
    require(manifest["schema"] == "templarity.t6-qwen3-native-evidence.v1" and
            set(manifest["models"]) == {"qwen3-0.6b", "qwen3-14b", "qwen3-30b-a3b-instruct-2507"},
            "Qwen3 evidence inventory drift")
    for slug, item in manifest["models"].items():
        external = inputs / slug
        evidence = retained / slug
        record_bytes = (evidence / "admission-record.json").read_bytes()
        record = strict_json_bytes(record_bytes)
        require((external / "tree-evidence.json").read_bytes() ==
                (evidence / "tree-evidence.json").read_bytes(), f"{slug}: wrong tree")
        require(validate_record(record, external) == record_bytes, f"{slug}: invalid admission record")
        require(set(item["external"]) == {"LICENSE", "README.md", "tokenizer_config.json",
                                         "tokenizer.json", "generation_config.json"},
                f"{slug}: incomplete external inventory")
        for file, pin in item["external"].items():
            data = pinned_bytes(external / file, pin)
            if "lfs_sha256" in pin:
                require(pin["lfs_sha256"] == pin["sha256"], f"{slug}: wrong LFS payload")
            else:
                header = f"blob {len(data)}\0".encode("ascii")
                require(hashlib.sha1(header + data, usedforsecurity=False).hexdigest() == pin["git_blob"],
                        f"{slug}: wrong Git blob: {file}")
        require(not (external / "chat_template.jinja").exists(), f"{slug}: template override")
        config = strict_json_bytes((external / "tokenizer_config.json").read_bytes())
        source = config["chat_template"]
        source_digest = record["source"]["sha256"].removeprefix("sha256:")
        tokenizer_id = "sha256:" + item["external"]["tokenizer.json"]["sha256"]
        native = abi.Api(library, None)
        compared = abi.Api(library, managed_root)
        rendered = []
        failures = 0
        try:
            for case, options in cases():
                name, _, _, _, error = case
                if isinstance(error, tuple) or error == "ConflictWithGenerationTracking":
                    expected, spans = None, None
                else:
                    expected, spans = render_reference(source, "qwen3", case, **options)
                if name == "thinking-disabled":
                    expected_tail = "<|im_start|>assistant\n"
                    if item["variant"] == "hybrid":
                        expected_tail += "<think>\n\n</think>\n\n"
                    require(expected.endswith(expected_tail), f"{slug}: wrong variant generation suffix")
                try:
                    observed = render_abi(abi, native, source, source_digest, case, tokenizer_id,
                                          expected, spans, policy=abi.NATIVE_ONLY, backend=1, **options)
                    render_abi(abi, compared, source, source_digest, case, tokenizer_id,
                               expected, spans, policy=abi.COMPARE, backend=3, **options)
                except RuntimeError as exc:
                    raise RuntimeError(f"{slug}/{name}: {exc}") from exc
                if error is None:
                    rendered.append((name, observed))
                else:
                    failures += 1
        finally:
            native.release()
            compared.release()
        subjects = rendered + [("turn-start", "<|im_start|>"), ("turn-end", "<|im_end|>")]
        reference = Tokenizer.from_file(str(external / "tokenizer.json"))
        texts = [content for _, content in subjects]
        expected_tokens = [reference.encode(text, add_special_tokens=False).ids for text in texts]
        require(all(len(ids) == 1 for ids in expected_tokens[-2:]), f"{slug}: non-atomic turn markers")
        result = subprocess.run([probe, external], input=json.dumps(texts), text=True, check=True,
                                capture_output=True, timeout=45)
        for (name, _), tokens, expected in zip(subjects, json.loads(result.stdout), expected_tokens, strict=True):
            require(tokens == expected, f"{slug}/{name}: different Vulformer HF token IDs")
        require((len(rendered), failures, len(subjects)) == (21, 5, 23), f"{slug}: case inventory drift")
        print(f"{slug}: {len(rendered)} native/compared renders, {failures} errors, "
              f"{len(subjects)} host token sequences", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("reference-inputs", "host-tokenizer-probe", "library", "managed-root"):
        parser.add_argument("--" + argument, type=Path, required=True)
    args = parser.parse_args()
    verify(*(path.resolve(strict=True) for path in
             (args.reference_inputs, args.host_tokenizer_probe, args.library, args.managed_root)))
