"""Independent Jinja2-only feasibility candidate for T4.5.1.

This module is development evidence. It is not the ABI v0.2 production worker.
"""

from __future__ import annotations

from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime
import json
from typing import Any, Iterator

import jinja2
from jinja2 import DictLoader
from jinja2.ext import Extension
from jinja2.sandbox import ImmutableSandboxedEnvironment


class CandidateError(Exception):
    """Invalid candidate input or a candidate development bound failure."""


class GenerationTracker(Extension):
    """Track Jinja character spans emitted inside ``generation`` blocks."""

    tags = {"generation"}

    def __init__(self, environment: ImmutableSandboxedEnvironment) -> None:
        super().__init__(environment)
        environment.extend(templarity_activate_tracker=self.activate)
        self._blocks: list[str] | None = None
        self._spans: list[tuple[int, int]] | None = None

    def parse(self, parser: jinja2.parser.Parser) -> jinja2.nodes.CallBlock:
        lineno = next(parser.stream).lineno
        body = parser.parse_statements(["name:endgeneration"], drop_needle=True)
        return jinja2.nodes.CallBlock(
            self.call_method("_record"), [], [], body
        ).set_lineno(lineno)

    @jinja2.pass_eval_context
    def _record(self, _context: jinja2.nodes.EvalContext, caller: jinja2.runtime.Macro) -> str:
        emitted = caller()
        if self._blocks is not None and self._spans is not None:
            start = sum(len(block) for block in self._blocks)
            self._spans.append((start, start + len(emitted)))
        return emitted

    @contextmanager
    def activate(self, blocks: list[str], spans: list[tuple[int, int]]) -> Iterator[None]:
        if self._blocks is not None or self._spans is not None:
            raise ValueError("generation tracker is already active")
        self._blocks = blocks
        self._spans = spans
        try:
            yield
        finally:
            self._blocks = None
            self._spans = None


def raise_exception(message: Any) -> None:
    raise jinja2.exceptions.TemplateError(message)


def transformers_tojson(
    value: Any,
    ensure_ascii: bool = False,
    indent: int | None = None,
    separators: Any = None,
    sort_keys: bool = False,
) -> str:
    return json.dumps(
        value,
        ensure_ascii=ensure_ascii,
        indent=indent,
        separators=separators,
        sort_keys=sort_keys,
    )


def strftime_now(format_value: str) -> str:
    """Mirror the pinned helper for feasibility; dynamic use is not qualified."""

    return datetime.now().strftime(format_value)


def make_environment(*, loader: DictLoader | None = None) -> ImmutableSandboxedEnvironment:
    environment = ImmutableSandboxedEnvironment(
        loader=loader,
        trim_blocks=True,
        lstrip_blocks=True,
        extensions=[GenerationTracker, jinja2.ext.loopcontrols],
    )
    environment.filters["tojson"] = transformers_tojson
    environment.globals["raise_exception"] = raise_exception
    environment.globals["strftime_now"] = strftime_now
    return environment


def compile_template(template_spec: dict[str, Any]) -> tuple[jinja2.Template, str | None]:
    kind = template_spec.get("kind")
    if kind == "single" and set(template_spec) == {"kind", "source"}:
        source = template_spec["source"]
        if type(source) is not str:
            raise CandidateError("single template source must be a string")
        return make_environment().from_string(source), None
    if kind != "bundle" or set(template_spec) != {"kind", "members", "selected"}:
        raise CandidateError("invalid template specification")
    members = template_spec["members"]
    selected = template_spec["selected"]
    if type(members) is not list or not members or type(selected) is not str or not selected:
        raise CandidateError("invalid named-template bundle")
    mapping: dict[str, str] = {}
    for member in members:
        if type(member) is not dict or set(member) != {"name", "source"}:
            raise CandidateError("invalid named-template member")
        name = member["name"]
        source = member["source"]
        if type(name) is not str or not name or "\x00" in name or type(source) is not str:
            raise CandidateError("invalid named-template member")
        if name in mapping:
            raise CandidateError("duplicate named-template member")
        mapping[name] = source
    environment = make_environment(loader=DictLoader(mapping))
    return environment.get_template(selected), selected


def _render_compiled(template: jinja2.Template, variables: dict[str, Any], track: bool) -> tuple[str, list[tuple[int, int]]]:
    if not track:
        return template.render(**variables), []
    blocks: list[str] = []
    spans: list[tuple[int, int]] = []
    with template.environment.templarity_activate_tracker(blocks, spans):
        for block in template.generate(**variables):
            blocks.append(block)
    return "".join(blocks), spans


def render_case(case: dict[str, Any], *, bounds: dict[str, int]) -> dict[str, Any]:
    from common import validate_case_bounds

    validate_case_bounds(case, bounds)
    template, selected = compile_template(case["template"])
    messages = case.get("messages", [])
    tools = case.get("tools")
    documents = case.get("documents")
    context = case.get("context", {})
    if type(messages) is not list or type(context) is not dict:
        raise CandidateError("case messages/context shape is invalid")
    if tools is not None and (type(tools) is not list or any(type(item) is not dict for item in tools)):
        raise ValueError("Tools should be data-only JSON objects.")
    if documents is not None and (
        type(documents) is not list or any(type(item) is not dict for item in documents)
    ):
        raise TypeError("Documents should be a list of dicts with 'title' and 'text' keys!")

    add_generation_prompt = case.get("add_generation_prompt", False)
    continuation = case.get("continue_final_message", False)
    track = case.get("track_generation", False)
    if continuation and add_generation_prompt:
        raise ValueError(
            "continue_final_message and add_generation_prompt are not compatible. "
            "Use continue_final_message when you want the model to continue the final "
            "message, and add_generation_prompt when you want to add a header that will "
            "prompt it to start a new assistant message instead."
        )
    if continuation and track:
        raise ValueError("continue_final_message is not compatible with return_assistant_tokens_mask.")

    final_value: Any = None
    marker = "CONTINUE_FINAL_MESSAGE_TAG "
    if continuation:
        messages = deepcopy(messages)
        field = continuation if type(continuation) is str else "content"
        final_value = messages[-1].get(field)
        if final_value is None:
            raise ValueError(f'continue_final_message is set but the final message has no "{field}" to continue!')
        source_text = "\n".join(member["source"] for member in case["template"].get("members", []))
        if case["template"]["kind"] == "single":
            source_text = case["template"]["source"]
        if field not in source_text:
            raise ValueError(
                f'continue_final_message is set to "{field}" but this is not an accepted field in the chat_template'
            )
        if type(final_value) in {list, tuple}:
            for block in reversed(final_value):
                if "text" in block:
                    final_value = block["text"]
                    block["text"] += marker
                    break
            else:
                raise ValueError(
                    "continue_final_message is set but we could not find any text to continue in the final message!"
                )
        else:
            messages[-1][field] = messages[-1][field] + marker

    variables = dict(context)
    variables.update(
        messages=messages,
        tools=tools,
        documents=documents,
        add_generation_prompt=add_generation_prompt,
    )
    rendered, spans = _render_compiled(template, variables, track)

    if continuation:
        stripped_marker = marker.strip()
        if final_value.strip() not in rendered or stripped_marker not in rendered:
            raise ValueError(
                "continue_final_message is set but the final message does not appear in the chat after "
                "applying the chat template! This can happen if the chat template deletes portions of "
                "the final message. Please verify the chat template and final message in your chat to "
                "ensure they are compatible."
                f"Final message to continue: {final_value.strip()}\nRendered chat:\n{rendered}"
            )
        marker_at = rendered.rindex(stripped_marker)
        if rendered[marker_at : marker_at + len(marker)] == marker:
            rendered = rendered[:marker_at]
        else:
            rendered = rendered[:marker_at].rstrip()

    rendered_size = len(rendered.encode("utf-8"))
    if rendered_size > bounds["rendered_utf8_bytes"]:
        raise CandidateError("rendered UTF-8 byte bound exceeded")
    return {
        "rendered_utf8": rendered,
        "rendered_utf8_bytes": rendered_size,
        "generation_character_spans": [list(item) for item in spans],
        "selected_template": selected,
    }
