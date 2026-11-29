#!/usr/bin/env python3
"""Compare the Apache-2.0 adaptations with their exact external references."""

from __future__ import annotations

import argparse
import ctypes
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import subprocess
import sys


sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "fixtures/t6/derived"
PROFILE = ROOT / "profiles/hf-transformers-b3a36037-cpython314-jinja316-v1"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def pinned_bytes(path, expected):
    require(path.stat().st_size == expected["bytes"], f"wrong byte count: {path.name}")
    data = path.read_bytes()
    require(digest(data) == expected["sha256"], f"wrong SHA-256: {path.name}")
    return data


def msg(role, content, **extra):
    return {"role": role, "content": content, **extra}


def cases(slug):
    user = msg("user", "Bonjour, café 世界 👋")
    assistant = msg("assistant", "\nHere is a reply.")
    tool = {"type": "function", "function": {
        "name": "lookup", "description": "Look up café.",
        "parameters": {"type": "object", "properties": {"query": {"type": "string"}}},
    }}
    function = {"name": "lookup", "arguments": {"z": "café", "a": 1}}
    yield "default", [user], True, {}, None
    yield "no-generation-prompt", [user], False, {}, None
    yield "multiturn", [user, assistant, msg("user", "")], True, {}, None
    yield "system-and-assistant", [msg("system", "Answer briefly.  "), user, assistant], False, {}, None
    yield "later-system", [user, msg("system", "Second instruction"), assistant], True, {}, None
    yield "system-only", [msg("system", "")], False, {}, None
    yield "empty-assistant", [user, msg("assistant", "")], False, {}, None
    yield "unknown-role", [user, msg("unhandled", "ignored"), assistant], True, {}, None
    yield "no-messages", [], False, {}, "UndefinedError"
    if slug == "smollm3":
        yield "null-user", [msg("user", None)], True, {}, None
        yield "missing-user-content", [{"role": "user"}], True, {}, None
        yield "null-system", [msg("system", None), user], True, {}, "TypeError"
        yield "no-thinking", [user, assistant], True, {"enable_thinking": False}, None
        yield "null-thinking", [user, assistant], True, {"enable_thinking": None}, None
        yield "system-no-think-precedence", [
            msg("system", "/think /no_think Answer briefly."), user, assistant,
        ], True, {"enable_thinking": True}, None
        yield "system-think-precedence", [
            msg("system", "/think Answer briefly."), user, assistant,
        ], True, {"enable_thinking": False}, None
        yield "system-override", [msg("system", "Custom /system_override"), user], True, {}, None
        yield "explicit-empty-tools", [user], True, {"tools": []}, None
        yield "tools", [user, msg("tool", "result"), assistant], True, {"tools": [tool]}, None
        yield "both-tool-signatures", [user], True, {"xml_tools": [tool], "python_tools": ["lookup(query)"]}, None
        yield "python-only-tool-signature", [user], False, {"python_tools": ["lookup(query)"]}, None
        yield "tools-overrides-xml-tools", [user], True, {
            "tools": [tool], "xml_tools": [{"different": True}],
        }, None
    else:
        yield "null-user", [msg("user", None)], True, {}, "TypeError"
        yield "null-system", [msg("system", None), user], True, {}, "TypeError"
        yield "missing-user-content", [{"role": "user"}], True, {}, "UndefinedError"
        yield "structured-user-content", [msg("user", ["not text"])], True, {}, "TypeError"
        yield "explicit-empty-tools", [user], True, {"tools": []}, None
        yield "tools-custom-system", [msg("system", "Custom"), user], True, {"tools": [tool]}, None
        yield "tools-null-system", [msg("system", None), user], True, {"tools": [tool]}, None
        yield "tools-grouped-responses", [
            user, msg("assistant", "", tool_calls=[{"function": function}, function]),
            msg("tool", "one"), msg("tool", "two"), assistant, msg("tool", "three"),
        ], True, {"tools": [tool]}, None
        yield "tools-standalone-response", [msg("tool", "first and last")], False, {}, None
        yield "tools-assistant-text-and-call", [
            user, msg("assistant", "Checking.", tool_calls=[function]),
        ], True, {"tools": [tool]}, None
        yield "tools-assistant-missing-text", [
            user, {"role": "assistant", "tool_calls": [function]},
        ], True, {"tools": [tool]}, None


def render_reference(original, slug, case, *, continuation=False, track_generation=True):
    from transformers.utils import chat_template_utils as hf
    from jinja2 import TemplateError

    _, messages, generate, variables, error = case
    try:
        rendered, spans = hf.render_jinja_template(
            conversations=[messages], chat_template=original, add_generation_prompt=generate,
            continue_final_message=continuation,
            return_assistant_tokens_mask=(slug == "smollm3" and track_generation), **variables,
        )
    except (TypeError, TemplateError) as exc:
        require(type(exc).__name__ == error, f"unexpected reference failure: {exc}")
        return None, None
    require(error is None, "reference accepted a planned negative")
    text, = rendered
    byte_spans = [(len(text[:a].encode()), len(text[:b].encode()))
                  for a, b in (spans[0] if spans else [])]
    return text, byte_spans


def render_abi(abi, api, source, identity, case, tokenizer, expected, spans, *,
               continuation=False, track_generation=True, policy=2, backend=2):
    operation, messages, generate, variables, error = case
    operation = operation.encode("ascii")
    context = json.dumps({"messages": messages, **variables}, ensure_ascii=False,
                         separators=(",", ":")).encode()
    request, keep = api.make_request(
        operation=operation, source=source, context=context,
        generation=3 if generate else 2, track=2 if track_generation else 1, tokenizer=tokenizer,
        policy=policy,
        continuation=4 if isinstance(continuation, str) else (3 if continuation else 0),
        continuation_field=continuation if isinstance(continuation, str) else "",
    )
    status, result, failure = api.invoke(request)
    try:
        if error is not None:
            require(status == abi.INVOKE_LOGICAL and failure and not result,
                    f"expected logical error, got invoke status {status}")
            info = abi.FailureInfo(struct_size=ctypes.sizeof(abi.FailureInfo), abi_version=2)
            require(api.lib.templarity_v0_2_logical_failure_get_info(failure, ctypes.byref(info)) == 0,
                    "logical failure getter")
            category, detail, detail_code = error if isinstance(error, tuple) else {
                "UndefinedError": ("UndefinedUse", "UndefinedOperation", abi.DETAILS["UndefinedOperation"]),
                "TypeError": ("TemplateEvaluation", "InvalidOperation", abi.DETAILS["InvalidOperation"]),
                "TemplateError": ("TemplateControlled", "RaisedByTemplate", abi.DETAILS["RaisedByTemplate"]),
                "ConflictWithGenerationTracking": ("ContinuationFailure", "ConflictWithGenerationTracking", 0x1802),
            }[error]
            require((info.category, info.detail) == (abi.CATEGORIES[category], detail_code),
                    f"wrong logical error: {info.category:#x}/{info.detail:#x}, want {category}/{detail}")
            require(info.operation_id_state == abi.VIEW_PRESENT and abi.raw(info.operation_id) == operation,
                    "logical failure correlation")
            return None

        require(status == abi.INVOKE_OK and result and not failure, f"unexpected invoke status {status}")
        info = abi.ResultInfo(struct_size=ctypes.sizeof(abi.ResultInfo), abi_version=2)
        require(api.lib.templarity_v0_2_result_get_info(result, ctypes.byref(info)) == 0, "result getter")
        observed = abi.raw(info.rendered_utf8)
        expected_bytes = expected.encode()
        if observed != expected_bytes:
            common = min(len(observed), len(expected_bytes))
            offset = next((i for i in range(common) if observed[i] != expected_bytes[i]), common)
            raise RuntimeError(f"rendered bytes differ at {offset}: "
                               f"{observed[offset:offset + 32]!r} != {expected_bytes[offset:offset + 32]!r}")
        require(info.backend == backend and info.template_kind == abi.SINGLE and
                abi.raw(info.operation_id) == operation and
                bytes(info.selected_source_sha256.bytes).hex() == identity and
                bytes(info.rendered_sha256.bytes).hex() == digest(observed),
                "result origin or digest differs")
        require(abi.raw(info.tokenizer_identity) == tokenizer.encode() and info.add_special_tokens == 0,
                "tokenization contract correlation")
        actual_spans = [(info.generation_spans.data[i].start_byte, info.generation_spans.data[i].end_byte)
                        for i in range(info.generation_spans.count)]
        require(actual_spans == spans, f"generation spans differ: {actual_spans} != {spans}")
        return observed.decode()
    finally:
        if status == abi.INVOKE_OK and result:
            api.lib.templarity_v0_2_result_release(result)
        if status == abi.INVOKE_LOGICAL and failure:
            api.lib.templarity_v0_2_logical_failure_release(failure)


def check_smol_context_instructions(abi, native, managed, sources, tokenizer):
    """Compare each identity with its own template when the context semantics differ."""
    user = msg("user", "Hi")
    for label, source, identity in sources:
        original = label == "official"
        cases = [
            ("context-custom-instructions", [user], {"custom_instructions": "Important instruction"}, None),
            ("context-custom-verbatim", [user], {"custom_instructions": "  Important /no_think \t\n"}, None),
            ("context-custom-null", [user], {"custom_instructions": None}, None),
            ("context-custom-invalid-type", [user], {"custom_instructions": 1},
             "TypeError" if original else None),
            ("context-custom-shadowed", [msg("system", "Leading /no_think  "), user],
             {"custom_instructions": "Ignored instruction"}, None),
            ("context-system-override", [user],
             {"system_message": "/system_override", "custom_instructions": "Override instruction"},
             None),
        ]
        for name, messages, context, error in cases:
            case = name, messages, True, context, error
            expected, spans = render_reference(source, "smollm3", case)
            if name in {"context-custom-instructions", "context-custom-verbatim"}:
                literal = f"\n\n## Custom Instructions\n\n{context['custom_instructions']}\n\n"
                require((literal in expected) == original,
                        f"{label}/{name}: the reference does not distinguish the context rule")
            try:
                if original and name == "context-system-override":
                    render_abi(abi, native, source, identity, (*case[:-1], ("FallbackDisabled",
                               "DisabledByPolicy", abi.DETAILS["DisabledByPolicy"])),
                               tokenizer, None, None, policy=abi.NATIVE_ONLY)
                    render_abi(abi, managed, source, identity, case, tokenizer, expected, spans,
                               policy=abi.ALLOW_PYTHON, backend=2)
                else:
                    for api, policy, backend in ((native, abi.NATIVE_ONLY, 1),
                                                 (managed, abi.ALLOW_PYTHON, 1),
                                                 (managed, abi.COMPARE, 3)):
                        render_abi(abi, api, source, identity, case, tokenizer, expected, spans,
                                   policy=policy, backend=backend)
            except RuntimeError as exc:
                raise RuntimeError(f"smollm3/{label}/{name}: {exc}") from exc


def verify(reference_inputs, host_probe, library, managed_root):
    from verify_legacy_text import load_module
    from tokenizers import Tokenizer
    from transformers.utils import chat_template_utils as hf

    require(os.environ.get("TZ") == "UTC" and os.environ.get("LC_ALL") == "C",
            "set TZ=UTC and LC_ALL=C for the upstream date helper")
    today = datetime.now(timezone.utc).date()
    lock = json.loads((PROFILE / "environment-lock.json").read_bytes())
    for package in ("transformers", "Jinja2", "MarkupSafe", "tokenizers"):
        require(version(package) == lock["runtime_distributions"][package], f"wrong {package} version")
    profile = json.loads((PROFILE / "profile.json").read_bytes())
    helper = next(item for item in profile["source_authority"]["source_files"]
                  if item["path"].endswith("/utils/chat_template_utils.py"))
    pinned_bytes(Path(hf.__file__), {"bytes": helper["utf8_bytes"], "sha256": helper["sha256"]})

    sys.path.insert(0, str(ROOT / "tools/t1_1"))
    from admit_source import validate_record
    from common import strict_json_bytes

    abi = load_module("t6_v02", ROOT / "qualification/t4.5.4/verify.py")
    manifest = strict_json_bytes((FIXTURES / "manifest.json").read_bytes())
    require(manifest["schema"] == "templarity.t6-derived-template-fixtures.v1",
            "wrong derived fixture manifest schema")
    for slug in ("smollm3", "qwen25"):
        evidence = reference_inputs / slug
        retained = FIXTURES / slug
        item = manifest[slug]
        record_data = (retained / "admission-record.json").read_bytes()
        record = strict_json_bytes(record_data)
        require((evidence / "tree-evidence.json").read_bytes() == (retained / "tree-evidence.json").read_bytes(),
                f"{slug}: supplied tree differs from qualified tree inventory")
        require(validate_record(record, evidence) == record_data, f"{slug}: noncanonical admission record")
        src = record["source"]
        source_data = (evidence / record["official_repository"]["source_path"]).read_bytes()
        original = (source_data.decode() if src["storage_form"] == "standalone_utf8" else
                    strict_json_bytes(source_data)["chat_template"])
        original_identity = src["sha256"].removeprefix("sha256:")
        rewrite_data = pinned_bytes(retained / "chat_template.jinja", item["adaptation"])
        rewrite_identity = item["adaptation"]["sha256"]
        require(rewrite_identity != original_identity, f"{slug}: original retained as adaptation")
        rewrite = rewrite_data.decode()

        for name, identity in item["tokenizer_inputs"].items():
            pinned_bytes(evidence / name, identity)
        require(slug != "qwen25" or not (evidence / "chat_template.jinja").exists(),
                "unexpected Qwen tokenizer template override")
        tok_identity = "sha256:" + item["tokenizer_inputs"]["tokenizer.json"]["sha256"]
        final_content = "Café 漢字  \t\n"
        messages = [msg("user", "Start a reply."), msg("assistant", final_content)]
        continuation = True if slug == "smollm3" else "content"
        checks = [(case, {}) for case in cases(slug)] + [
            (("continue-final-message", messages, False, {}, None),
             {"continuation": continuation, "track_generation": False}),
            (("continue-with-generation-tracking", messages, False, {}, "ConflictWithGenerationTracking"),
             {"continuation": continuation, "track_generation": True}),
        ]
        render_pairs = []
        failures = 0
        api = abi.Api(library, managed_root)
        native = abi.Api(library, None)
        sources = (("official", original, original_identity), ("adaptation", rewrite, rewrite_identity))
        try:
            for case, options in checks:
                if case[-1] == "ConflictWithGenerationTracking":
                    # This option conflict belongs to the ABI, not to the Jinja helper.
                    expect, spans = None, None
                else:
                    expect, spans = render_reference(original, slug, case, **options)
                    if options.get("continuation"):
                        require(expect.endswith(final_content) and not spans,
                                f"{slug}: continuation must preserve trailing whitespace without spans")
                observed = []
                for label, source, identity in sources:
                    try:
                        observed.append(render_abi(abi, native, source, identity, case, tok_identity,
                                                   expect, spans, policy=abi.NATIVE_ONLY, backend=1, **options))
                        render_abi(abi, api, source, identity, case, tok_identity,
                                   expect, spans, policy=abi.COMPARE, backend=3, **options)
                    except RuntimeError as exc:
                        raise RuntimeError(f"{slug}/{case[0]}/{label}: {exc}") from exc
                if case[-1] is None:
                    render_pairs.append((case[0], *observed))
                else:
                    failures += 1
            if slug == "smollm3":
                check_smol_context_instructions(abi, native, api, sources, tok_identity)
        finally:
            native.release()
            api.release()

        texts = [text for _, _, text in render_pairs] + ["<|im_start|>", "<|im_end|>"]
        reference = Tokenizer.from_file(str(evidence / "tokenizer.json"))
        ids = [reference.encode(text, add_special_tokens=False).ids
               for text in [up for _, up, _ in render_pairs] + texts[-2:]]
        require(all(len(value) == 1 for value in ids[-2:]), f"{slug}: special token atomicity")
        response = subprocess.run([host_probe, evidence], input=json.dumps(texts), text=True,
                                  capture_output=True, timeout=30)
        require(response.returncode == 0, f"{slug}: host tokenizer failed: {response.stderr.strip()}")
        labels = [label for label, _, _ in render_pairs] + ["turn-start", "turn-end"]
        for label, actual, expected in zip(labels, json.loads(response.stdout), ids, strict=True):
            require(actual == expected, f"{slug}/{label}: final token ID sequence differs")
        require({"rendered": len(render_pairs), "logical_errors": failures, "token_sequences": len(ids)}
                == item["expected_qualification"], f"{slug}: qualification inventory differs")
        print(f"{slug}: {len(render_pairs)} matching renders/spans, {failures} matching logical errors, "
              f"{len(ids)} matching token sequences"
              + ("; 6 context regressions per source" if slug == "smollm3" else ""), flush=True)
    require(today == datetime.now(timezone.utc).date(), "UTC date changed during qualification; rerun")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("reference-inputs", "host-tokenizer-probe", "library", "managed-root"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    # Isolated Python does not put the self directory on sys.path.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    verify(*(path.resolve(strict=True) for path in (args.reference_inputs, args.host_tokenizer_probe,
                                                    args.library, args.managed_root)))


if __name__ == "__main__":
    main()
