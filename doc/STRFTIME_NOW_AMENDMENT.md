# ABI v0.2 `strftime_now` successor contract

The frozen T4.5.2 logical contract deliberately excluded the
`strftime_now` Jinja global. Its artifact bytes, qualification results, and
identity remain historical evidence. The narrow effective successor rule is
[`contract.json`](../contracts/time-helper-v1/contract.json): a qualified
Python fallback now exposes this one global. T4.5.3's C declarations and the
T4.5.4 backend-resolution precedence amendment remain unchanged.

For every executed `strftime_now(format)` call, the managed worker returns
`datetime.now().strftime(format)`, matching the pinned Transformers helper.
The required argument is named `format`, so `strftime_now(format='%Y')` is
valid while `strftime_now(format_value='%Y')` is not.
`datetime.now()` reads the worker's process-local wall clock and local timezone
at that call; the renderer neither substitutes UTC nor caches a timestamp per
render. A host-supplied date in ordinary context is not an equivalent
replacement. Calendar output is therefore environment- and time-dependent:
the same request can render different bytes later or in another timezone.
Neither template identity nor the CHAT model identity includes the resulting
clock reading. The actual rendered bytes, SHA-256, and generation spans remain
correlated in each individual result.

The helper is available only when the selected backend can evaluate Jinja.
`NativeOnly` still does not start Python or acquire a clock authority. The
existing source, context, output, deadline, cancellation, and result bounds
apply. Type and value errors from the helper follow the existing
`TemplateEvaluation/InvalidOperation` mapping; undefined values retain their
existing mapping. Platform-supported format
directives follow Python `datetime.strftime` without Templarity rewriting.
`TimeHelperUnavailable` remains in the historical numeric error vocabulary,
but a reference to this supported global no longer produces that detail.
No additional Jinja globals or random helpers are enabled.

Qualification should cover a literal format, a date format bracketed by
process-local before/after clock observations, invalid arguments, output
bounds, a real managed-worker render, and install/rebuild with the successor
release lock. The direct-engine verifier must run under the specified managed
root's Python and checks that both imported worker modules have that root's
installed paths and current release-lock bytes. This is a Templarity worker
feature, not a Vulformer-side
rendering fallback or error suppression.
