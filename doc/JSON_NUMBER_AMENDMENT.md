# ABI v0.2 finite JSON-number successor contract

The frozen T4.5.2 logical contract deliberately accepted only a canonical
subset of non-integer JSON numbers. Its artifact bytes, qualification results,
and identity remain historical evidence. The narrow effective successor is
[`contract.json`](../contracts/json-number-v1/contract.json). It changes only
the accepted context-number syntax and values. T4.5.3's C declarations, the
T4.5.4 precedence amendment, and the cumulative `strftime_now` successor
remain unchanged.

Integer tokens retain the existing rule: `0` or `-?[1-9][0-9]*`, within
signed 64-bit, with bare `-0` rejected. A token containing a decimal point or
exponent now accepts the standard JSON grammar: an optional minus sign, a
zero or nonzero-leading integer part, an optional decimal point followed by
one or more digits, and an optional `e` or `E` exponent with an optional sign
and one or more digits. At least the decimal point or exponent must be
present. This admits values such as `1.0`, `-0.0`, `1e-7`, `1E+2`, and
`1.2300`.

Accepted non-integer tokens are correctly rounded to IEEE-754 binary64. The
result must be finite. Positive and negative zero written with decimal or
exponent syntax are accepted, and the binary64 zero sign is observable to
Jinja. A nonzero significand that underflows to zero and a value that
overflows to infinity fail as `InvalidRequest/InvalidNumber`; therefore
`1e-4000` and `1e309` remain invalid. `NaN` and infinity remain outside JSON.
The existing 768-byte raw number-token bound applies immediately after lexical
token recognition, before significand inspection or numeric conversion.
Native ingress passes the bound into the parser and maps its limit signal
directly to `ResourceLimit/NumberToken` before policy resolution.

Native ingress and the qualified Python worker both decode the caller's exact
context JSON under this rule. Templarity does not rewrite a token before the
worker sees it. Qualification covers accepted spelling variants, signed zero,
finite boundary and subnormal values, rejected overflow and underflow, the
number-token bound, native-before-policy acceptance, and real ABI rendering
through the managed worker.
