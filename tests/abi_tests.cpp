#include <templarity/templarity.h>

#include <fstream>
#include <iostream>
#include <iterator>
#include <string>
#include <thread>
#include <utility>

namespace {

constexpr const char *kProfile = "hf-transformers-b3a36037-cpython314-jinja316-v1";
int failures = 0;

void check(bool condition, const char *message) {
  if (!condition) {
    std::cerr << "FAIL: " << message << '\n';
    ++failures;
  }
}

std::string fixture(const char *name) {
  std::ifstream input(std::string(TEMPLARITY_SOURCE_DIR) + "/fixtures/t0.2/valid/" + name,
                      std::ios::binary);
  return {std::istreambuf_iterator<char>(input), std::istreambuf_iterator<char>()};
}

templarity_renderer_config
config(templarity_worker_discovery discovery = TEMPLARITY_WORKER_DISABLED,
       const char *worker = nullptr) {
  templarity_renderer_config value{};
  value.struct_size = sizeof(value);
  value.abi_version = TEMPLARITY_ABI_VERSION;
  value.worker_discovery = discovery;
  value.registry_source = TEMPLARITY_REGISTRY_PROJECT_DEFAULT;
  if (worker != nullptr)
    value.worker_executable = {worker, std::char_traits<char>::length(worker)};
  value.limits.struct_size = sizeof(value.limits);
  value.limits.abi_version = TEMPLARITY_ABI_VERSION;
  return value;
}

templarity_render_request
request(std::string &json, templarity_fallback_policy policy = TEMPLARITY_FALLBACK_NATIVE_ONLY) {
  templarity_render_request value{};
  value.struct_size = sizeof(value);
  value.abi_version = TEMPLARITY_ABI_VERSION;
  value.request_json = {json.data(), json.size()};
  value.compatibility_profile = {kProfile, std::char_traits<char>::length(kProfile)};
  value.fallback_policy = policy;
  return value;
}

template <typename T> T info() {
  T value{};
  value.struct_size = sizeof(value);
  value.abi_version = TEMPLARITY_ABI_VERSION;
  return value;
}

void creation_registry_and_lifecycle() {
  templarity_renderer *renderer = nullptr;
  templarity_error *error = reinterpret_cast<templarity_error *>(1);
  auto value = config();
  check(templarity_renderer_create(&value, &renderer, &error) == TEMPLARITY_STATUS_OK &&
            renderer != nullptr && error == nullptr,
        "entry-free ProjectDefault renderer creation succeeds");

  std::string json = fixture("minimal-single-string-request.json");
  auto render_request = request(json);
  templarity_render_result *result = reinterpret_cast<templarity_render_result *>(1);
  check(templarity_renderer_render(renderer, &render_request, &result, &error) ==
                TEMPLARITY_STATUS_UNSUPPORTED_TEMPLATE &&
            result == nullptr && error != nullptr,
        "entry-free native lookup fails closed");
  auto error_info = info<templarity_error_info>();
  check(templarity_error_get_info(error, &error_info) == TEMPLARITY_STATUS_OK &&
            error_info.detail == TEMPLARITY_DETAIL_UNSUPPORTED_TEMPLATE &&
            error_info.registry_semantic_identity.state == TEMPLARITY_INFORMATION_AVAILABLE &&
            error_info.registry_semantic_identity.value.size != 0,
        "reachable operation reports authenticated registry identity");
  templarity_error_release(error);

  check(templarity_renderer_close(renderer, &error) == TEMPLARITY_STATUS_OK && error == nullptr,
        "first close succeeds");
  check(templarity_renderer_close(renderer, &error) == TEMPLARITY_STATUS_OK && error == nullptr,
        "repeated close is idempotent");
  templarity_fallback_requirements *requirements =
      reinterpret_cast<templarity_fallback_requirements *>(1);
  check(templarity_renderer_create_requirements(renderer, &render_request, &requirements, &error) ==
                TEMPLARITY_STATUS_RENDERER_CLOSED &&
            requirements == nullptr && error != nullptr,
        "closed renderer rejects new operation admission atomically");
  templarity_error_release(error);
  check(templarity_renderer_release(renderer) == TEMPLARITY_STATUS_OK,
        "release consumes and closes renderer");

  for (auto source : {TEMPLARITY_REGISTRY_EMBEDDED, TEMPLARITY_REGISTRY_EXTERNAL}) {
    value = config();
    value.registry_source = source;
    std::string path = "/does/not/need/to/exist";
    std::string digest(64, '0');
    if (source == TEMPLARITY_REGISTRY_EXTERNAL) {
      value.external_registry_path = {path.data(), path.size()};
      value.external_registry_sha256 = {digest.data(), digest.size()};
    }
    renderer = reinterpret_cast<templarity_renderer *>(1);
    error = nullptr;
    check(templarity_renderer_create(&value, &renderer, &error) ==
                  TEMPLARITY_STATUS_INCOMPATIBLE_REGISTRY &&
              renderer == nullptr && error != nullptr,
          "unimplemented configured registry source fails closed without loading");
    error_info = info<templarity_error_info>();
    check(templarity_error_get_info(error, &error_info) == TEMPLARITY_STATUS_OK &&
              error_info.registry_semantic_identity.state == TEMPLARITY_INFORMATION_UNKNOWN,
          "registry creation failure leaves semantic identity unknown");
    templarity_error_release(error);
  }
}

void requirements_and_availability() {
  auto value = config();
  templarity_renderer *renderer = nullptr;
  check(templarity_renderer_create(&value, &renderer, nullptr) == TEMPLARITY_STATUS_OK,
        "requirements test renderer created");
  std::string json = fixture("minimal-single-string-request.json");
  auto render_request = request(json, TEMPLARITY_FALLBACK_ALLOW_PYTHON);
  templarity_fallback_requirements *requirements = nullptr;
  check(templarity_renderer_create_requirements(renderer, &render_request, &requirements,
                                                nullptr) == TEMPLARITY_STATUS_OK &&
            requirements != nullptr,
        "requirements derive from validated request");
  json.assign(json.size(), 'x');
  auto requirements_info = info<templarity_requirements_info>();
  check(templarity_fallback_requirements_get_info(requirements, &requirements_info) ==
                TEMPLARITY_STATUS_OK &&
            requirements_info.required_capability_bits == TEMPLARITY_CAPABILITY_STRING_CONTENT &&
            requirements_info.processor_identity.presence == TEMPLARITY_PRESENCE_NULL &&
            std::string(requirements_info.compatibility_profile.data,
                        requirements_info.compatibility_profile.size) == kProfile,
        "requirements own an immutable deep copy after caller mutation");

  templarity_fallback_snapshot *snapshot = nullptr;
  check(templarity_renderer_get_fallback_info(renderer, requirements, &snapshot, nullptr) ==
                TEMPLARITY_STATUS_OK &&
            snapshot != nullptr,
        "non-probing fallback lookup succeeds");
  auto fallback = info<templarity_fallback_info>();
  check(templarity_fallback_snapshot_get_info(snapshot, &fallback) == TEMPLARITY_STATUS_OK &&
            fallback.state == TEMPLARITY_FALLBACK_STATE_UNKNOWN &&
            fallback.observation_generation == 0 &&
            fallback.worker_session_identity.state == TEMPLARITY_INFORMATION_UNKNOWN,
        "unobserved exact tuple is Unknown generation zero without discovery");
  templarity_fallback_snapshot_release(snapshot);

  check(templarity_renderer_probe_fallback(renderer, requirements, &snapshot, nullptr) ==
            TEMPLARITY_STATUS_OK,
        "disabled probe returns an observation rather than an API failure");
  fallback = info<templarity_fallback_info>();
  check(templarity_fallback_snapshot_get_info(snapshot, &fallback) == TEMPLARITY_STATUS_OK &&
            fallback.state == TEMPLARITY_FALLBACK_STATE_DISABLED &&
            fallback.observation_generation == 1,
        "disabled observation is tuple-specific and generation one");
  const templarity_fallback_requirements *borrowed = nullptr;
  check(templarity_fallback_snapshot_get_requirements(snapshot, &borrowed) ==
                TEMPLARITY_STATUS_OK &&
            borrowed != nullptr,
        "snapshot exposes borrowed immutable requirements");
  templarity_fallback_snapshot_release(snapshot);
  json = fixture("minimal-single-string-request.json");
  render_request = request(json, TEMPLARITY_FALLBACK_ALLOW_PYTHON);
  templarity_render_result *result = reinterpret_cast<templarity_render_result *>(1);
  templarity_error *error = nullptr;
  check(templarity_renderer_render(renderer, &render_request, &result, &error) ==
                TEMPLARITY_STATUS_FALLBACK_DISABLED &&
            result == nullptr && error != nullptr,
        "AllowPython maps disabled exact tuple to frozen fallback error");
  auto error_info = info<templarity_error_info>();
  check(templarity_error_get_info(error, &error_info) == TEMPLARITY_STATUS_OK &&
            error_info.has_fallback_requirements == 1 &&
            error_info.fallback_requirements != nullptr &&
            error_info.fallback_state == TEMPLARITY_FALLBACK_STATE_DISABLED,
        "requirements-scoped fallback error owns tuple and observed state");
  templarity_error_release(error);
  templarity_fallback_requirements_release(requirements);
  templarity_renderer_release(renderer);

  for (const auto &case_value :
       {std::pair<const char *, templarity_fallback_state>{
            nullptr, TEMPLARITY_FALLBACK_STATE_NOT_CONFIGURED},
        std::pair<const char *, templarity_fallback_state>{
            "/nonexistent/templarity-worker", TEMPLARITY_FALLBACK_STATE_NOT_INSTALLED}}) {
    value = config(TEMPLARITY_WORKER_EXPLICIT_EXECUTABLE, case_value.first);
    renderer = nullptr;
    check(templarity_renderer_create(&value, &renderer, nullptr) == TEMPLARITY_STATUS_OK,
          "explicit worker configuration does not probe at renderer creation");
    json = fixture("minimal-single-string-request.json");
    render_request = request(json, TEMPLARITY_FALLBACK_ALLOW_PYTHON);
    requirements = nullptr;
    snapshot = nullptr;
    check(templarity_renderer_create_requirements(renderer, &render_request, &requirements,
                                                  nullptr) == TEMPLARITY_STATUS_OK &&
              templarity_renderer_probe_fallback(renderer, requirements, &snapshot, nullptr) ==
                  TEMPLARITY_STATUS_OK,
          "explicit unavailable worker probe publishes an observation");
    fallback = info<templarity_fallback_info>();
    check(templarity_fallback_snapshot_get_info(snapshot, &fallback) == TEMPLARITY_STATUS_OK &&
              fallback.state == case_value.second && fallback.observation_generation == 1,
          "explicit worker discovery classification follows frozen precedence");
    templarity_fallback_snapshot_release(snapshot);
    templarity_fallback_requirements_release(requirements);
    templarity_renderer_release(renderer);
  }
}

void failure_atomicity() {
  auto value = config();
  value.limits.request_json = UINT64_C(16777217);
  templarity_renderer *renderer = reinterpret_cast<templarity_renderer *>(1);
  templarity_error *error = nullptr;
  check(templarity_renderer_create(&value, &renderer, &error) == TEMPLARITY_STATUS_RESOURCE_LIMIT &&
            renderer == nullptr && error != nullptr,
        "logical limit one-over rejects creation atomically");
  templarity_error_release(error);
  templarity_fallback_requirements *requirements =
      reinterpret_cast<templarity_fallback_requirements *>(1);
  check(templarity_renderer_create_requirements(nullptr, nullptr, &requirements, nullptr) ==
                TEMPLARITY_STATUS_INVALID_ARGUMENT &&
            requirements == nullptr,
        "primary requirement output is cleared before input validation");
  auto output = info<templarity_requirements_info>();
  check(templarity_fallback_requirements_get_info(nullptr, &output) ==
                TEMPLARITY_STATUS_INVALID_ARGUMENT &&
            output.struct_size == 0,
        "getter failure zeroes output and publishes no views");
}

#if defined(TEMPLARITY_TEST_WORKER_EXECUTABLE)
void worker_end_to_end() {
  auto value = config(TEMPLARITY_WORKER_EXPLICIT_EXECUTABLE, TEMPLARITY_TEST_WORKER_EXECUTABLE);
  templarity_renderer *renderer = nullptr;
  check(templarity_renderer_create(&value, &renderer, nullptr) == TEMPLARITY_STATUS_OK,
        "explicit worker renderer created without probing");
  std::string json = fixture("minimal-single-string-request.json");
  auto render_request = request(json, TEMPLARITY_FALLBACK_ALLOW_PYTHON);
  templarity_fallback_requirements *requirements = nullptr;
  check(templarity_renderer_create_requirements(renderer, &render_request, &requirements,
                                                nullptr) == TEMPLARITY_STATUS_OK,
        "worker requirements created");
  templarity_fallback_snapshot *snapshot = nullptr;
  check(templarity_renderer_probe_fallback(renderer, requirements, &snapshot, nullptr) ==
            TEMPLARITY_STATUS_OK,
        "explicit probe completes handshake and self-test");
  auto fallback = info<templarity_fallback_info>();
  check(templarity_fallback_snapshot_get_info(snapshot, &fallback) == TEMPLARITY_STATUS_OK &&
            fallback.state == TEMPLARITY_FALLBACK_STATE_READY &&
            fallback.worker_session_identity.state == TEMPLARITY_INFORMATION_AVAILABLE &&
            fallback.reference_environment_identity.state == TEMPLARITY_INFORMATION_AVAILABLE,
        "successful exact tuple probe publishes Ready identities");
  templarity_fallback_snapshot_release(snapshot);

  for (const auto &case_value :
       {std::pair<const char *, templarity_fallback_state>{
            "named-bundle-multiturn-request.json",
            TEMPLARITY_FALLBACK_STATE_UNSUPPORTED_CAPABILITIES},
        std::pair<const char *, templarity_fallback_state>{
            "media-processor-request.json", TEMPLARITY_FALLBACK_STATE_UNSUPPORTED_NORMALIZER}}) {
    std::string unsupported_json = fixture(case_value.first);
    auto unsupported_request = request(unsupported_json, TEMPLARITY_FALLBACK_ALLOW_PYTHON);
    templarity_fallback_requirements *unsupported = nullptr;
    templarity_fallback_snapshot *unsupported_snapshot = nullptr;
    check(templarity_renderer_create_requirements(renderer, &unsupported_request, &unsupported,
                                                  nullptr) == TEMPLARITY_STATUS_OK &&
              templarity_renderer_probe_fallback(renderer, unsupported, &unsupported_snapshot,
                                                 nullptr) == TEMPLARITY_STATUS_OK,
          "handshaken worker classifies a non-ready exact tuple");
    auto unsupported_info = info<templarity_fallback_info>();
    check(templarity_fallback_snapshot_get_info(unsupported_snapshot, &unsupported_info) ==
                  TEMPLARITY_STATUS_OK &&
              unsupported_info.state == case_value.second,
          "tuple classification follows profile-normalizer-processor-capability precedence");
    templarity_fallback_snapshot_release(unsupported_snapshot);
    templarity_fallback_requirements_release(unsupported);
  }
  templarity_render_result *result = nullptr;
  templarity_error *error = nullptr;
  check(templarity_renderer_render(renderer, &render_request, &result, &error) ==
                TEMPLARITY_STATUS_OK &&
            result != nullptr && error == nullptr,
        "first AllowPython render succeeds through bounded worker protocol");
  auto result_info = info<templarity_render_result_info>();
  check(templarity_render_result_get_info(result, &result_info) == TEMPLARITY_STATUS_OK &&
            result_info.backend == TEMPLARITY_BACKEND_PYTHON &&
            std::string(result_info.rendered_utf8.data, result_info.rendered_utf8.size) ==
                "Hello" &&
            result_info.required_capability_bits == TEMPLARITY_CAPABILITY_STRING_CONTENT,
        "worker result is independently validated and exposed through ABI");
  templarity_render_result_release(result);
  const auto token_position = json.find("\"special_tokens\": []");
  json.replace(token_position, 20,
               "\"special_tokens\":[{\"name\":\"bos_token\",\"value\":\"<s>\"}]");
  render_request = request(json, TEMPLARITY_FALLBACK_ALLOW_PYTHON);
  result = nullptr;
  check(templarity_renderer_render(renderer, &render_request, &result, &error) ==
                TEMPLARITY_STATUS_OK &&
            result != nullptr,
        "string-content worker tuple preserves special-token facts");
  result_info = info<templarity_render_result_info>();
  check(templarity_render_result_get_info(result, &result_info) == TEMPLARITY_STATUS_OK &&
            std::string(result_info.tokenization_contract_json.data,
                        result_info.tokenization_contract_json.size)
                    .find("\"template_owns_bos\":true") != std::string::npos,
        "worker tokenization contract correlates required BOS ownership");
  templarity_render_result_release(result);
  templarity_fallback_requirements_release(requirements);
  templarity_status_code first_close = TEMPLARITY_STATUS_INTERNAL_FAILURE;
  templarity_status_code second_close = TEMPLARITY_STATUS_INTERNAL_FAILURE;
  templarity_error *first_error = nullptr;
  templarity_error *second_error = nullptr;
  std::thread first([&] { first_close = templarity_renderer_close(renderer, &first_error); });
  std::thread second([&] { second_close = templarity_renderer_close(renderer, &second_error); });
  first.join();
  second.join();
  check(first_close == TEMPLARITY_STATUS_OK && second_close == TEMPLARITY_STATUS_OK &&
            first_error == nullptr && second_error == nullptr,
        "concurrent closes join one bounded worker shutdown");
  templarity_renderer_release(renderer);

  value = config(TEMPLARITY_WORKER_PACKAGE_RELATIVE);
  value.limits.request_json = json.size();
  value.limits.messages = 1;
  value.limits.templates = 1;
  renderer = nullptr;
  check(templarity_renderer_create(&value, &renderer, nullptr) == TEMPLARITY_STATUS_OK,
        "package-relative worker renderer is non-probing at creation");
  requirements = nullptr;
  check(templarity_renderer_create_requirements(renderer, &render_request, &requirements,
                                                nullptr) == TEMPLARITY_STATUS_OK &&
            templarity_renderer_probe_fallback(renderer, requirements, &snapshot, nullptr) ==
                TEMPLARITY_STATUS_OK,
        "package-relative resolution uses the exact adjacent executable");
  fallback = info<templarity_fallback_info>();
  check(templarity_fallback_snapshot_get_info(snapshot, &fallback) == TEMPLARITY_STATUS_OK &&
            fallback.state == TEMPLARITY_FALLBACK_STATE_READY,
        "package-relative worker completes the same exact handshake");
  templarity_fallback_snapshot_release(snapshot);
  templarity_fallback_requirements_release(requirements);
  templarity_renderer_release(renderer);
}
#endif

} // namespace

int main() {
  creation_registry_and_lifecycle();
  requirements_and_availability();
  failure_atomicity();
#if defined(TEMPLARITY_TEST_WORKER_EXECUTABLE)
  worker_end_to_end();
#endif
  if (failures != 0)
    return 1;
  std::cout << "PASS: ABI tests\n";
  return 0;
}
