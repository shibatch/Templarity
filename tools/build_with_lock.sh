#!/usr/bin/env bash

set -euo pipefail

if [[ $# -lt 1 ]]; then
    echo "Usage: $0 <build-directory> [cmake-build-arguments...]" >&2
    exit 2
fi

build_directory=$1
shift

if [[ ! -d "$build_directory" || ! -f "$build_directory/CMakeCache.txt" ]]; then
    echo "Configured CMake build directory not found: $build_directory" >&2
    exit 2
fi
if ! command -v flock >/dev/null 2>&1; then
    echo "flock is required to serialize writes to Ninja dependency logs." >&2
    exit 127
fi

lock_path="${build_directory}/.templarity-build.lock"
exec 9>"$lock_path"
echo "Waiting for build-directory lock: $lock_path" >&2
flock 9
echo "Acquired build-directory lock: $lock_path" >&2

if grep -Fxq 'CMAKE_GENERATOR:INTERNAL=Ninja' "${build_directory}/CMakeCache.txt"; then
    echo "Compacting Ninja dependency and build logs." >&2
    cmake --build "$build_directory" -- -t recompact
fi

cmake --build "$build_directory" "$@"
