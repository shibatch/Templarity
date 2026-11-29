#!/usr/bin/env bash
# Qualify a Templarity 1.0.0 source archive and produce checked native archives.
set -euo pipefail

if [[ $# != 4 ]]; then
  echo "Usage: bash $0 SOURCE_TAR_GZ EMPTY_OUTPUT_DIRECTORY CPYTHON WHEELHOUSE" >&2
  exit 2
fi
version=1.0.0
source_archive=$(realpath -e -- "$1")
output=$(realpath -e -- "$2")
interpreter=$(realpath -e -- "$3")
wheelhouse=$(realpath -e -- "$4")
[[ -f "$source_archive" && -d "$output" && -z "$(ls -A -- "$output")" ]]
[[ -x "$interpreter" && -d "$wheelhouse" ]]
unset DESTDIR TEMPLARITY_CPACK_STAGING LD_LIBRARY_PATH
export LC_ALL=C TZ=UTC
mkdir -p "$HOME/tmp"
scratch=$(mktemp -d "$HOME/tmp/templarity-release-check.XXXXXX")
trap 'rm -r -- "$scratch"' EXIT
export TMPDIR="$scratch"
cd "$scratch"
mkdir unpacked relocated
tar -xzf "$source_archive" -C unpacked
source_dir="$scratch/unpacked/templarity-$version"
[[ ! -e "$source_dir/.git" ]]
cp "$source_dir/tools/run_with_deadline.sh" "$scratch/deadline.sh"
run() { bash "$scratch/deadline.sh" 10m "$@" >&2; }

for relative in LICENSE_1_0.txt COPYRIGHT.txt LICENSES/Apache-2.0.txt LICENSES/Gemma4-NOTICE.txt \
    LICENSES/ChatML-NOTICE.txt THIRD_PARTY.md \
    CMakeLists.txt include/templarity/templarity.h include/templarity/templarity_v0_2.h \
    tests/v0_2_tests.cpp worker/pyproject.toml worker_v0_2/templarity_worker/engine.py \
    fixtures/t1.2/fixture-manifest.json fixtures/t6/derived/THIRD_PARTY.md \
    fixtures/t6/gemma4/THIRD_PARTY.md contracts/json-number-v1/release-lock.json \
    schemas/templarity.template-source-admission.v3.schema.json \
    fixtures/t6/qwen3/manifest.json tools/t1_1/admit_source.py \
    qualification/t6/verify_gemma4.py qualification/t6/verify_qwen3.py; do
  [[ -s "$source_dir/$relative" ]] || { echo "Missing source member: $relative" >&2; exit 1; }
done
[[ -z "$(find "$source_dir" \( -name '*.whl' -o -name '*.safetensors' -o -name '*.gguf' \) -print -quit)" ]]
# The shipped declaration is standalone, but its public body matches the frozen one.
diff -u <(tail -n +5 "$source_dir/contracts/t4.5.3/templarity_v0_2_candidate.h") \
        <(tail -n +5 "$source_dir/include/templarity/templarity_v0_2.h")

jobs=$(nproc)
for linkage in static shared; do
  shared=OFF
  [[ "$linkage" == static ]] || shared=ON
  build="$scratch/build-$linkage"
  prefix="$scratch/install-$linkage"
  run cmake -S "$source_dir" -B "$build" -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_LIBDIR=lib -DTEMPLARITY_BUILD_SHARED="$shared" \
    -DTEMPLARITY_BUILD_TESTS=OFF -DTEMPLARITY_FALLBACK_POLICY=OFF \
    -DTEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL=OFF
  run cmake --build "$build" --parallel "$jobs"
  run cmake --install "$build" --prefix "$prefix"
  run cpack --config "$build/CPackConfig.cmake" -B "$scratch/packages"
  name="templarity-$version-linux-x86_64-$linkage"
  tar -xzf "$scratch/packages/$name.tar.gz" -C relocated
  extracted="$scratch/relocated/$name"
  diff -r "$prefix" "$extracted"
  cmp "$source_dir/LICENSE_1_0.txt" "$extracted/share/licenses/Templarity/LICENSE_1_0.txt"
  cmp "$source_dir/COPYRIGHT.txt" "$extracted/share/licenses/Templarity/COPYRIGHT.txt"
  for license in Apache-2.0.txt Gemma4-NOTICE.txt ChatML-NOTICE.txt; do
    cmp "$source_dir/LICENSES/$license" "$extracted/share/licenses/Templarity/$license"
  done
  diff -u <(printf '%s\n' templarity.h templarity_v0_2.h) \
    <(find "$extracted/include/templarity" -maxdepth 1 -type f -printf '%f\n' | sort)
  [[ ! -e "$extracted/share/Templarity" && ! -d "$extracted/libexec" ]]
  if [[ "$linkage" == shared ]]; then
    library="$extracted/lib/libtemplarity.so.$version"
    [[ $(readlink "$extracted/lib/libtemplarity.so") == libtemplarity.so.1 ]]
    [[ $(readlink "$extracted/lib/libtemplarity.so.1") == "libtemplarity.so.$version" ]]
    readelf -d "$library" | grep -F 'Library soname: [libtemplarity.so.1]'
    [[ -z "$(readelf -d "$library" | grep -E 'NEEDED.*libpython' || true)" ]]
    diff -u <(sed -n 's/^    \(templarity_[a-z0-9_]*\);$/\1/p' \
      "$source_dir/cmake/templarity.exports.map" | sort) \
      <(nm -D --defined-only "$library" | awk '{print $NF}' | sort)
  else
    [[ -f "$extracted/lib/libtemplarity.a" ]]
  fi
done

worker_build="$scratch/build-worker"
worker_prefix="$scratch/install-worker"
managed_root="$worker_prefix/share/Templarity/private-fallback-v0.2"
run cmake -S "$source_dir" -B "$worker_build" -DCMAKE_BUILD_TYPE=Debug \
  -DCMAKE_INSTALL_LIBDIR=lib -DTEMPLARITY_BUILD_SHARED=ON -DTEMPLARITY_ENABLE_PACKAGING=OFF \
  -DTEMPLARITY_BUILD_TESTS=ON -DTEMPLARITY_FALLBACK_POLICY=REQUIRED \
  "-DTEMPLARITY_FALLBACK_INTERPRETER=$interpreter" \
  "-DTEMPLARITY_FALLBACK_WHEELHOUSE=$wheelhouse" \
  "-DTEMPLARITY_V0_2_TEST_MANAGED_ROOT=$managed_root"
run cmake --build "$worker_build" --parallel "$jobs"
run cmake --install "$worker_build" --prefix "$worker_prefix"
run ctest --test-dir "$worker_build" -j "$(nproc)" --no-tests=error --output-on-failure
run "$managed_root/bin/python" -I "$source_dir/qualification/json-number-v1/verify.py" \
  --library "$worker_prefix/lib/libtemplarity.so" --managed-root "$managed_root"
for dependency in 'jinja2-3.1.6' 'markupsafe-3.0.3'; do
  license=( "$managed_root"/lib/python*/site-packages/"$dependency".dist-info/licenses/LICENSE.txt )
  [[ ${#license[@]} == 1 && -s "${license[0]}" ]]
done

# Leave the installed examples, CMake metadata and worker as the only inputs.
# No consumer can resolve a path to an original source or producer build.
mkdir "$scratch/unavailable"
cp "$source_dir/fixtures/t6/gemma4/standard.jinja" "$scratch/qualified-gemma4.jinja"
cp "$source_dir/fixtures/t6/derived/qwen25/chat_template.jinja" "$scratch/qualified-qwen25.jinja"
"$managed_root/bin/python" -I -B -c \
  'import json, sys; sys.stdout.buffer.write(json.load(open(sys.argv[1], encoding="utf-8"))["chat_template"].encode())' \
  "$source_dir/fixtures/t1.2/sources/mistral-7b-instruct-v0.1/tokenizer_config.json" \
  > "$scratch/qualified-mistral.jinja"
mv "$source_dir" "$scratch"/build-{static,shared,worker} \
  "$scratch"/install-{static,shared} "$scratch/unavailable/"
for prefix in "$scratch"/relocated/templarity-* "$worker_prefix"; do
  consumer="$scratch/consumer-${prefix##*/}"
  run cmake -S "$prefix/share/doc/Templarity/examples" -B "$consumer" \
    "-DTemplarity_DIR=$prefix/lib/cmake/Templarity" \
    -DCMAKE_FIND_USE_PACKAGE_REGISTRY=OFF -DCMAKE_FIND_USE_SYSTEM_PACKAGE_REGISTRY=OFF
  grep -Fx "Templarity_DIR:UNINITIALIZED=$prefix/lib/cmake/Templarity" "$consumer/CMakeCache.txt" ||
    grep -Fx "Templarity_DIR:PATH=$prefix/lib/cmake/Templarity" "$consumer/CMakeCache.txt"
  run cmake --build "$consumer" --parallel "$jobs"
  [[ $(env PATH=/nonexistent "$consumer/templarity-native-only") == \
    FallbackDisabled/DisabledByPolicy ]]
  [[ $(env PATH=/nonexistent "$consumer/templarity-render" --native "$scratch/qualified-gemma4.jinja") == \
    $'<bos><|turn>user\nHello Templarity!<turn|>\n<|turn>model\n<|channel>thought\n<channel|>' ]]
  [[ $(env PATH=/nonexistent "$consumer/templarity-render" --native "$scratch/qualified-qwen25.jinja") == \
    $'<|im_start|>system\nYou are Qwen, created by Alibaba Cloud. You are a helpful assistant.<|im_end|>\n<|im_start|>user\nHello Templarity!<|im_end|>\n<|im_start|>assistant' ]]
  [[ $(env PATH=/nonexistent "$consumer/templarity-render" --native "$scratch/qualified-mistral.jinja") == \
    '<bos> [INST] Hello Templarity! [/INST]' ]]
  [[ $("$consumer/templarity-render" "$managed_root") == 'Hello Templarity!' ]]
done

cp "$source_archive" "$output/templarity-$version-source.tar.gz"
cp "$scratch/packages/templarity-$version-linux-x86_64-"{static,shared}.tar.gz "$output/"
(cd "$output" && sha256sum ./*.tar.gz > SHA256SUMS && sha256sum --check SHA256SUMS)
echo "Release archive qualification passed."
