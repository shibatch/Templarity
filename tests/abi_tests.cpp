#include <templarity/templarity.h>

#include <cstring>
#include <iostream>

namespace {

int failures = 0;

void check(bool condition, const char *message) {
  if (!condition) {
    std::cerr << "FAIL: " << message << '\n';
    ++failures;
  }
}

templarity_renderer_config valid_config() {
  templarity_renderer_config config{};
  config.struct_size = sizeof(config);
  config.abi_version = TEMPLARITY_ABI_VERSION;
  config.worker_discovery = TEMPLARITY_WORKER_DISABLED;
  config.registry_source = TEMPLARITY_REGISTRY_PROJECT_DEFAULT;
  config.limits.struct_size = sizeof(config.limits);
  config.limits.abi_version = TEMPLARITY_ABI_VERSION;
  return config;
}

template <typename T> T output_info() {
  T value{};
  value.struct_size = sizeof(T);
  value.abi_version = TEMPLARITY_ABI_VERSION;
  return value;
}

void creation_and_error_tests() {
  templarity_renderer *renderer = reinterpret_cast<templarity_renderer *>(1);
  templarity_error *error = reinterpret_cast<templarity_error *>(1);
  auto config = valid_config();
  const auto status = templarity_renderer_create(&config, &renderer, &error);
  check(status == TEMPLARITY_STATUS_INCOMPATIBLE_REGISTRY && renderer == nullptr &&
            error != nullptr,
        "valid T2.1 create fails atomically without inventing a registry");
  auto info = output_info<templarity_error_info>();
  check(templarity_error_get_info(error, &info) == TEMPLARITY_STATUS_OK,
        "owned error getter succeeds");
  check(info.status == TEMPLARITY_STATUS_INCOMPATIBLE_REGISTRY &&
            info.detail == TEMPLARITY_DETAIL_REGISTRY_SEMANTICS &&
            info.fallback_state == TEMPLARITY_FALLBACK_STATE_UNKNOWN &&
            info.has_fallback_requirements == 0 && info.fallback_requirements == nullptr &&
            info.registry_semantic_identity.state == TEMPLARITY_INFORMATION_UNKNOWN &&
            info.registry_semantic_identity.value.data == nullptr &&
            info.registry_semantic_identity.value.size == 0 && info.diagnostic.data != nullptr &&
            info.diagnostic.size != 0,
        "create error exposes unknown registry identity and bounded owned diagnostic");
  templarity_error_release(error);
  templarity_error_release(nullptr);

  config = valid_config();
  config.limits.request_json = UINT64_C(16777217);
  error = nullptr;
  check(templarity_renderer_create(&config, &renderer, &error) ==
                TEMPLARITY_STATUS_RESOURCE_LIMIT &&
            renderer == nullptr && error != nullptr,
        "logical limit one-over rejects creation atomically");
  info = output_info<templarity_error_info>();
  check(templarity_error_get_info(error, &info) == TEMPLARITY_STATUS_OK &&
            info.detail == TEMPLARITY_DETAIL_LIMIT_REQUEST_JSON,
        "logical limit one-over retains stable detail");
  templarity_error_release(error);

  config = valid_config();
  config.struct_size = sizeof(config) - 1;
  error = nullptr;
  check(templarity_renderer_create(&config, &renderer, &error) ==
            TEMPLARITY_STATUS_INVALID_ARGUMENT,
        "small config prefix is rejected");
  info = output_info<templarity_error_info>();
  check(templarity_error_get_info(error, &info) == TEMPLARITY_STATUS_OK &&
            info.detail == TEMPLARITY_DETAIL_STRUCT_TOO_SMALL,
        "small config has stable detail");
  templarity_error_release(error);
}

void every_symbol_tests() {
  templarity_error *error = nullptr;
  check(templarity_renderer_close(nullptr, &error) == TEMPLARITY_STATUS_INVALID_ARGUMENT &&
            error != nullptr,
        "close null is deterministic");
  templarity_error_release(error);
  check(templarity_renderer_release(nullptr) == TEMPLARITY_STATUS_INVALID_ARGUMENT,
        "renderer release null is deterministic");

  templarity_fallback_requirements *requirements =
      reinterpret_cast<templarity_fallback_requirements *>(1);
  check(templarity_renderer_create_requirements(nullptr, nullptr, &requirements, nullptr) ==
                TEMPLARITY_STATUS_INVALID_ARGUMENT &&
            requirements == nullptr,
        "requirements creation clears primary output");
  auto requirements_info = output_info<templarity_requirements_info>();
  check(templarity_fallback_requirements_get_info(nullptr, &requirements_info) ==
                TEMPLARITY_STATUS_INVALID_ARGUMENT &&
            requirements_info.struct_size == 0 &&
            requirements_info.compatibility_profile.data == nullptr,
        "requirements getter failure zeroes output and publishes no view");
  templarity_fallback_requirements_release(nullptr);

  templarity_fallback_snapshot *snapshot = reinterpret_cast<templarity_fallback_snapshot *>(1);
  check(templarity_renderer_probe_fallback(nullptr, nullptr, &snapshot, nullptr) ==
                TEMPLARITY_STATUS_INVALID_ARGUMENT &&
            snapshot == nullptr,
        "probe clears primary output");
  snapshot = reinterpret_cast<templarity_fallback_snapshot *>(1);
  check(templarity_renderer_get_fallback_info(nullptr, nullptr, &snapshot, nullptr) ==
                TEMPLARITY_STATUS_INVALID_ARGUMENT &&
            snapshot == nullptr,
        "non-probing lookup clears primary output");
  auto fallback_info = output_info<templarity_fallback_info>();
  check(templarity_fallback_snapshot_get_info(nullptr, &fallback_info) ==
                TEMPLARITY_STATUS_INVALID_ARGUMENT &&
            fallback_info.struct_size == 0 && fallback_info.diagnostic.data == nullptr,
        "snapshot getter failure zeroes output and publishes no view");
  const templarity_fallback_requirements *borrowed =
      reinterpret_cast<const templarity_fallback_requirements *>(1);
  check(templarity_fallback_snapshot_get_requirements(nullptr, &borrowed) ==
                TEMPLARITY_STATUS_INVALID_ARGUMENT &&
            borrowed == nullptr,
        "snapshot requirements getter clears output");
  templarity_fallback_snapshot_release(nullptr);

  templarity_render_result *result = reinterpret_cast<templarity_render_result *>(1);
  check(templarity_renderer_render(nullptr, nullptr, &result, nullptr) ==
                TEMPLARITY_STATUS_INVALID_ARGUMENT &&
            result == nullptr,
        "render clears primary output");
  auto result_info = output_info<templarity_render_result_info>();
  check(templarity_render_result_get_info(nullptr, &result_info) ==
                TEMPLARITY_STATUS_INVALID_ARGUMENT &&
            result_info.struct_size == 0 && result_info.rendered_utf8.data == nullptr,
        "result getter failure zeroes output and publishes no view");
  templarity_render_result_release(nullptr);

  auto error_info = output_info<templarity_error_info>();
  check(templarity_error_get_info(nullptr, &error_info) == TEMPLARITY_STATUS_INVALID_ARGUMENT &&
            error_info.struct_size == 0 && error_info.diagnostic.data == nullptr,
        "error getter failure zeroes output and publishes no view");
}

} // namespace

int main() {
  creation_and_error_tests();
  every_symbol_tests();
  if (failures != 0) {
    return 1;
  }
  std::cout << "PASS: ABI tests\n";
  return 0;
}
