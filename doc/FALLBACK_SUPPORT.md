# Optional fallback support

T4.5.6 qualifies the optional production Jinja fallback on one platform cell:
Linux x86_64 with glibc 2.17 or newer and the process, anonymous-pipe, monotonic-timing,
private-filesystem, atomic-publication, and process-reaping facilities listed in
[`support-policy.json`](../contracts/t4.5.6/support-policy.json). Native-only
Templarity remains usable when this cell or a compatible interpreter is absent.

## Initial matrix

| Platform | CPython implementation and minors | Jinja2 | MarkupSafe |
|---|---|---|---|
| Linux x86_64, glibc >= 2.17 | GIL-enabled standard-ABI CPython 3.11, 3.12, 3.13, and 3.14 | 3.1.0 through 3.1.6 inclusive | exactly 3.0.3 |

Every one of the 28 CPython-minor/Jinja2/MarkupSafe cells was executed through
the production worker and real public ABI v0.2 library. The Jinja2 and
MarkupSafe statements form a complete Cartesian product: each listed Jinja2
release is supported with MarkupSafe 3.0.3 on every listed CPython minor.
MarkupSafe 2.0.0 through 2.1.5 and 3.0.0 through 3.0.2 were investigated but
are not supported by this policy because none supplies an authenticated
non-free-threaded CPython 3.14 Linux x86_64 wheel. Source portability was not
substituted for that missing closed-wheel cell.

Compatible stable patch releases within a supported CPython minor are
accepted. The observed patches—3.11.15, 3.12.13, 3.13.14, and 3.14.4—are
qualification evidence, not equality selectors. Ubuntu, glibc, executable,
and kernel observations likewise make the run reproducible but do not impose
distribution, libc-patch, executable-hash, or kernel-patch equality.
The glibc 2.17 floor is different: it is the minimum ABI declared by the
selected `manylinux2014` and `manylinux_2_17` MarkupSafe wheels. It is a
support predicate, while later glibc versions and package revisions are not
equality selectors.

Windows, macOS, musl Linux, non-x86_64 Linux, free-threaded CPython, PyPy,
CPython 3.10 and older, CPython 3.15 and later, and interpreter prereleases are
unqualified. Windows fallback remains assigned to the future coordinated
Windows/Vulformer integration phase.

## Ubuntu 22.04 LTS installations

Ubuntu 22.04 LTS x86_64 is an installation support target. Its default
Python 3.10 remains installed. CHAT fallback uses a compatible interpreter
already available at the destination, or one acquired as needed by the
Vulformer installer when its CMake acquisition option is enabled. The option
defaults to off. A provisioned environment requires its base interpreter
at the recorded path for its installed lifetime. See
[Phase T5](PROJECT_PLAN.md#phase-t5-vulformer-integration) for the component
evidence and the host packaging work.

## Support versus release selection

The broad behavioral matrix and the release's installation choice are
different authorities. The support policy permits all seven Jinja2 releases
above. [`release-lock.json`](../contracts/t4.5.6/release-lock.json) selects
Jinja2 3.1.6 and MarkupSafe 3.0.3 for new managed environments. It names the
exact Jinja2 wheel and a distinct exact MarkupSafe wheel for each CPython
minor, including filename and tags, bytes, SHA-256, and authorized HTTPS URL.
No index, resolver, `pip`, setuptools, or “latest compatible” lookup is used.

The exact OS, interpreter, executable, archive, package, and tool observations
are retained in
[`environment.json`](../qualification/t4.5.6/environment.json). They do not
override the broad policy or the release lock. Existing T4.5.5 CPython 3.14 /
Jinja2 3.1.6 / MarkupSafe 3.0.3 managed roots remain recognized through the
same marker-validation path; rebuild publishes the current marker and exact
release-selected tuple.

## Installer behavior

Interpreter discovery probes `python3.14`, `python3.13`, `python3.12`, and
`python3.11`, in that order, skips each unqualified candidate, and selects the
first qualified interpreter. An explicitly supplied interpreter is never
replaced by another candidate and fails closed if it is unqualified.
Unsupported, free-threaded, prerelease, or missing Python, and glibc older than
2.17, fail before dependency acquisition or environment creation. During
parent installation, `AUTO` converts that
failure to native-only success, `REQUIRED` fails, and `OFF` performs no Python
or support-policy discovery at all. Maintenance failures remain fail-closed.

The managed environment is pip-free, resolver-free, isolated from user and
global site packages, and contains only the authenticated worker, Jinja2, and
MarkupSafe plus their metadata. Transformers and tokenizers remain absent.
Rendering and worker recovery never read the support policy, resolve versions,
install packages, or use network authority.

Future support additions require authenticated compatible artifacts and a new
execution-backed matrix qualification. A metadata declaration or portable
source alone cannot widen this table.

Official dependency wheels become trusted installation inputs after their
authorized immutable URLs, distributions, filenames and tags, byte counts,
and SHA-256 values match the release lock. Their installed tree is
application-private installer-owned configuration. Third-party modification
of that directory is outside the threat model; marker and status validation
are correctness, ownership, and reproducibility checks rather than a security
boundary against a party with installation authority.
