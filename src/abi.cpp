#include <templarity/templarity.h>

#include "checked_arithmetic.h"
#include "registry.h"
#include "request.h"
#include "result.h"
#include "status.h"
#include "utf8.h"
#include "worker.h"

#include <algorithm>
#include <climits>
#include <condition_variable>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <limits>
#include <memory>
#include <mutex>
#include <new>
#include <optional>
#include <string>

enum class RendererState { kOpen, kClosing, kClosed };

struct templarity_renderer {
  mutable std::mutex mutex;
  std::condition_variable condition;
  RendererState state = RendererState::kOpen;
  std::size_t admitted_operations = 0;
  std::size_t active_request_operations = 0;
  templarity::core::Status close_result = templarity::core::kOk;
  templarity_limits_v1 limits{};
  templarity_worker_discovery worker_discovery = TEMPLARITY_WORKER_DISABLED;
  std::string worker_executable;
  std::string registry_semantic_identity;
  std::mutex worker_mutex;
  std::condition_variable worker_condition;
  bool worker_operation_active = false;
  std::size_t queued_worker_operations = 0;
  std::uint64_t worker_loss_epoch = 0;
  std::unique_ptr<templarity::core::WorkerSession> worker;
};

struct templarity_fallback_requirements {
  templarity::core::RequirementsFacts facts;
};

struct templarity_fallback_snapshot {
  templarity_fallback_requirements requirements;
  templarity_fallback_state state = TEMPLARITY_FALLBACK_STATE_UNKNOWN;
  std::uint64_t generation = 0;
  std::string diagnostic;
  std::string worker_session_identity;
  std::string worker_protocol_identity;
  std::string worker_implementation_identity;
  std::string reference_environment_identity;
};

struct templarity_render_result {
  std::string rendered_utf8;
  std::optional<std::string> selected_template_name;
  std::string raw_hash;
  std::string compatibility_profile;
  std::string render_input_normalizer_identity;
  std::optional<std::string> response_contract_identity;
  std::uint64_t required_capability_bits = 0;
  std::uint64_t exercised_capability_bits = 0;
  std::string tokenization_contract_json;
};

struct templarity_error {
  templarity_status_code status;
  templarity_detail_code detail;
  templarity_information_state registry_semantic_identity_state;
  std::string registry_semantic_identity;
  std::string diagnostic;
  bool has_fallback_requirements = false;
  templarity_fallback_requirements fallback_requirements;
  templarity_fallback_state fallback_state = TEMPLARITY_FALLBACK_STATE_UNKNOWN;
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

templarity_limits_v1 normalize_limits(const templarity_limits_v1 &configured) noexcept {
  templarity_limits_v1 normalized = configured;
#define NORMALIZE_LOGICAL(field, hard_maximum, detail_value)                                       \
  (void)(detail_value);                                                                            \
  if (normalized.field == 0) {                                                                     \
    normalized.field = hard_maximum;                                                               \
  }
  TEMPLARITY_LOGICAL_LIMITS(NORMALIZE_LOGICAL)
#undef NORMALIZE_LOGICAL
  if (configured.concurrent_renders == 0)
    normalized.concurrent_renders = 64;
  if (configured.queued_worker_requests == 0)
    normalized.queued_worker_requests = 64;
  if (normalized.worker_startup_timeout_ms == 0)
    normalized.worker_startup_timeout_ms = 10000;
  if (normalized.worker_handshake_timeout_ms == 0)
    normalized.worker_handshake_timeout_ms = 10000;
  if (normalized.worker_render_timeout_ms == 0)
    normalized.worker_render_timeout_ms = 120000;
  if (normalized.worker_shutdown_timeout_ms == 0)
    normalized.worker_shutdown_timeout_ms = 10000;
  if (normalized.worker_frame_payload_bytes == 0)
    normalized.worker_frame_payload_bytes = 453050368;
  if (normalized.diagnostic_bytes == 0)
    normalized.diagnostic_bytes = 4096;
  if (normalized.retained_availability_observations == 0)
    normalized.retained_availability_observations = 256;
  return normalized;
}

enum class AdmissionKind { kGeneral, kRequest };

class Admission {
public:
  explicit Admission(templarity_renderer *renderer, AdmissionKind kind = AdmissionKind::kGeneral)
      : renderer_(renderer), kind_(kind) {
    std::lock_guard<std::mutex> lock(renderer_->mutex);
    if (renderer_->state == RendererState::kClosing) {
      status_ = {TEMPLARITY_STATUS_RENDERER_CLOSED, TEMPLARITY_DETAIL_RENDERER_CLOSING};
    } else if (renderer_->state == RendererState::kClosed) {
      status_ = {TEMPLARITY_STATUS_RENDERER_CLOSED, TEMPLARITY_DETAIL_RENDERER_CLOSED};
    } else if (kind_ == AdmissionKind::kRequest &&
               renderer_->active_request_operations >= renderer_->limits.concurrent_renders) {
      status_ = {TEMPLARITY_STATUS_QUEUE_SATURATED, TEMPLARITY_DETAIL_RENDER_CONCURRENCY_SATURATED};
    } else {
      ++renderer_->admitted_operations;
      if (kind_ == AdmissionKind::kRequest)
        ++renderer_->active_request_operations;
      admitted_ = true;
    }
  }

  Admission(const Admission &) = delete;
  Admission &operator=(const Admission &) = delete;

  ~Admission() {
    if (!admitted_)
      return;
    std::lock_guard<std::mutex> lock(renderer_->mutex);
    if (kind_ == AdmissionKind::kRequest)
      --renderer_->active_request_operations;
    --renderer_->admitted_operations;
    renderer_->condition.notify_all();
  }

  Status status() const noexcept { return status_; }

private:
  templarity_renderer *renderer_;
  AdmissionKind kind_;
  bool admitted_ = false;
  Status status_ = templarity::core::kOk;
};

class WorkerQueueAdmission {
public:
  explicit WorkerQueueAdmission(templarity_renderer *renderer) : renderer_(renderer) {
    std::unique_lock<std::mutex> lock(renderer_->mutex);
    epoch_ = renderer_->worker_loss_epoch;
    if (renderer_->worker_operation_active) {
      if (renderer_->queued_worker_operations >= renderer_->limits.queued_worker_requests) {
        status_ = {TEMPLARITY_STATUS_QUEUE_SATURATED, TEMPLARITY_DETAIL_WORKER_QUEUE_SATURATED};
        return;
      }
      ++renderer_->queued_worker_operations;
      renderer_->worker_condition.wait(lock, [this] {
        return !renderer_->worker_operation_active || renderer_->worker_loss_epoch != epoch_;
      });
      --renderer_->queued_worker_operations;
      if (renderer_->worker_loss_epoch != epoch_) {
        status_ = {TEMPLARITY_STATUS_WORKER_FAILURE, TEMPLARITY_DETAIL_WORKER_LOST};
        return;
      }
    }
    renderer_->worker_operation_active = true;
    active_ = true;
  }

  WorkerQueueAdmission(const WorkerQueueAdmission &) = delete;
  WorkerQueueAdmission &operator=(const WorkerQueueAdmission &) = delete;

  ~WorkerQueueAdmission() {
    if (!active_)
      return;
    std::lock_guard<std::mutex> lock(renderer_->mutex);
    renderer_->worker_operation_active = false;
    renderer_->worker_condition.notify_all();
  }

  Status status() const noexcept { return status_; }

  Status mark_session_lost() noexcept {
    if (!active_ || lost_)
      return templarity::core::kOk;
    std::lock_guard<std::mutex> lock(renderer_->mutex);
    if (renderer_->worker_loss_epoch == std::numeric_limits<std::uint64_t>::max())
      return {TEMPLARITY_STATUS_INTERNAL_FAILURE, TEMPLARITY_DETAIL_INTERNAL_INVARIANT};
    ++renderer_->worker_loss_epoch;
    lost_ = true;
    renderer_->worker_condition.notify_all();
    return templarity::core::kOk;
  }

private:
  templarity_renderer *renderer_;
  std::uint64_t epoch_ = 0;
  bool active_ = false;
  bool lost_ = false;
  Status status_ = templarity::core::kOk;
};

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

templarity_status_code
publish_error(Status status, const char *diagnostic, templarity_error **out_error,
              std::size_t maximum = 4096,
              templarity_information_state registry_state = TEMPLARITY_INFORMATION_NOT_APPLICABLE,
              std::string_view registry_identity = {}) noexcept {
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
  try {
    error->registry_semantic_identity.assign(registry_identity);
    error->diagnostic.assign(diagnostic, std::min(std::strlen(diagnostic), maximum));
  } catch (const std::bad_alloc &) {
    delete error;
    return TEMPLARITY_STATUS_OUT_OF_MEMORY;
  }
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

Status validate_request_structure(const templarity_render_request *request) noexcept {
  Status status = validate_structure(request);
  if (!status.ok())
    return status;
  if (request->reserved_zero_2 != 0)
    return kReservedNonzero;
  if (request->fallback_policy < TEMPLARITY_FALLBACK_NATIVE_ONLY ||
      request->fallback_policy > TEMPLARITY_FALLBACK_COMPARE_WITH_PYTHON)
    return kUnknownEnum;
  if (request->request_json.data == nullptr || request->request_json.size == 0)
    return templarity::core::kInvalidStringView;
  return validate_view(request->compatibility_profile, false);
}

templarity_status_code publish_renderer_error(templarity_renderer *renderer, Status status,
                                              const char *diagnostic,
                                              templarity_error **out_error) noexcept {
  return publish_error(status, diagnostic, out_error,
                       static_cast<std::size_t>(renderer->limits.diagnostic_bytes),
                       TEMPLARITY_INFORMATION_AVAILABLE, renderer->registry_semantic_identity);
}

void set_snapshot(templarity_fallback_snapshot &snapshot,
                  const templarity::core::WorkerObservation &observation) {
  snapshot.state = observation.state;
  snapshot.generation = observation.generation;
  snapshot.diagnostic = observation.diagnostic;
  snapshot.worker_session_identity = observation.session_identity;
  snapshot.worker_protocol_identity = observation.protocol_identity;
  snapshot.worker_implementation_identity = observation.implementation_identity;
  snapshot.reference_environment_identity = observation.reference_environment_identity;
}

Status fallback_status(templarity_fallback_state state) noexcept {
  switch (state) {
  case TEMPLARITY_FALLBACK_STATE_DISABLED:
    return {TEMPLARITY_STATUS_FALLBACK_DISABLED, TEMPLARITY_DETAIL_FALLBACK_DISABLED};
  case TEMPLARITY_FALLBACK_STATE_NOT_CONFIGURED:
    return {TEMPLARITY_STATUS_FALLBACK_UNAVAILABLE, TEMPLARITY_DETAIL_WORKER_NOT_CONFIGURED};
  case TEMPLARITY_FALLBACK_STATE_NOT_INSTALLED:
    return {TEMPLARITY_STATUS_FALLBACK_UNAVAILABLE, TEMPLARITY_DETAIL_WORKER_NOT_INSTALLED};
  case TEMPLARITY_FALLBACK_STATE_START_FAILED:
    return {TEMPLARITY_STATUS_FALLBACK_UNAVAILABLE, TEMPLARITY_DETAIL_WORKER_START_FAILED};
  case TEMPLARITY_FALLBACK_STATE_HANDSHAKE_FAILED:
    return {TEMPLARITY_STATUS_FALLBACK_UNAVAILABLE, TEMPLARITY_DETAIL_WORKER_HANDSHAKE_FAILED};
  case TEMPLARITY_FALLBACK_STATE_INCOMPATIBLE_PROTOCOL:
    return {TEMPLARITY_STATUS_FALLBACK_UNAVAILABLE, TEMPLARITY_DETAIL_WORKER_INCOMPATIBLE_PROTOCOL};
  case TEMPLARITY_FALLBACK_STATE_UNSUPPORTED_PROFILE:
    return {TEMPLARITY_STATUS_UNSUPPORTED_PROFILE, TEMPLARITY_DETAIL_UNSUPPORTED_PROFILE};
  case TEMPLARITY_FALLBACK_STATE_UNSUPPORTED_NORMALIZER:
    return {TEMPLARITY_STATUS_UNSUPPORTED_NORMALIZER, TEMPLARITY_DETAIL_UNSUPPORTED_NORMALIZER};
  case TEMPLARITY_FALLBACK_STATE_UNSUPPORTED_PROCESSOR:
    return {TEMPLARITY_STATUS_UNSUPPORTED_PROCESSOR, TEMPLARITY_DETAIL_UNSUPPORTED_PROCESSOR};
  case TEMPLARITY_FALLBACK_STATE_UNSUPPORTED_CAPABILITIES:
    return {TEMPLARITY_STATUS_UNSUPPORTED_CAPABILITY, TEMPLARITY_DETAIL_UNSUPPORTED_CAPABILITIES};
  default:
    return {TEMPLARITY_STATUS_FALLBACK_UNAVAILABLE, TEMPLARITY_DETAIL_WORKER_GENERAL_FAILURE};
  }
}

templarity_status_code publish_scoped_error(templarity_renderer *renderer, Status status,
                                            templarity_fallback_state fallback_state,
                                            const templarity::core::RequirementsFacts &requirements,
                                            const char *diagnostic,
                                            templarity_error **out_error) noexcept {
  const auto code = publish_renderer_error(renderer, status, diagnostic, out_error);
  if (out_error == nullptr || *out_error == nullptr)
    return code;
  try {
    (*out_error)->fallback_requirements.facts = requirements;
    (*out_error)->has_fallback_requirements = true;
    (*out_error)->fallback_state = fallback_state;
  } catch (const std::bad_alloc &) {
    delete *out_error;
    *out_error = nullptr;
    return TEMPLARITY_STATUS_OUT_OF_MEMORY;
  }
  return code;
}

} // namespace

extern "C" {

templarity_status_code TEMPLARITY_CALL
templarity_renderer_create(const templarity_renderer_config *config,
                           templarity_renderer **out_renderer, templarity_error **out_error) {
  begin_error(out_error);
  if (out_renderer == nullptr) {
    return publish_error(kNullPointer, "renderer output is required", out_error, 4096,
                         TEMPLARITY_INFORMATION_UNKNOWN);
  }
  *out_renderer = nullptr;
  const Status status = validate_config(config);
  if (!status.ok()) {
    return publish_error(status, "renderer configuration rejected", out_error, 4096,
                         TEMPLARITY_INFORMATION_UNKNOWN);
  }
  const std::size_t diagnostic_maximum = static_cast<std::size_t>(
      config->limits.diagnostic_bytes == 0 ? 4096 : config->limits.diagnostic_bytes);
  if (config->registry_source != TEMPLARITY_REGISTRY_PROJECT_DEFAULT) {
    return publish_error(kRegistrySemantics, "configured registry source is not implemented",
                         out_error, diagnostic_maximum, TEMPLARITY_INFORMATION_UNKNOWN);
  }
  templarity_renderer *renderer = new (std::nothrow) templarity_renderer{};
  if (renderer == nullptr) {
    return publish_error({TEMPLARITY_STATUS_OUT_OF_MEMORY, TEMPLARITY_DETAIL_OUT_OF_MEMORY},
                         "renderer allocation failed", out_error, diagnostic_maximum,
                         TEMPLARITY_INFORMATION_UNKNOWN);
  }
  try {
    renderer->limits = normalize_limits(config->limits);
    renderer->worker_discovery = config->worker_discovery;
    if (config->worker_executable.size != 0)
      renderer->worker_executable.assign(config->worker_executable.data,
                                         config->worker_executable.size);
    renderer->registry_semantic_identity =
        templarity::core::registry::kProjectDefaultSemanticIdentity;
    renderer->worker = std::make_unique<templarity::core::WorkerSession>(
        renderer->worker_discovery, renderer->worker_executable, renderer->limits);
  } catch (const std::bad_alloc &) {
    delete renderer;
    return publish_error({TEMPLARITY_STATUS_OUT_OF_MEMORY, TEMPLARITY_DETAIL_OUT_OF_MEMORY},
                         "renderer allocation failed", out_error, diagnostic_maximum,
                         TEMPLARITY_INFORMATION_UNKNOWN);
  } catch (...) {
    delete renderer;
    return publish_error({TEMPLARITY_STATUS_INTERNAL_FAILURE, TEMPLARITY_DETAIL_INTERNAL_INVARIANT},
                         "renderer construction failed", out_error, diagnostic_maximum,
                         TEMPLARITY_INFORMATION_UNKNOWN);
  }
  *out_renderer = renderer;
  return TEMPLARITY_STATUS_OK;
}

templarity_status_code TEMPLARITY_CALL templarity_renderer_close(templarity_renderer *renderer,
                                                                 templarity_error **out_error) {
  begin_error(out_error);
  if (renderer == nullptr) {
    return publish_error(kNullPointer, "renderer is required", out_error);
  }
  std::unique_lock<std::mutex> lock(renderer->mutex);
  if (renderer->state == RendererState::kClosed) {
    return TEMPLARITY_STATUS_OK;
  }
  if (renderer->state == RendererState::kClosing) {
    renderer->condition.wait(lock,
                             [renderer] { return renderer->state == RendererState::kClosed; });
    if (!renderer->close_result.ok())
      return publish_renderer_error(renderer, renderer->close_result, "worker shutdown failed",
                                    out_error);
    return TEMPLARITY_STATUS_OK;
  }
  renderer->state = RendererState::kClosing;
  renderer->condition.wait(lock, [renderer] { return renderer->admitted_operations == 0; });
  lock.unlock();
  Status shutdown = templarity::core::kOk;
  {
    std::lock_guard<std::mutex> worker_lock(renderer->worker_mutex);
    shutdown = renderer->worker->shutdown();
  }
  lock.lock();
  renderer->close_result = shutdown;
  renderer->state = RendererState::kClosed;
  lock.unlock();
  renderer->condition.notify_all();
  if (!shutdown.ok())
    return publish_renderer_error(renderer, shutdown, "worker shutdown failed", out_error);
  return TEMPLARITY_STATUS_OK;
}

templarity_status_code TEMPLARITY_CALL templarity_renderer_release(templarity_renderer *renderer) {
  if (renderer == nullptr) {
    return TEMPLARITY_STATUS_INVALID_ARGUMENT;
  }
  const templarity_status_code close_status = templarity_renderer_close(renderer, nullptr);
  delete renderer;
  return close_status;
}

templarity_status_code TEMPLARITY_CALL templarity_renderer_create_requirements(
    const templarity_renderer *renderer, const templarity_render_request *request,
    templarity_fallback_requirements **out_handle, templarity_error **out_error) {
  begin_error(out_error);
  if (out_handle == nullptr)
    return publish_error(kNullPointer, "requirements output is required", out_error);
  *out_handle = nullptr;
  if (renderer == nullptr || request == nullptr)
    return publish_error(kNullPointer, "renderer and request are required", out_error);
  auto *mutable_renderer = const_cast<templarity_renderer *>(renderer);
  Admission admission(mutable_renderer, AdmissionKind::kRequest);
  if (!admission.status().ok())
    return publish_renderer_error(mutable_renderer, admission.status(), "renderer is not open",
                                  out_error);
  Status status = validate_request_structure(request);
  if (!status.ok())
    return publish_renderer_error(mutable_renderer, status, "request structure rejected",
                                  out_error);
  templarity::core::ValidatedRequest validated;
  status = templarity::core::validate_render_request(
      std::string_view(request->request_json.data, request->request_json.size),
      std::string_view(request->compatibility_profile.data, request->compatibility_profile.size),
      renderer->limits, validated);
  if (!status.ok())
    return publish_renderer_error(mutable_renderer, status, "request rejected", out_error);
  auto *requirements = new (std::nothrow) templarity_fallback_requirements{};
  if (requirements == nullptr)
    return publish_renderer_error(
        mutable_renderer, {TEMPLARITY_STATUS_OUT_OF_MEMORY, TEMPLARITY_DETAIL_OUT_OF_MEMORY},
        "requirements allocation failed", out_error);
  try {
    requirements->facts = std::move(validated.requirements);
  } catch (const std::bad_alloc &) {
    delete requirements;
    return publish_renderer_error(
        mutable_renderer, {TEMPLARITY_STATUS_OUT_OF_MEMORY, TEMPLARITY_DETAIL_OUT_OF_MEMORY},
        "requirements allocation failed", out_error);
  }
  *out_handle = requirements;
  return TEMPLARITY_STATUS_OK;
}

templarity_status_code TEMPLARITY_CALL templarity_renderer_probe_fallback(
    templarity_renderer *renderer, const templarity_fallback_requirements *requirements,
    templarity_fallback_snapshot **out_handle, templarity_error **out_error) {
  begin_error(out_error);
  if (out_handle == nullptr)
    return publish_error(kNullPointer, "snapshot output is required", out_error);
  *out_handle = nullptr;
  if (renderer == nullptr || requirements == nullptr)
    return publish_error(kNullPointer, "renderer and requirements are required", out_error);
  Admission admission(renderer);
  if (!admission.status().ok())
    return publish_renderer_error(renderer, admission.status(), "renderer is not open", out_error);
  WorkerQueueAdmission worker_admission(renderer);
  if (!worker_admission.status().ok())
    return publish_renderer_error(renderer, worker_admission.status(),
                                  "worker queue rejected probe", out_error);
  templarity::core::WorkerObservation observation;
  Status status;
  {
    std::lock_guard<std::mutex> lock(renderer->worker_mutex);
    status = renderer->worker->probe(requirements->facts, observation);
  }
  if (status.code == TEMPLARITY_STATUS_WORKER_FAILURE ||
      observation.state == TEMPLARITY_FALLBACK_STATE_START_FAILED ||
      observation.state == TEMPLARITY_FALLBACK_STATE_HANDSHAKE_FAILED ||
      observation.state == TEMPLARITY_FALLBACK_STATE_INCOMPATIBLE_PROTOCOL) {
    const Status queue_status = worker_admission.mark_session_lost();
    if (!queue_status.ok())
      status = queue_status;
  }
  if (!status.ok())
    return publish_renderer_error(renderer, status, "worker probe failed", out_error);
  auto *snapshot = new (std::nothrow) templarity_fallback_snapshot{};
  if (snapshot == nullptr)
    return publish_renderer_error(
        renderer, {TEMPLARITY_STATUS_OUT_OF_MEMORY, TEMPLARITY_DETAIL_OUT_OF_MEMORY},
        "snapshot allocation failed", out_error);
  try {
    snapshot->requirements.facts = requirements->facts;
    set_snapshot(*snapshot, observation);
  } catch (const std::bad_alloc &) {
    delete snapshot;
    return publish_renderer_error(
        renderer, {TEMPLARITY_STATUS_OUT_OF_MEMORY, TEMPLARITY_DETAIL_OUT_OF_MEMORY},
        "snapshot allocation failed", out_error);
  }
  *out_handle = snapshot;
  return TEMPLARITY_STATUS_OK;
}

templarity_status_code TEMPLARITY_CALL templarity_renderer_get_fallback_info(
    const templarity_renderer *renderer, const templarity_fallback_requirements *requirements,
    templarity_fallback_snapshot **out_handle, templarity_error **out_error) {
  begin_error(out_error);
  if (out_handle == nullptr)
    return publish_error(kNullPointer, "snapshot output is required", out_error);
  *out_handle = nullptr;
  if (renderer == nullptr || requirements == nullptr)
    return publish_error(kNullPointer, "renderer and requirements are required", out_error);
  auto *mutable_renderer = const_cast<templarity_renderer *>(renderer);
  auto *snapshot = new (std::nothrow) templarity_fallback_snapshot{};
  if (snapshot == nullptr)
    return publish_renderer_error(
        mutable_renderer, {TEMPLARITY_STATUS_OUT_OF_MEMORY, TEMPLARITY_DETAIL_OUT_OF_MEMORY},
        "snapshot allocation failed", out_error);
  templarity::core::WorkerObservation observation;
  Status status;
  {
    std::lock_guard<std::mutex> lock(mutable_renderer->worker_mutex);
    status = mutable_renderer->worker->get(requirements->facts, observation);
  }
  if (!status.ok()) {
    delete snapshot;
    return publish_renderer_error(mutable_renderer, status, "availability lookup failed",
                                  out_error);
  }
  try {
    snapshot->requirements.facts = requirements->facts;
    set_snapshot(*snapshot, observation);
  } catch (const std::bad_alloc &) {
    delete snapshot;
    return publish_renderer_error(
        mutable_renderer, {TEMPLARITY_STATUS_OUT_OF_MEMORY, TEMPLARITY_DETAIL_OUT_OF_MEMORY},
        "snapshot allocation failed", out_error);
  }
  *out_handle = snapshot;
  return TEMPLARITY_STATUS_OK;
}

templarity_status_code TEMPLARITY_CALL
templarity_renderer_render(templarity_renderer *renderer, const templarity_render_request *request,
                           templarity_render_result **out_handle, templarity_error **out_error) {
  begin_error(out_error);
  if (out_handle == nullptr)
    return publish_error(kNullPointer, "result output is required", out_error);
  *out_handle = nullptr;
  if (renderer == nullptr || request == nullptr)
    return publish_error(kNullPointer, "renderer and request are required", out_error);
  Admission admission(renderer, AdmissionKind::kRequest);
  if (!admission.status().ok())
    return publish_renderer_error(renderer, admission.status(), "renderer is not open", out_error);
  Status status = validate_request_structure(request);
  if (!status.ok())
    return publish_renderer_error(renderer, status, "request structure rejected", out_error);
  templarity::core::ValidatedRequest validated;
  status = templarity::core::validate_render_request(
      std::string_view(request->request_json.data, request->request_json.size),
      std::string_view(request->compatibility_profile.data, request->compatibility_profile.size),
      renderer->limits, validated);
  if (!status.ok())
    return publish_renderer_error(renderer, status, "request rejected", out_error);
  if (request->fallback_policy == TEMPLARITY_FALLBACK_NATIVE_ONLY ||
      request->fallback_policy == TEMPLARITY_FALLBACK_COMPARE_WITH_PYTHON) {
    return publish_renderer_error(
        renderer, {TEMPLARITY_STATUS_UNSUPPORTED_TEMPLATE, TEMPLARITY_DETAIL_UNSUPPORTED_TEMPLATE},
        "entry-free registry has no native formatter", out_error);
  }
  WorkerQueueAdmission worker_admission(renderer);
  if (!worker_admission.status().ok()) {
    if (worker_admission.status().code == TEMPLARITY_STATUS_WORKER_FAILURE)
      return publish_scoped_error(renderer, worker_admission.status(),
                                  TEMPLARITY_FALLBACK_STATE_WORKER_LOST, validated.requirements,
                                  "queued worker operation lost", out_error);
    return publish_renderer_error(renderer, worker_admission.status(),
                                  "worker queue rejected render", out_error);
  }
  templarity::core::WorkerRenderResult worker_result;
  templarity::core::WorkerObservation observation;
  {
    std::lock_guard<std::mutex> lock(renderer->worker_mutex);
    status =
        renderer->worker->render(validated, request->fallback_policy, worker_result, observation);
  }
  if (!status.ok()) {
    if (status.code == TEMPLARITY_STATUS_WORKER_FAILURE ||
        observation.state == TEMPLARITY_FALLBACK_STATE_START_FAILED ||
        observation.state == TEMPLARITY_FALLBACK_STATE_HANDSHAKE_FAILED ||
        observation.state == TEMPLARITY_FALLBACK_STATE_INCOMPATIBLE_PROTOCOL ||
        observation.state == TEMPLARITY_FALLBACK_STATE_WORKER_LOST) {
      const Status queue_status = worker_admission.mark_session_lost();
      if (!queue_status.ok())
        status = queue_status;
    }
    if (status.code == TEMPLARITY_STATUS_OUT_OF_MEMORY ||
        status.code == TEMPLARITY_STATUS_INTERNAL_FAILURE)
      return publish_renderer_error(renderer, status, "Python fallback render failed", out_error);
    if (status.code == TEMPLARITY_STATUS_FALLBACK_UNAVAILABLE ||
        status.code == TEMPLARITY_STATUS_FALLBACK_DISABLED)
      status = fallback_status(observation.state);
    if (status.code == TEMPLARITY_STATUS_FALLBACK_DISABLED ||
        status.code == TEMPLARITY_STATUS_FALLBACK_UNAVAILABLE ||
        status.code == TEMPLARITY_STATUS_UNSUPPORTED_PROFILE ||
        status.code == TEMPLARITY_STATUS_UNSUPPORTED_NORMALIZER ||
        status.code == TEMPLARITY_STATUS_UNSUPPORTED_PROCESSOR ||
        status.code == TEMPLARITY_STATUS_UNSUPPORTED_CAPABILITY ||
        status.code == TEMPLARITY_STATUS_WORKER_FAILURE)
      return publish_scoped_error(renderer, status, observation.state, validated.requirements,
                                  "Python fallback render failed", out_error);
    return publish_renderer_error(renderer, status, "Python fallback render failed", out_error);
  }
  templarity::core::ValidatedWorkerResult checked;
  status = templarity::core::validate_worker_result(worker_result.result_json, validated,
                                                    renderer->limits, checked);
  if (!status.ok()) {
    if (status.code == TEMPLARITY_STATUS_OUT_OF_MEMORY ||
        status.code == TEMPLARITY_STATUS_INTERNAL_FAILURE)
      return publish_renderer_error(renderer, status, "worker result validation failed", out_error);
    {
      std::lock_guard<std::mutex> lock(renderer->worker_mutex);
      const Status invalidation = renderer->worker->invalidate(validated.requirements, observation);
      if (!invalidation.ok())
        status = invalidation;
    }
    const Status queue_status = worker_admission.mark_session_lost();
    if (!queue_status.ok())
      status = queue_status;
    return publish_scoped_error(renderer, status, observation.state, validated.requirements,
                                "worker result rejected", out_error);
  }
  auto *result = new (std::nothrow) templarity_render_result{};
  if (result == nullptr)
    return publish_renderer_error(
        renderer, {TEMPLARITY_STATUS_OUT_OF_MEMORY, TEMPLARITY_DETAIL_OUT_OF_MEMORY},
        "result allocation failed", out_error);
  try {
    result->rendered_utf8 = std::move(checked.rendered_utf8);
    result->selected_template_name = std::move(checked.selected_template_name);
    result->raw_hash = std::move(checked.raw_hash);
    result->compatibility_profile = std::move(checked.compatibility_profile);
    result->render_input_normalizer_identity = std::move(checked.render_input_normalizer_identity);
    result->response_contract_identity = std::move(checked.response_contract_identity);
    result->required_capability_bits = checked.required_capability_bits;
    result->exercised_capability_bits = checked.exercised_capability_bits;
    result->tokenization_contract_json = std::move(checked.tokenization_contract_json);
  } catch (const std::bad_alloc &) {
    delete result;
    return publish_renderer_error(
        renderer, {TEMPLARITY_STATUS_OUT_OF_MEMORY, TEMPLARITY_DETAIL_OUT_OF_MEMORY},
        "result allocation failed", out_error);
  }
  *out_handle = result;
  return TEMPLARITY_STATUS_OK;
}

templarity_status_code TEMPLARITY_CALL templarity_fallback_requirements_get_info(
    const templarity_fallback_requirements *requirements, templarity_requirements_info *out_info) {
  const Status status = prepare_info(out_info);
  if (!status.ok())
    return status.code;
  if (requirements == nullptr)
    return TEMPLARITY_STATUS_INVALID_ARGUMENT;
  templarity_requirements_info value{};
  value.struct_size = sizeof(value);
  value.abi_version = TEMPLARITY_ABI_VERSION;
  value.compatibility_profile = {requirements->facts.compatibility_profile.data(),
                                 requirements->facts.compatibility_profile.size()};
  value.render_input_normalizer_identity = {
      requirements->facts.render_input_normalizer_identity.data(),
      requirements->facts.render_input_normalizer_identity.size()};
  value.processor_identity.presence = requirements->facts.processor_identity.has_value()
                                          ? TEMPLARITY_PRESENCE_VALUE
                                          : TEMPLARITY_PRESENCE_NULL;
  if (requirements->facts.processor_identity.has_value()) {
    value.processor_identity.value = {requirements->facts.processor_identity->data(),
                                      requirements->facts.processor_identity->size()};
  }
  value.required_capability_bits = requirements->facts.required_capability_bits;
  *out_info = value;
  return TEMPLARITY_STATUS_OK;
}

void TEMPLARITY_CALL
templarity_fallback_requirements_release(templarity_fallback_requirements *requirements) {
  delete requirements;
}

templarity_status_code TEMPLARITY_CALL templarity_fallback_snapshot_get_info(
    const templarity_fallback_snapshot *snapshot, templarity_fallback_info *out_info) {
  const Status status = prepare_info(out_info);
  if (!status.ok())
    return status.code;
  if (snapshot == nullptr)
    return TEMPLARITY_STATUS_INVALID_ARGUMENT;
  templarity_fallback_info value{};
  value.struct_size = sizeof(value);
  value.abi_version = TEMPLARITY_ABI_VERSION;
  value.state = snapshot->state;
  value.observation_generation = snapshot->generation;
  const auto information = [](const std::string &identity) {
    templarity_information_string value{};
    value.state =
        identity.empty() ? TEMPLARITY_INFORMATION_UNKNOWN : TEMPLARITY_INFORMATION_AVAILABLE;
    if (!identity.empty())
      value.value = {identity.data(), identity.size()};
    return value;
  };
  value.worker_session_identity = information(snapshot->worker_session_identity);
  value.worker_protocol_identity = information(snapshot->worker_protocol_identity);
  value.worker_implementation_identity = information(snapshot->worker_implementation_identity);
  value.reference_environment_identity = information(snapshot->reference_environment_identity);
  value.diagnostic = {snapshot->diagnostic.data(), snapshot->diagnostic.size()};
  *out_info = value;
  return TEMPLARITY_STATUS_OK;
}

templarity_status_code TEMPLARITY_CALL templarity_fallback_snapshot_get_requirements(
    const templarity_fallback_snapshot *snapshot,
    const templarity_fallback_requirements **out_requirements) {
  if (out_requirements == nullptr) {
    return TEMPLARITY_STATUS_INVALID_ARGUMENT;
  }
  *out_requirements = nullptr;
  if (snapshot == nullptr)
    return TEMPLARITY_STATUS_INVALID_ARGUMENT;
  *out_requirements = &snapshot->requirements;
  return TEMPLARITY_STATUS_OK;
}

void TEMPLARITY_CALL templarity_fallback_snapshot_release(templarity_fallback_snapshot *snapshot) {
  delete snapshot;
}

templarity_status_code TEMPLARITY_CALL templarity_render_result_get_info(
    const templarity_render_result *result, templarity_render_result_info *out_info) {
  const Status status = prepare_info(out_info);
  if (!status.ok())
    return status.code;
  if (result == nullptr)
    return TEMPLARITY_STATUS_INVALID_ARGUMENT;
  const auto optional = [](const std::optional<std::string> &source) {
    templarity_optional_string value{};
    value.presence = source ? TEMPLARITY_PRESENCE_VALUE : TEMPLARITY_PRESENCE_NULL;
    if (source)
      value.value = {source->data(), source->size()};
    return value;
  };
  templarity_render_result_info value{};
  value.struct_size = sizeof(value);
  value.abi_version = TEMPLARITY_ABI_VERSION;
  value.backend = TEMPLARITY_BACKEND_PYTHON;
  value.required_capability_bits = result->required_capability_bits;
  value.exercised_capability_bits = result->exercised_capability_bits;
  value.rendered_utf8 = {result->rendered_utf8.data(), result->rendered_utf8.size()};
  value.selected_template_name = optional(result->selected_template_name);
  value.raw_hash = {result->raw_hash.data(), result->raw_hash.size()};
  value.canonical_hash.presence = TEMPLARITY_PRESENCE_NULL;
  value.canonicalizer_version.presence = TEMPLARITY_PRESENCE_NULL;
  value.compatibility_profile = {result->compatibility_profile.data(),
                                 result->compatibility_profile.size()};
  value.render_input_normalizer_identity = {result->render_input_normalizer_identity.data(),
                                            result->render_input_normalizer_identity.size()};
  value.registry_semantic_identity.presence = TEMPLARITY_PRESENCE_NULL;
  value.registry_entry_identity.presence = TEMPLARITY_PRESENCE_NULL;
  value.native_formatter_identity.presence = TEMPLARITY_PRESENCE_NULL;
  value.response_contract_identity = optional(result->response_contract_identity);
  value.tokenization_contract_json = {result->tokenization_contract_json.data(),
                                      result->tokenization_contract_json.size()};
  *out_info = value;
  return TEMPLARITY_STATUS_OK;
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
  value.fallback_state = error->fallback_state;
  value.has_fallback_requirements = error->has_fallback_requirements ? 1U : 0U;
  if (error->has_fallback_requirements)
    value.fallback_requirements = &error->fallback_requirements;
  value.registry_semantic_identity.state = error->registry_semantic_identity_state;
  if (error->registry_semantic_identity_state == TEMPLARITY_INFORMATION_AVAILABLE) {
    value.registry_semantic_identity.value = {error->registry_semantic_identity.data(),
                                              error->registry_semantic_identity.size()};
  }
  value.diagnostic = {error->diagnostic.data(), error->diagnostic.size()};
  *out_info = value;
  return TEMPLARITY_STATUS_OK;
}

void TEMPLARITY_CALL templarity_error_release(templarity_error *error) { delete error; }

} // extern "C"
