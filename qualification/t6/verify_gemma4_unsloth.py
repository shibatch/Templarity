#!/usr/bin/env python3
"""Qualify Gemma 4 Unsloth GGUF template bytes through the real v0.2 ABI."""

import argparse
from importlib.metadata import version
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from verify_derived import PROFILE, digest, render_abi, render_reference, require
from verify_gemma4 import FIXTURES, ROOT, cases, msg, native_boundaries, pinned_bytes
from verify_legacy_text import load_module


def argument_cases():
    def turn(function):
        return [msg("user", "Find café"), msg("assistant", "", tool_calls=[{"function": function}])]

    for label, arguments, emitted in (
        ("braced", ' \u3000{ "query": "café", "options": {"n": 1} }\u0085\n',
         ' "query": "café", "options": {"n": 1} '),
        ("not-json", "{not JSON}", "not JSON"),
        ("one-brace-pair", "{{raw}}", "{raw}"),
        ("unbraced", ' \t\u00a0"query": "café"\n ', ' \t\u00a0"query": "café"\n '),
        ("open-brace-only", "\t{\t", "\t{\t"),
        ("close-brace-only", "\t}\t", "\t}\t"),
        ("empty-mapping-string", "{}", ""),
        ("empty-string", "", ""),
        ("whitespace-string", "\t \u2003", "\t \u2003"),
        ("array", ["ignored"], ""),
        ("boolean", True, ""),
        ("number", 12.5, ""),
    ):
        case = ("unsloth-" + label, turn({"name": "lookup", "arguments": arguments}),
                True, {"bos_token": "<bos>"}, None)
        yield case, emitted
    yield ("unsloth-missing-args", turn({"name": "lookup"}), True, {"bos_token": "<bos>"}, None), ""


def verify(template, library, managed_root):
    from transformers.utils import chat_template_utils as hf

    lock = json.loads((PROFILE / "environment-lock.json").read_bytes())
    for package in ("transformers", "Jinja2", "MarkupSafe"):
        require(version(package) == lock["runtime_distributions"][package], f"wrong {package} version")
    profile = json.loads((PROFILE / "profile.json").read_bytes())
    helper = next(item for item in profile["source_authority"]["source_files"]
                  if item["path"].endswith("/utils/chat_template_utils.py"))
    pinned_bytes(Path(hf.__file__), {"bytes": helper["utf8_bytes"], "sha256": helper["sha256"]})
    identity = "845f1ee48e39fc942fe190da9df6a1c5db229e17a96ea08966ad1c9274e73d1b"
    source = pinned_bytes(template, {"bytes": 18924, "sha256": identity}).decode()
    tokenizer = "sha256:" + digest(b"render-only qualification; no tokenizer loaded")
    abi = load_module("gemma4_unsloth_abi", ROOT / "qualification/t4.5.4/verify.py")
    native = abi.Api(library, None)
    managed = abi.Api(library, managed_root)
    policies = ((native, abi.NATIVE_ONLY, 1), (managed, abi.ALLOW_PYTHON, 1),
                (managed, abi.COMPARE, 3))

    def check(case, options, emitted=None):
        try:
            if isinstance(case[-1], tuple) or case[-1] == "ConflictWithGenerationTracking":
                expected, spans = None, None  # Known contract failures outside Jinja.
            else:
                expected, spans = render_reference(source, "gemma4", case, **options)
            if emitted is not None:
                require(f"<|tool_call>call:lookup{{{emitted}}}<tool_call|>" in expected,
                        "unexpected reference treatment of tool arguments")
            for api, policy, backend in policies:
                render_abi(abi, api, source, identity, case, tokenizer, expected, spans,
                           policy=policy, backend=backend, **options)
        except RuntimeError as exc:
            raise RuntimeError(f"{case[0]}: {exc}") from exc

    try:
        shared = [(case, {}) for case in cases("<bos>")]
        shared.extend(native_boundaries("<bos>"))
        for case, options in shared:
            # The Google source's rejection is not shared by the Unsloth variant.
            if case[0] in ("tool-call-string-arguments", "tool-call-array-arguments"):
                case = (*case[:-1], None)
            check(case, options)

        arguments = list(argument_cases())
        for case, emitted in arguments:
            check(case, {}, emitted)

        # One variant must not enable serialized arguments for the existing standard route.
        manifest = json.loads((FIXTURES / "manifest.json").read_bytes())
        standard = manifest["adaptations"]["standard"]
        standard_source = pinned_bytes(FIXTURES / "standard.jinja", standard).decode()
        case = (*arguments[0][0][:-1], "TemplateError")
        expected, spans = render_reference(standard_source, "gemma4", case)
        for api, policy, backend in policies:
            render_abi(abi, api, standard_source, standard["sha256"], case, tokenizer, expected,
                       spans, policy=policy, backend=backend)

        # A same-size, semantically inert comment change is still an unknown template.
        modified = source.replace("Pre-serialized args", "pre-serialized args", 1)
        require(len(modified.encode()) == 18924 and modified != source, "invalid identity negative")
        changed_identity = digest(modified.encode())
        case = arguments[0][0]
        disabled = ("FallbackDisabled", "DisabledByPolicy", abi.DETAILS["DisabledByPolicy"])
        render_abi(abi, native, modified, changed_identity, (*case[:-1], disabled),
                   tokenizer, None, None, policy=abi.NATIVE_ONLY)
        expected, spans = render_reference(modified, "gemma4", case)
        render_abi(abi, managed, modified, changed_identity, case, tokenizer, expected,
                   spans, policy=abi.ALLOW_PYTHON, backend=2)
    finally:
        managed.release()
        native.release()
    print(f"Unsloth: {len(shared)} shared Gemma 4 and {len(arguments)} argument cases "
          "across three ABI policies; standard rejection and identity/fallback checks passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("template", "library", "managed-root"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    verify(args.template, args.library, args.managed_root)
