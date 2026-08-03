#include <templarity/templarity.h>

#include "checked_arithmetic.h"
#include "status.h"
#include "utf8.h"

#include <algorithm>
#include <climits>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <new>

struct templarity_renderer {};
struct templarity_render_result {};
struct templarity_fallback_requirements {};
struct templarity_fallback_snapshot {};

struct templarity_error {
  templarity_status_code status;
  templarity_detail_code detail;
  templarity_information_state registry_semantic_identity_state;
  std::size_t diagnostic_size;
  char diagnostic[160];
};

static_assert(CHAR_BIT == 8, "Templarity ABI v1 requires 8-bit bytes");
static_assert(sizeof(std::int32_t) == 4, "Templarity ABI v1 requires 32-bit int32_t");
static_assert(sizeof(std::uint32_t) == 4, "Templarity ABI v1 requires 32-bit uint32_t");
static_assert(sizeof(std::uint64_t) == 8, "Templarity ABI v1 requires 64-bit uint64_t");

namespace {

using templarity::core::Status;

constexpr Status kNullPointer{TEMPLARITY_STATUS_INVALID_ARGUMENT, TEMPLARITY_DETAIL_NULL_POINTER};
constexpr Status kStructTooSmall{TEMPLARITY_STATUS_INVALID_ARGUMENT,
                                 TEMPLARITY_DETAIL_STRUCT_TOO_SMALL};
constexpr Status kUnsupportedAbi{TEMPLARITY_STATUS_INVALID_ARGUMENT,
                                 TEMPLARITY_DETAIL_UNSUPPORTED_ABI_VERSION};
constexpr Status kReservedNonzero{TEMPLARITY_STATUS_INVALID_ARGUMENT,
                                  TEMPLARITY_DETAIL_RESERVED_NONZERO};
constexpr Status kUnknownEnum{TEMPLARITY_STATUS_INVALID_ARGUMENT, TEMPLARITY_DETAIL_UNKNOWN_ENUM};
constexpr Status kInvalidLimits{TEMPLARITY_STATUS_INVALID_ARGUMENT,
                                TEMPLARITY_DETAIL_INVALID_LIMIT_CONFIGURATION};
constexpr Status kRegistrySource{TEMPLARITY_STATUS_INCOMPATIBLE_REGISTRY,
                                 TEMPLARITY_DETAIL_REGISTRY_SOURCE};
constexpr Status kRegistrySemantics{TEMPLARITY_STATUS_INCOMPATIBLE_REGISTRY,
                                    TEMPLARITY_DETAIL_REGISTRY_SEMANTICS};

template <typename T> Status validate_structure(const T *value) noexcept {
  if (value == nullptr) {
    return kNullPointer;
  }
  if (value->struct_size < sizeof(T)) {
    return kStructTooSmall;
  }
  if (value->abi_version != TEMPLARITY_ABI_VERSION) {
    return kUnsupportedAbi;
  }
  if (value->reserved_zero != 0) {
    return kReservedNonzero;
  }
  if (value->struct_size > sizeof(T)) {
    const auto *extension = reinterpret_cast<const unsigned char *>(value) + sizeof(T);
    const std::size_t extension_size = value->struct_size - sizeof(T);
    if (std::any_of(extension, extension + extension_size,
                    [](unsigned char byte) { return byte != 0; })) {
      return kReservedNonzero;
    }
  }
  return templarity::core::kOk;
}

Status validate_view(templarity_string_view view, bool empty_allowed) noexcept {
  if (view.data == nullptr && view.size != 0) {
    return templarity::core::kInvalidStringView;
  }
  if (!empty_allowed && view.size == 0) {
    return templarity::core::kInvalidStringView;
  }
  templarity::core::ValidatedUtf8View validated;
  return templarity::core::validate_utf8(view.data, view.size,
                                         templarity::core::NullPolicy::kReject, validated);
}

bool absolute_path(templarity_string_view view) noexcept {
  if (view.size == 0 || view.data == nullptr) {
    return false;
  }
#if defined(_WIN32)
  return (view.size >= 3 &&
          ((view.data[0] >= 'A' && view.data[0] <= 'Z') ||
           (view.data[0] >= 'a' && view.data[0] <= 'z')) &&
          view.data[1] == ':' && (view.data[2] == '\\' || view.data[2] == '/')) ||
         (view.size >= 2 && view.data[0] == '\\' && view.data[1] == '\\');
#else
  return view.data[0] == '/';
#endif
}

bool lowercase_sha256(templarity_string_view view) noexcept {
  if (view.data == nullptr || view.size != 64) {
    return false;
  }
  for (std::size_t index = 0; index < view.size; ++index) {
    const char value = view.data[index];
    if (!((value >= '0' && value <= '9') || (value >= 'a' && value <= 'f'))) {
      return false;
    }
  }
  return true;
}

#define TEMPLARITY_LOGICAL_LIMITS(X)                                                               \
  X(request_json, 16777216, 1000)                                                                  \
  X(json_nesting, 64, 1001)                                                                        \
  X(json_nodes, 1000000, 1002)                                                                     \
  X(templates, 64, 1003)                                                                           \
  X(template_name, 256, 1004)                                                                      \
  X(template_source, 4194304, 1005)                                                                \
  X(template_sources_total, 8388608, 1006)                                                         \
  X(messages, 4096, 1007)                                                                          \
  X(role, 32, 1008)                                                                                \
  X(content_blocks_per_message, 1024, 1009)                                                        \
  X(content_blocks_total, 16384, 1010)                                                             \
  X(text_or_reasoning_value, 4194304, 1011)                                                        \
  X(text_values_total, 12582912, 1012)                                                             \
  X(reasoning_values_total, 8388608, 1013)                                                         \
  X(tool_definitions, 1024, 1014)                                                                  \
  X(tool_calls, 4096, 1015)                                                                        \
  X(tool_results, 4096, 1016)                                                                      \
  X(tool_or_function_name, 256, 1017)                                                              \
  X(tool_call_id, 512, 1018)                                                                       \
  X(tool_definitions_and_arguments, 8388608, 1019)                                                 \
  X(documents, 1024, 1020)                                                                         \
  X(documents_raw_slice, 8388608, 1021)                                                            \
  X(ordered_object_members, 65536, 1022)                                                           \
  X(ordered_object_key, 256, 1023)                                                                 \
  X(media_blocks, 16384, 1024)                                                                     \
  X(media_id, 512, 1025)                                                                           \
  X(media_metadata, 8388608, 1026)                                                                 \
  X(special_tokens, 1024, 1027)                                                                    \
  X(special_token_name, 256, 1028)                                                                 \
  X(special_token_value, 1048576, 1029)                                                            \
  X(special_token_values_total, 4194304, 1030)                                                     \
  X(built_in_tools, 256, 1031)                                                                     \
  X(option_non_identity_string, 256, 1032)                                                         \
  X(profile_or_authenticated_identity, 512, 1033)                                                  \
  X(rendered_utf8, 67108864, 1034)                                                                 \
  X(media_annotations, 16384, 1035)                                                                \
  X(emitted_media_literal, 1048576, 1036)                                                          \
  X(media_required_metadata_names, 256, 1037)                                                      \
  X(media_required_metadata_name, 256, 1038)                                                       \
  X(fixed_media_expansion_count, 16777216, 1039)                                                   \
  X(media_count_validation_rule, 512, 1040)                                                        \
  X(tokenizer_mode, 256, 1041)                                                                     \
  X(logical_capability_set, 22, 1042)                                                              \
  X(canonicalizer_version, 256, 1043)                                                              \
  X(result_metadata, 8388608, 1044)                                                                \
  X(concurrent_renders, 65536, 1045)                                                               \
  X(queued_worker_requests, 65536, 1046)
Status validate_limits(const templarity_limits_v1 &limits) noexcept {
  const Status structure = validate_structure(&limits);
  if (!structure.ok()) {
    return structure;
  }
#define CHECK_LOGICAL(field, hard_maximum, detail_value)                                           \
  if (limits.field > static_cast<std::uint64_t>(hard_maximum)) {                                   \
    return {TEMPLARITY_STATUS_RESOURCE_LIMIT, static_cast<templarity_detail_code>(detail_value)};  \
  }
  TEMPLARITY_LOGICAL_LIMITS(CHECK_LOGICAL)
#undef CHECK_LOGICAL

  if (limits.worker_startup_timeout_ms > 60000 || limits.worker_handshake_timeout_ms > 60000 ||
      limits.worker_render_timeout_ms > 600000 || limits.worker_shutdown_timeout_ms > 60000 ||
      limits.worker_frame_payload_bytes > 453050368 || limits.diagnostic_bytes > 65536 ||
      limits.retained_availability_observations > 65536) {
    return kInvalidLimits;
  }
  const std::uint64_t rendered = limits.rendered_utf8 == 0 ? 67108864 : limits.rendered_utf8;
  const std::uint64_t metadata = limits.result_metadata == 0 ? 8388608 : limits.result_metadata;
  const std::uint64_t frame =
      limits.worker_frame_payload_bytes == 0 ? 453050368 : limits.worker_frame_payload_bytes;
  std::uint64_t rendered_wire = 0;
  std::uint64_t metadata_wire = 0;
  std::uint64_t required = 0;
  if (!templarity::core::checked_multiply(rendered, UINT64_C(6), rendered_wire) ||
      !templarity::core::checked_multiply(metadata, UINT64_C(6), metadata_wire) ||
      !templarity::core::checked_add(rendered_wire, metadata_wire, required) ||
      !templarity::core::checked_add(required, UINT64_C(65536), required) || frame < required) {
    return kInvalidLimits;
  }
  return templarity::core::kOk;
}

Status validate_config(const templarity_renderer_config *config) noexcept {
  Status status = validate_structure(config);
  if (!status.ok()) {
    return status;
  }
  if (config->reserved_zero_2 != 0) {
    return kReservedNonzero;
  }
  if (config->worker_discovery < TEMPLARITY_WORKER_DISABLED ||
      config->worker_discovery > TEMPLARITY_WORKER_EXPLICIT_EXECUTABLE ||
      config->registry_source < TEMPLARITY_REGISTRY_PROJECT_DEFAULT ||
      config->registry_source > TEMPLARITY_REGISTRY_EXTERNAL) {
    return kUnknownEnum;
  }
  status = validate_limits(config->limits);
  if (!status.ok()) {
    return status;
  }
  status = validate_view(config->external_registry_path, true);
  if (!status.ok()) {
    return status;
  }
  status = validate_view(config->external_registry_sha256, true);
  if (!status.ok()) {
    return status;
  }
  status = validate_view(config->worker_executable, true);
  if (!status.ok()) {
    return status;
  }
  if (config->registry_source == TEMPLARITY_REGISTRY_EXTERNAL) {
    if (!absolute_path(config->external_registry_path) ||
        !lowercase_sha256(config->external_registry_sha256)) {
      return kRegistrySource;
    }
  } else if (config->external_registry_path.size != 0 ||
             config->external_registry_sha256.size != 0) {
    return templarity::core::kInvalidStringView;
  }
  if (config->worker_discovery == TEMPLARITY_WORKER_EXPLICIT_EXECUTABLE) {
    if (config->worker_executable.size != 0 && !absolute_path(config->worker_executable)) {
      return templarity::core::kInvalidStringView;
    }
  } else if (config->worker_executable.size != 0) {
    return templarity::core::kInvalidStringView;
  }
  return templarity::core::kOk;
}

templarity_status_code publish_error(
    Status status, const char *diagnostic, templarity_error **out_error,
    std::size_t maximum = sizeof(templarity_error::diagnostic),
    templarity_information_state registry_state = TEMPLARITY_INFORMATION_NOT_APPLICABLE) noexcept {
  if (out_error == nullptr) {
    return status.code;
  }
  templarity_error *error = new (std::nothrow) templarity_error{};
  if (error == nullptr) {
    return TEMPLARITY_STATUS_OUT_OF_MEMORY;
  }
  error->status = status.code;
  error->detail = status.detail;
  error->registry_semantic_identity_state = registry_state;
  const std::size_t length = std::strlen(diagnostic);
  error->diagnostic_size = std::min({length, sizeof(error->diagnostic), maximum});
  std::memcpy(error->diagnostic, diagnostic, error->diagnostic_size);
  *out_error = error;
  return status.code;
}

void begin_error(templarity_error **out_error) noexcept {
  if (out_error != nullptr) {
    *out_error = nullptr;
  }
}

template <typename T> Status prepare_info(T *output) noexcept {
  const Status status = validate_structure(output);
  if (!status.ok()) {
    return status;
  }
  std::memset(output, 0, sizeof(T));
  return templarity::core::kOk;
}

} // namespace

extern "C" {

templarity_status_code TEMPLARITY_CALL
templarity_renderer_create(const templarity_renderer_config *config,
                           templarity_renderer **out_renderer, templarity_error **out_error) {
  begin_error(out_error);
  if (out_renderer == nullptr) {
    return publish_error(kNullPointer, "renderer output is required", out_error,
                         sizeof(templarity_error::diagnostic), TEMPLARITY_INFORMATION_UNKNOWN);
  }
  *out_renderer = nullptr;
  const Status status = validate_config(config);
  if (!status.ok()) {
    return publish_error(status, "renderer configuration rejected", out_error,
                         sizeof(templarity_error::diagnostic), TEMPLARITY_INFORMATION_UNKNOWN);
  }
  const std::size_t diagnostic_maximum = static_cast<std::size_t>(
      config->limits.diagnostic_bytes == 0 ? 4096 : config->limits.diagnostic_bytes);
  return publish_error(kRegistrySemantics, "accepted registry is not implemented in T2.1",
                       out_error, diagnostic_maximum, TEMPLARITY_INFORMATION_UNKNOWN);
}

templarity_status_code TEMPLARITY_CALL templarity_renderer_close(templarity_renderer *renderer,
                                                                 templarity_error **out_error) {
  begin_error(out_error);
  if (renderer == nullptr) {
    return publish_error(kNullPointer, "renderer is required", out_error);
  }
  return TEMPLARITY_STATUS_OK;
}

templarity_status_code TEMPLARITY_CALL templarity_renderer_release(templarity_renderer *renderer) {
  if (renderer == nullptr) {
    return TEMPLARITY_STATUS_INVALID_ARGUMENT;
  }
  delete renderer;
  return TEMPLARITY_STATUS_OK;
}

#define TEMPLARITY_NULL_PRIMARY(name, handle_type, input_parameters, input_check)                  \
  templarity_status_code TEMPLARITY_CALL name input_parameters {                                   \
    begin_error(out_error);                                                                        \
    if (out_handle == nullptr) {                                                                   \
      return publish_error(kNullPointer, "primary output is required", out_error,                  \
                           sizeof(templarity_error::diagnostic), TEMPLARITY_INFORMATION_UNKNOWN);  \
    }                                                                                              \
    *out_handle = nullptr;                                                                         \
    if (!(input_check)) {                                                                          \
      return publish_error(kNullPointer, "required handle is null", out_error,                     \
                           sizeof(templarity_error::diagnostic), TEMPLARITY_INFORMATION_UNKNOWN);  \
    }                                                                                              \
    return publish_error(kRegistrySemantics, "operation is unavailable before T2.2", out_error,    \
                         sizeof(templarity_error::diagnostic), TEMPLARITY_INFORMATION_UNKNOWN);    \
  }

TEMPLARITY_NULL_PRIMARY(templarity_renderer_create_requirements, templarity_fallback_requirements,
                        (const templarity_renderer *renderer,
                         const templarity_render_request *request,
                         templarity_fallback_requirements **out_handle,
                         templarity_error **out_error),
                        renderer != nullptr && request != nullptr)
TEMPLARITY_NULL_PRIMARY(templarity_renderer_probe_fallback, templarity_fallback_snapshot,
                        (templarity_renderer * renderer,
                         const templarity_fallback_requirements *requirements,
                         templarity_fallback_snapshot **out_handle, templarity_error **out_error),
                        renderer != nullptr && requirements != nullptr)
TEMPLARITY_NULL_PRIMARY(templarity_renderer_get_fallback_info, templarity_fallback_snapshot,
                        (const templarity_renderer *renderer,
                         const templarity_fallback_requirements *requirements,
                         templarity_fallback_snapshot **out_handle, templarity_error **out_error),
                        renderer != nullptr && requirements != nullptr)
TEMPLARITY_NULL_PRIMARY(templarity_renderer_render, templarity_render_result,
                        (templarity_renderer * renderer, const templarity_render_request *request,
                         templarity_render_result **out_handle, templarity_error **out_error),
                        renderer != nullptr && request != nullptr)

#undef TEMPLARITY_NULL_PRIMARY

templarity_status_code TEMPLARITY_CALL templarity_fallback_requirements_get_info(
    const templarity_fallback_requirements *requirements, templarity_requirements_info *out_info) {
  const Status status = prepare_info(out_info);
  return !status.ok() ? status.code
                      : (requirements == nullptr ? TEMPLARITY_STATUS_INVALID_ARGUMENT
                                                 : TEMPLARITY_STATUS_INTERNAL_FAILURE);
}

void TEMPLARITY_CALL
templarity_fallback_requirements_release(templarity_fallback_requirements *requirements) {
  delete requirements;
}

templarity_status_code TEMPLARITY_CALL templarity_fallback_snapshot_get_info(
    const templarity_fallback_snapshot *snapshot, templarity_fallback_info *out_info) {
  const Status status = prepare_info(out_info);
  return !status.ok() ? status.code
                      : (snapshot == nullptr ? TEMPLARITY_STATUS_INVALID_ARGUMENT
                                             : TEMPLARITY_STATUS_INTERNAL_FAILURE);
}

templarity_status_code TEMPLARITY_CALL templarity_fallback_snapshot_get_requirements(
    const templarity_fallback_snapshot *snapshot,
    const templarity_fallback_requirements **out_requirements) {
  if (out_requirements == nullptr) {
    return TEMPLARITY_STATUS_INVALID_ARGUMENT;
  }
  *out_requirements = nullptr;
  return snapshot == nullptr ? TEMPLARITY_STATUS_INVALID_ARGUMENT
                             : TEMPLARITY_STATUS_INTERNAL_FAILURE;
}

void TEMPLARITY_CALL templarity_fallback_snapshot_release(templarity_fallback_snapshot *snapshot) {
  delete snapshot;
}

templarity_status_code TEMPLARITY_CALL templarity_render_result_get_info(
    const templarity_render_result *result, templarity_render_result_info *out_info) {
  const Status status = prepare_info(out_info);
  return !status.ok() ? status.code
                      : (result == nullptr ? TEMPLARITY_STATUS_INVALID_ARGUMENT
                                           : TEMPLARITY_STATUS_INTERNAL_FAILURE);
}

void TEMPLARITY_CALL templarity_render_result_release(templarity_render_result *result) {
  delete result;
}

templarity_status_code TEMPLARITY_CALL templarity_error_get_info(const templarity_error *error,
                                                                 templarity_error_info *out_info) {
  const Status status = prepare_info(out_info);
  if (!status.ok()) {
    return status.code;
  }
  if (error == nullptr) {
    return TEMPLARITY_STATUS_INVALID_ARGUMENT;
  }
  templarity_error_info value{};
  value.struct_size = sizeof(value);
  value.abi_version = TEMPLARITY_ABI_VERSION;
  value.status = error->status;
  value.detail = error->detail;
  value.fallback_state = TEMPLARITY_FALLBACK_STATE_UNKNOWN;
  value.registry_semantic_identity.state = error->registry_semantic_identity_state;
  value.diagnostic = {error->diagnostic, error->diagnostic_size};
  *out_info = value;
  return TEMPLARITY_STATUS_OK;
}

void TEMPLARITY_CALL templarity_error_release(templarity_error *error) { delete error; }

} // extern "C"
