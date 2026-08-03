#!/usr/bin/env bash

set -uo pipefail

usage() {
    echo "Usage: $0 <duration> <command> [args...]" >&2
}

if [ "$#" -lt 2 ]; then
    usage
    exit 2
fi

duration=$1
shift

if ! command -v timeout >/dev/null 2>&1; then
    echo "GNU timeout is required but was not found." >&2
    exit 127
fi

echo "Running with deadline ${duration}: $*" >&2

timeout \
    --signal=TERM \
    --kill-after=30s \
    "$duration" \
    "$@"

status=$?

if [ "$status" -eq 124 ]; then
    echo "Command reached the internal deadline (${duration}) and was terminated before the coding-agent environment timeout." >&2
elif [ "$status" -eq 137 ]; then
    echo "Command did not terminate after SIGTERM and was killed." >&2
fi

exit "$status"
