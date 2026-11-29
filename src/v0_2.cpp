#include <templarity/templarity_v0_2.h>

#include "json.h"
#include "native_formatter.h"
#include "sha256.h"
#include "utf8.h"

#include <algorithm>
#include <array>
#include <atomic>
#include <cerrno>
#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <cstring>
#include <exception>
#include <limits>
#include <map>
#include <memory>
#include <mutex>
#include <new>
#include <optional>
#include <set>
#include <sstream>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#if !defined(_WIN32)
#include <fcntl.h>
#include <poll.h>
#include <pthread.h>
#include <signal.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#endif

namespace {

using Clock = std::chrono::steady_clock;
constexpr std::string_view kProtocol = "templarity-private-pipe-v0.2.1";
using templarity::native::kRenderedMaximum;
constexpr std::size_t kGenerationSpanMaximum = 8192U;
constexpr std::size_t kJsonWorstEscapedByte = 6U;
constexpr std::size_t kOperationIdMaximum = 256U;
constexpr std::size_t kMaximumSpanObjectBytes = 41U;
constexpr std::size_t kMaximumSuccessFixedBytes = 157U;
constexpr std::size_t kFrameMaximum =
    kMaximumSuccessFixedBytes + kJsonWorstEscapedByte * kOperationIdMaximum +
    kJsonWorstEscapedByte * kRenderedMaximum +
    kGenerationSpanMaximum * kMaximumSpanObjectBytes + (kGenerationSpanMaximum - 1U);
static_assert(kFrameMaximum == 50677404U && kFrameMaximum <= UINT32_MAX,
              "private frame bound must carry every valid success response");
constexpr auto kCleanupTimeout = std::chrono::seconds(2);

enum class DeadlineRelation { kBefore, kExact, kAfter };

DeadlineRelation deadline_relation(Clock::time_point observed,
                                   Clock::time_point deadline) noexcept {
  if (observed < deadline)
    return DeadlineRelation::kBefore;
  if (observed == deadline)
    return DeadlineRelation::kExact;
  return DeadlineRelation::kAfter;
}

#if defined(TEMPLARITY_V0_2_TESTING)
struct AllocationFaultState {
  std::mutex mutex;
  std::condition_variable condition;
  bool armed = false;
  bool reached = false;
  bool released = false;
};

AllocationFaultState allocation_fault;
AllocationFaultState worker_publication_barrier;
AllocationFaultState worker_exception_barrier;
AllocationFaultState close_join_barrier;
std::atomic<int> completion_clock_relation{0};
std::atomic<int> worker_exception_fault{0};

Clock::time_point completion_observation(Clock::time_point deadline) noexcept {
  switch (completion_clock_relation.exchange(0, std::memory_order_acq_rel)) {
  case 1:
    return deadline - Clock::duration{1};
  case 2:
    return deadline;
  case 3:
    return deadline + Clock::duration{1};
  default:
    return Clock::now();
  }
}

void allocation_fault_checkpoint() {
  std::unique_lock<std::mutex> lock(allocation_fault.mutex);
  if (!allocation_fault.armed)
    return;
  allocation_fault.reached = true;
  allocation_fault.condition.notify_all();
  allocation_fault.condition.wait(lock, [] { return allocation_fault.released; });
  allocation_fault.armed = false;
  throw std::bad_alloc();
}

void backend_publication_checkpoint() {
  std::unique_lock<std::mutex> lock(worker_publication_barrier.mutex);
  if (!worker_publication_barrier.armed || worker_publication_barrier.reached)
    return;
  worker_publication_barrier.reached = true;
  worker_publication_barrier.condition.notify_all();
  worker_publication_barrier.condition.wait(lock, [] { return worker_publication_barrier.released; });
  worker_publication_barrier.armed = false;
}

void worker_exception_checkpoint(int point) {
  int expected = point;
  if (!worker_exception_fault.compare_exchange_strong(expected, 0, std::memory_order_acq_rel))
    return;
  std::unique_lock<std::mutex> lock(worker_exception_barrier.mutex);
  if (worker_exception_barrier.armed) {
    worker_exception_barrier.reached = true;
    worker_exception_barrier.condition.notify_all();
    worker_exception_barrier.condition.wait(
        lock, [] { return worker_exception_barrier.released; });
    worker_exception_barrier.armed = false;
  }
  throw std::bad_alloc();
}

void close_join_checkpoint() {
  std::lock_guard<std::mutex> lock(close_join_barrier.mutex);
  if (!close_join_barrier.armed)
    return;
  close_join_barrier.reached = true;
  close_join_barrier.armed = false;
  close_join_barrier.condition.notify_all();
}
#else
void allocation_fault_checkpoint() {}
void backend_publication_checkpoint() {}
void worker_exception_checkpoint(int) {}
void close_join_checkpoint() {}

Clock::time_point completion_observation(Clock::time_point) noexcept { return Clock::now(); }
#endif

struct FailureValue {
  templarity_v0_2_failure_operation_id_state operation_id_state =
      TEMPLARITY_V0_2_FAILURE_OPERATION_ID_REJECTED;
  std::string operation_id;
  templarity_v0_2_logical_category category = TEMPLARITY_V0_2_CATEGORY_INTERNAL_INVARIANT;
  templarity_v0_2_logical_detail detail = TEMPLARITY_V0_2_DETAIL_INVARIANT_VIOLATION;
  std::optional<std::string> diagnostic;
};

struct SelectedTemplate {
  templarity_v0_2_template_kind kind = TEMPLARITY_V0_2_TEMPLATE_SINGLE;
  std::string source;
  std::optional<std::string> name;
  std::vector<std::pair<std::string, std::string>> members;
};

struct RequestValue {
  std::string operation_id;
  SelectedTemplate selected;
  std::string_view context_json;
  templarity_v0_2_nullable_boolean generation_prompt = TEMPLARITY_V0_2_NULLABLE_BOOL_ABSENT;
  templarity_v0_2_continuation_kind continuation = TEMPLARITY_V0_2_CONTINUATION_ABSENT;
  templarity_v0_2_optional_boolean track_generation = TEMPLARITY_V0_2_OPTIONAL_BOOL_ABSENT;
  templarity_v0_2_boolean add_special_tokens = TEMPLARITY_V0_2_FALSE;
  templarity_v0_2_fallback_policy policy = TEMPLARITY_V0_2_NATIVE_ONLY;
  std::string continuation_field;
  std::string tokenizer_identity;
  std::uint64_t timeout_ms = 0;
};

struct Operation {
  explicit Operation(std::string value) : id(std::move(value)) {}
  std::string id;
  std::atomic<bool> cancelled{false};
};

enum class RendererState { kOpen, kClosing, kClosed };

struct WorkerState {
#if !defined(_WIN32)
  pid_t pid = -1;
  int input = -1;
  int output = -1;
  int error = -1;
#endif
  std::uint64_t generation = 0;
  std::uint64_t request_id = 0;
  bool ready = false;
};

bool zeroes(const std::uint64_t (&values)[4]) noexcept {
  return std::all_of(std::begin(values), std::end(values),
                     [](std::uint64_t value) { return value == 0; });
}

bool valid_shape(templarity_v0_2_byte_view view) noexcept {
  return view.data != nullptr || view.size == 0;
}

bool valid_shape(templarity_v0_2_template_member_view view) noexcept {
  return view.data != nullptr || view.count == 0;
}

std::string_view bytes(templarity_v0_2_byte_view view) noexcept {
  if (view.size == 0)
    return {};
  return {reinterpret_cast<const char *>(view.data), view.size};
}

bool valid_utf8(std::string_view value, bool reject_nul = true) noexcept {
  templarity::core::ValidatedUtf8View checked;
  return templarity::core::validate_utf8(value.data(), value.size(),
                                         reject_nul ? templarity::core::NullPolicy::kReject
                                                    : templarity::core::NullPolicy::kAllow,
                                         checked)
      .ok();
}

FailureValue logical(templarity_v0_2_logical_category category,
                     templarity_v0_2_logical_detail detail,
                     const std::optional<std::string> &operation_id) {
  FailureValue value;
  value.category = category;
  value.detail = detail;
  /* Publication uses the preallocated, authenticated operation-ID copy. */
  (void)operation_id;
  return value;
}

std::optional<FailureValue> classify_operation_id(std::string_view value) {
  if (value.empty() || value.find('\0') != std::string_view::npos)
    return logical(TEMPLARITY_V0_2_CATEGORY_INVALID_REQUEST,
                   TEMPLARITY_V0_2_DETAIL_SEMANTIC_VIOLATION, std::nullopt);
  if (value.size() > 256)
    return logical(TEMPLARITY_V0_2_CATEGORY_RESOURCE_LIMIT, TEMPLARITY_V0_2_DETAIL_OPERATION_ID,
                   std::nullopt);
  if (!valid_utf8(value))
    return logical(TEMPLARITY_V0_2_CATEGORY_INVALID_REQUEST, TEMPLARITY_V0_2_DETAIL_INVALID_UTF8,
                   std::nullopt);
  return std::nullopt;
}

struct ContextState {
  templarity::core::json::Value root;
  std::uint64_t nodes = 0;
  std::uint64_t members = 0;
  std::uint64_t items = 0;
};

std::optional<FailureValue> validate_context(std::string_view source,
                                             const std::optional<std::string> &operation_id,
                                             ContextState &state) {
  if (source.size() > 1048576)
    return logical(TEMPLARITY_V0_2_CATEGORY_RESOURCE_LIMIT, TEMPLARITY_V0_2_DETAIL_RAW_CONTEXT_JSON,
                   operation_id);
  const auto status =
      templarity::core::json::parse(source, {64, 100000, false, true, 768}, state.root);
  if (!status.ok()) {
    if (status.code == TEMPLARITY_STATUS_INVALID_UTF8) {
      const auto detail = source.size() >= 3 && static_cast<unsigned char>(source[0]) == 0xefU &&
                                  static_cast<unsigned char>(source[1]) == 0xbbU &&
                                  static_cast<unsigned char>(source[2]) == 0xbfU
                              ? TEMPLARITY_V0_2_DETAIL_BOM_NOT_PERMITTED
                              : TEMPLARITY_V0_2_DETAIL_INVALID_UTF8;
      return logical(TEMPLARITY_V0_2_CATEGORY_INVALID_REQUEST, detail, operation_id);
    }
    if (status.detail == TEMPLARITY_DETAIL_JSON_DUPLICATE_KEY)
      return logical(TEMPLARITY_V0_2_CATEGORY_INVALID_REQUEST,
                     TEMPLARITY_V0_2_DETAIL_DUPLICATE_MEMBER, operation_id);
    if (status.detail == TEMPLARITY_DETAIL_JSON_LEXICAL_NUMBER ||
        status.detail == TEMPLARITY_DETAIL_JSON_NUMBER_RANGE) {
      if (status.code == TEMPLARITY_STATUS_RESOURCE_LIMIT)
        return logical(TEMPLARITY_V0_2_CATEGORY_RESOURCE_LIMIT, TEMPLARITY_V0_2_DETAIL_NUMBER_TOKEN,
                       operation_id);
      return logical(TEMPLARITY_V0_2_CATEGORY_INVALID_REQUEST,
                     TEMPLARITY_V0_2_DETAIL_INVALID_NUMBER, operation_id);
    }
    if (status.detail == TEMPLARITY_DETAIL_LIMIT_JSON_NESTING)
      return logical(TEMPLARITY_V0_2_CATEGORY_RESOURCE_LIMIT, TEMPLARITY_V0_2_DETAIL_JSON_DEPTH,
                     operation_id);
    if (status.detail == TEMPLARITY_DETAIL_LIMIT_JSON_NODES)
      return logical(TEMPLARITY_V0_2_CATEGORY_RESOURCE_LIMIT, TEMPLARITY_V0_2_DETAIL_JSON_NODES,
                     operation_id);
    return logical(TEMPLARITY_V0_2_CATEGORY_INVALID_REQUEST, TEMPLARITY_V0_2_DETAIL_JSON_SYNTAX,
                   operation_id);
  }
  if (state.root.type != templarity::core::json::Type::kObject)
    return logical(TEMPLARITY_V0_2_CATEGORY_INVALID_REQUEST,
                   TEMPLARITY_V0_2_DETAIL_SCHEMA_VIOLATION, operation_id);
  std::vector<const templarity::core::json::Value *> stack{&state.root};
  while (!stack.empty()) {
    const auto *value = stack.back();
    stack.pop_back();
    ++state.nodes;
    if (value->type == templarity::core::json::Type::kObject) {
      if (value->object.size() > 16384)
        return logical(TEMPLARITY_V0_2_CATEGORY_RESOURCE_LIMIT,
                       TEMPLARITY_V0_2_DETAIL_OBJECT_MEMBERS, operation_id);
      state.members += value->object.size();
      if (state.members > 65536)
        return logical(TEMPLARITY_V0_2_CATEGORY_RESOURCE_LIMIT,
                       TEMPLARITY_V0_2_DETAIL_OBJECT_MEMBERS_TOTAL, operation_id);
      for (const auto &item : value->object) {
        if (item.first.find('\0') != std::string::npos)
          return logical(TEMPLARITY_V0_2_CATEGORY_INVALID_REQUEST,
                         TEMPLARITY_V0_2_DETAIL_EMBEDDED_NUL, operation_id);
        if (item.first.size() > 1024)
          return logical(TEMPLARITY_V0_2_CATEGORY_RESOURCE_LIMIT, TEMPLARITY_V0_2_DETAIL_OBJECT_KEY,
                         operation_id);
        stack.push_back(&item.second);
      }
    } else if (value->type == templarity::core::json::Type::kArray) {
      if (value->array.size() > 65536)
        return logical(TEMPLARITY_V0_2_CATEGORY_RESOURCE_LIMIT, TEMPLARITY_V0_2_DETAIL_ARRAY_ITEMS,
                       operation_id);
      state.items += value->array.size();
      if (state.items > 99994)
        return logical(TEMPLARITY_V0_2_CATEGORY_RESOURCE_LIMIT,
                       TEMPLARITY_V0_2_DETAIL_ARRAY_ITEMS_TOTAL, operation_id);
      for (const auto &item : value->array)
        stack.push_back(&item);
    } else if (value->type == templarity::core::json::Type::kString) {
      if (value->string.find('\0') != std::string::npos)
        return logical(TEMPLARITY_V0_2_CATEGORY_INVALID_REQUEST,
                       TEMPLARITY_V0_2_DETAIL_EMBEDDED_NUL, operation_id);
      if (value->string.size() > 262144)
        return logical(TEMPLARITY_V0_2_CATEGORY_RESOURCE_LIMIT, TEMPLARITY_V0_2_DETAIL_STRING_VALUE,
                       operation_id);
    }
  }
  return std::nullopt;
}

std::optional<FailureValue>
validate_projected_context(const ContextState &state,
                           const std::optional<std::string> &operation_id) {
  if (state.root.find("add_generation_prompt") != nullptr)
    return logical(TEMPLARITY_V0_2_CATEGORY_INVALID_REQUEST,
                   TEMPLARITY_V0_2_DETAIL_SEMANTIC_VIOLATION, operation_id);

  std::uint64_t additions = 1;
  for (std::string_view name : {"messages", "tools", "documents"}) {
    if (state.root.find(name) == nullptr)
      ++additions;
  }
  const auto root_members = static_cast<std::uint64_t>(state.root.object.size()) + additions;
  if (root_members > 16384)
    return logical(TEMPLARITY_V0_2_CATEGORY_RESOURCE_LIMIT,
                   TEMPLARITY_V0_2_DETAIL_OBJECT_MEMBERS, operation_id);
  if (state.members > 65536U - additions)
    return logical(TEMPLARITY_V0_2_CATEGORY_RESOURCE_LIMIT,
                   TEMPLARITY_V0_2_DETAIL_OBJECT_MEMBERS_TOTAL, operation_id);
  if (state.nodes > 100000U - additions)
    return logical(TEMPLARITY_V0_2_CATEGORY_RESOURCE_LIMIT, TEMPLARITY_V0_2_DETAIL_JSON_NODES,
                   operation_id);
  return std::nullopt;
}

void escape_json(std::ostream &output, std::string_view value) {
  static constexpr char hex[] = "0123456789abcdef";
  output << '"';
  for (char character : value) {
    const auto byte = static_cast<unsigned char>(character);
    switch (byte) {
    case '"':
      output << "\\\"";
      break;
    case '\\':
      output << "\\\\";
      break;
    case '\b':
      output << "\\b";
      break;
    case '\f':
      output << "\\f";
      break;
    case '\n':
      output << "\\n";
      break;
    case '\r':
      output << "\\r";
      break;
    case '\t':
      output << "\\t";
      break;
    default:
      if (byte < 0x20U)
        output << "\\u00" << hex[byte >> 4U] << hex[byte & 0x0fU];
      else
        output << static_cast<char>(byte);
    }
  }
  output << '"';
}

templarity_v0_2_sha256 digest(std::string_view value) {
  const std::string identity = templarity::core::sha256_identity(value);
  templarity_v0_2_sha256 result{};
  for (std::size_t index = 0; index < 32; ++index) {
    const auto digit = [](char character) -> unsigned {
      return character <= '9' ? static_cast<unsigned>(character - '0')
                              : static_cast<unsigned>(character - 'a' + 10);
    };
    result.bytes[index] = static_cast<std::uint8_t>((digit(identity[7 + index * 2]) << 4U) |
                                                    digit(identity[8 + index * 2]));
  }
  return result;
}

bool exact_keys(const templarity::core::json::Value &value,
                std::initializer_list<std::string_view> names) {
  if (value.type != templarity::core::json::Type::kObject || value.object.size() != names.size())
    return false;
  return std::all_of(names.begin(), names.end(),
                     [&value](std::string_view name) { return value.find(name) != nullptr; });
}

bool json_text(const templarity::core::json::Value *value, std::string_view expected) {
  return value != nullptr && value->type == templarity::core::json::Type::kString &&
         value->string == expected;
}

bool json_uint(const templarity::core::json::Value *value, std::uint64_t &output) {
  if (value == nullptr || value->type != templarity::core::json::Type::kInteger ||
      (!value->integer_exceeds_int64 && value->integer < 0))
    return false;
  output = value->integer_exceeds_int64 ? value->unsigned_integer
                                        : static_cast<std::uint64_t>(value->integer);
  return true;
}

} // namespace

struct templarity_v0_2_result {
  std::string operation_id;
  std::string rendered_utf8;
  templarity_v0_2_template_kind template_kind = TEMPLARITY_V0_2_TEMPLATE_SINGLE;
  templarity_v0_2_backend backend = TEMPLARITY_V0_2_BACKEND_PYTHON_FALLBACK;
  std::optional<std::string> selected_name;
  templarity_v0_2_sha256 selected_digest{};
  std::vector<templarity_v0_2_generation_span> spans;
  std::string tokenizer_identity;
  templarity_v0_2_boolean add_special_tokens = TEMPLARITY_V0_2_FALSE;
  templarity_v0_2_sha256 rendered_digest{};
};

struct templarity_v0_2_logical_failure {
  FailureValue value;
};

struct templarity_v0_2_renderer {
  std::string managed_root;
  bool root_present = false;
  std::mutex lifecycle_mutex;
  std::condition_variable lifecycle_cv;
  RendererState state = RendererState::kOpen;
  std::size_t active_calls = 0;
  std::map<std::string, std::shared_ptr<Operation>> operations;
  templarity_v0_2_invocation_status close_status = TEMPLARITY_V0_2_INVOKE_OK;
  bool close_owner = false;
  std::mutex worker_serial;
  std::mutex worker_control;
  WorkerState worker;
  std::weak_ptr<Operation> worker_operation;
};

namespace {

class Admission {
public:
  explicit Admission(templarity_v0_2_renderer *renderer) : renderer_(renderer) {
    std::lock_guard<std::mutex> lock(renderer_->lifecycle_mutex);
    if (renderer_->state == RendererState::kOpen) {
      ++renderer_->active_calls;
      admitted_ = true;
      status_ = TEMPLARITY_V0_2_INVOKE_OK;
    } else {
      status_ = renderer_->state == RendererState::kClosing
                    ? TEMPLARITY_V0_2_INVOKE_RENDERER_CLOSING
                    : TEMPLARITY_V0_2_INVOKE_RENDERER_CLOSED;
    }
  }
  ~Admission() {
    if (!admitted_)
      return;
    std::lock_guard<std::mutex> lock(renderer_->lifecycle_mutex);
    --renderer_->active_calls;
    if (renderer_->active_calls == 0)
      renderer_->lifecycle_cv.notify_all();
  }
  templarity_v0_2_invocation_status status() const noexcept { return status_; }

private:
  templarity_v0_2_renderer *renderer_;
  bool admitted_ = false;
  templarity_v0_2_invocation_status status_ = TEMPLARITY_V0_2_INVOKE_INTERNAL_FAILURE;
};

std::optional<templarity_v0_2_invocation_status>
validate_request_shape(const templarity_v0_2_render_request &request) noexcept {
  if (request.struct_size < sizeof(request))
    return TEMPLARITY_V0_2_INVOKE_STRUCT_TOO_SMALL;
  if (request.struct_size > sizeof(request) || request.abi_version != TEMPLARITY_V0_2_ABI_VERSION)
    return TEMPLARITY_V0_2_INVOKE_UNSUPPORTED_ABI_VERSION;
  if (request.reserved_zero != 0 || request.reserved_zero_2 != 0 || request.reserved_zero_3 != 0 ||
      !zeroes(request.reserved_zero_4))
    return TEMPLARITY_V0_2_INVOKE_RESERVED_NONZERO;
  const bool enum_valid = (request.template_kind == TEMPLARITY_V0_2_TEMPLATE_SINGLE ||
                           request.template_kind == TEMPLARITY_V0_2_TEMPLATE_BUNDLE) &&
                          request.add_generation_prompt >= TEMPLARITY_V0_2_NULLABLE_BOOL_ABSENT &&
                          request.add_generation_prompt <= TEMPLARITY_V0_2_NULLABLE_BOOL_TRUE &&
                          request.continuation >= TEMPLARITY_V0_2_CONTINUATION_ABSENT &&
                          request.continuation <= TEMPLARITY_V0_2_CONTINUATION_FIELD &&
                          request.track_generation >= TEMPLARITY_V0_2_OPTIONAL_BOOL_ABSENT &&
                          request.track_generation <= TEMPLARITY_V0_2_OPTIONAL_BOOL_TRUE &&
                          (request.add_special_tokens == TEMPLARITY_V0_2_FALSE ||
                           request.add_special_tokens == TEMPLARITY_V0_2_TRUE) &&
                          request.fallback_policy >= TEMPLARITY_V0_2_NATIVE_ONLY &&
                          request.fallback_policy <= TEMPLARITY_V0_2_COMPARE_WITH_PYTHON;
  if (!enum_valid)
    return TEMPLARITY_V0_2_INVOKE_UNKNOWN_ENUM;
  if (!valid_shape(request.operation_id) || !valid_shape(request.template_source) ||
      !valid_shape(request.selected_template_name) || !valid_shape(request.context_json) ||
      !valid_shape(request.continuation_field_name) || !valid_shape(request.tokenizer_identity))
    return TEMPLARITY_V0_2_INVOKE_INVALID_BYTE_VIEW;
  if (!valid_shape(request.template_members))
    return TEMPLARITY_V0_2_INVOKE_INVALID_ARRAY_VIEW;
  for (std::size_t index = 0; index < request.template_members.count; ++index) {
    if (!valid_shape(request.template_members.data[index].name) ||
        !valid_shape(request.template_members.data[index].source))
      return TEMPLARITY_V0_2_INVOKE_INVALID_BYTE_VIEW;
  }
  return std::nullopt;
}

std::optional<FailureValue> validate_text(std::string_view value, bool nonempty,
                                          std::size_t maximum,
                                          templarity_v0_2_logical_detail limit_detail,
                                          const std::optional<std::string> &operation_id) {
  if (nonempty && value.empty())
    return logical(TEMPLARITY_V0_2_CATEGORY_INVALID_REQUEST,
                   TEMPLARITY_V0_2_DETAIL_SEMANTIC_VIOLATION, operation_id);
  if (value.find('\0') != std::string_view::npos)
    return logical(TEMPLARITY_V0_2_CATEGORY_INVALID_REQUEST, TEMPLARITY_V0_2_DETAIL_EMBEDDED_NUL,
                   operation_id);
  if (value.size() > maximum)
    return logical(TEMPLARITY_V0_2_CATEGORY_RESOURCE_LIMIT, limit_detail, operation_id);
  if (!valid_utf8(value))
    return logical(TEMPLARITY_V0_2_CATEGORY_INVALID_REQUEST, TEMPLARITY_V0_2_DETAIL_INVALID_UTF8,
                   operation_id);
  return std::nullopt;
}

std::optional<FailureValue> copy_logical_request(const templarity_v0_2_render_request &request,
                                                 const std::optional<std::string> &operation_id,
                                                 RequestValue &output) {
  output.operation_id.assign(bytes(request.operation_id));
  output.generation_prompt = request.add_generation_prompt;
  output.continuation = request.continuation;
  output.track_generation = request.track_generation;
  output.add_special_tokens = request.add_special_tokens;
  output.policy = request.fallback_policy;
  output.timeout_ms = request.operation_timeout_ms;
  output.context_json = bytes(request.context_json);

  auto failure = validate_text(bytes(request.tokenizer_identity), true, 512,
                               TEMPLARITY_V0_2_DETAIL_TOKENIZER_IDENTITY, operation_id);
  if (failure)
    return failure;
  output.tokenizer_identity.assign(bytes(request.tokenizer_identity));

  const auto continuation_name = bytes(request.continuation_field_name);
  if (request.continuation == TEMPLARITY_V0_2_CONTINUATION_FIELD) {
    failure = validate_text(continuation_name, true, 1024,
                            TEMPLARITY_V0_2_DETAIL_CONTINUATION_FIELD_NAME, operation_id);
    if (failure)
      return failure;
    output.continuation_field.assign(continuation_name);
  } else if (!continuation_name.empty()) {
    return logical(TEMPLARITY_V0_2_CATEGORY_INVALID_REQUEST,
                   TEMPLARITY_V0_2_DETAIL_SEMANTIC_VIOLATION, operation_id);
  }

  const auto single_source = bytes(request.template_source);
  const auto selected_name = bytes(request.selected_template_name);
  output.selected.kind = request.template_kind;
  if (request.template_kind == TEMPLARITY_V0_2_TEMPLATE_SINGLE) {
    if (request.template_members.count != 0 || !selected_name.empty())
      return logical(TEMPLARITY_V0_2_CATEGORY_TEMPLATE_SELECTION,
                     TEMPLARITY_V0_2_DETAIL_INVALID_BUNDLE, operation_id);
    failure = validate_text(single_source, false, 524288, TEMPLARITY_V0_2_DETAIL_TEMPLATE_SOURCE,
                            operation_id);
    if (failure)
      return failure;
    output.selected.source.assign(single_source);
    return std::nullopt;
  }

  if (!single_source.empty() || request.template_members.count == 0 || selected_name.empty())
    return logical(TEMPLARITY_V0_2_CATEGORY_TEMPLATE_SELECTION,
                   TEMPLARITY_V0_2_DETAIL_INVALID_BUNDLE, operation_id);
  if (request.template_members.count > 64)
    return logical(TEMPLARITY_V0_2_CATEGORY_RESOURCE_LIMIT, TEMPLARITY_V0_2_DETAIL_TEMPLATE_MEMBERS,
                   operation_id);
  failure = validate_text(selected_name, true, 256, TEMPLARITY_V0_2_DETAIL_TEMPLATE_MEMBER_NAME,
                          operation_id);
  if (failure)
    return failure;
  output.selected.name = std::string(selected_name);
  std::set<std::string> names;
  std::uint64_t total = 0;
  for (std::size_t index = 0; index < request.template_members.count; ++index) {
    const auto name = bytes(request.template_members.data[index].name);
    const auto source = bytes(request.template_members.data[index].source);
    failure =
        validate_text(name, true, 256, TEMPLARITY_V0_2_DETAIL_TEMPLATE_MEMBER_NAME, operation_id);
    if (failure)
      return failure;
    failure =
        validate_text(source, false, 524288, TEMPLARITY_V0_2_DETAIL_TEMPLATE_SOURCE, operation_id);
    if (failure)
      return failure;
    if (!names.emplace(name).second)
      return logical(TEMPLARITY_V0_2_CATEGORY_TEMPLATE_SELECTION,
                     TEMPLARITY_V0_2_DETAIL_DUPLICATE_TEMPLATE_NAME, operation_id);
    if (total > std::numeric_limits<std::uint64_t>::max() - source.size())
      return logical(TEMPLARITY_V0_2_CATEGORY_RESOURCE_LIMIT,
                     TEMPLARITY_V0_2_DETAIL_CHECKED_OVERFLOW, operation_id);
    total += source.size();
    if (total > 2097152)
      return logical(TEMPLARITY_V0_2_CATEGORY_RESOURCE_LIMIT,
                     TEMPLARITY_V0_2_DETAIL_TEMPLATE_SOURCES_TOTAL, operation_id);
    output.selected.members.emplace_back(name, source);
    if (name == selected_name)
      output.selected.source.assign(source);
  }
  if (output.selected.source.empty()) {
    const auto found =
        std::find_if(output.selected.members.begin(), output.selected.members.end(),
                     [&selected_name](const auto &item) { return item.first == selected_name; });
    if (found == output.selected.members.end())
      return logical(TEMPLARITY_V0_2_CATEGORY_TEMPLATE_SELECTION,
                     TEMPLARITY_V0_2_DETAIL_SELECTED_MEMBER_MISSING, operation_id);
  }
  return std::nullopt;
}

#if !defined(_WIN32)
void close_fd(int &descriptor) noexcept {
  if (descriptor < 0)
    return;
  while (::close(descriptor) < 0 && errno == EINTR) {
  }
  descriptor = -1;
}

bool pipe_cloexec(int descriptors[2]) noexcept {
#if defined(__linux__)
  return ::pipe2(descriptors, O_CLOEXEC) == 0;
#else
  if (::pipe(descriptors) != 0)
    return false;
  if (::fcntl(descriptors[0], F_SETFD, FD_CLOEXEC) == 0 &&
      ::fcntl(descriptors[1], F_SETFD, FD_CLOEXEC) == 0)
    return true;
  close_fd(descriptors[0]);
  close_fd(descriptors[1]);
  return false;
#endif
}

bool set_nonblocking(int descriptor) noexcept {
  const int flags = ::fcntl(descriptor, F_GETFL);
  return flags >= 0 && ::fcntl(descriptor, F_SETFL, flags | O_NONBLOCK) == 0;
}

int remaining_ms(Clock::time_point deadline) noexcept {
  const auto now = Clock::now();
  if (now >= deadline)
    return 0;
  const auto value = std::chrono::ceil<std::chrono::milliseconds>(deadline - now);
  return static_cast<int>(std::min<std::int64_t>(value.count(), 20));
}

enum class IoResult { kOk, kDeadline, kCancelled, kBroken };

void drain_stderr(int descriptor, std::size_t &retained) noexcept {
  if (descriptor < 0)
    return;
  std::array<char, 4096> buffer{};
  std::size_t budget = 16384;
  while (budget != 0) {
    const ssize_t count = ::read(descriptor, buffer.data(), std::min(buffer.size(), budget));
    if (count <= 0)
      return;
    const auto amount = static_cast<std::size_t>(count);
    retained = std::min<std::size_t>(65536, retained + amount);
    budget -= amount;
  }
}

IoResult wait_io(int descriptor, short events, int error_descriptor, std::size_t &stderr_retained,
                 Clock::time_point deadline, const std::shared_ptr<Operation> &operation) noexcept {
  for (;;) {
    if (operation && operation->cancelled.load(std::memory_order_acquire))
      return IoResult::kCancelled;
    const int wait = remaining_ms(deadline);
    if (wait == 0)
      return IoResult::kDeadline;
    pollfd descriptors[2]{{descriptor, events, 0}, {error_descriptor, POLLIN, 0}};
    const int result = ::poll(descriptors, error_descriptor >= 0 ? 2U : 1U, wait);
    if (result < 0 && errno == EINTR)
      continue;
    if (result < 0)
      return IoResult::kBroken;
    if (result == 0)
      continue;
    if (error_descriptor >= 0 && (descriptors[1].revents & POLLIN) != 0)
      drain_stderr(error_descriptor, stderr_retained);
    if ((descriptors[0].revents & events) != 0)
      return IoResult::kOk;
    if ((descriptors[0].revents & (POLLERR | POLLHUP | POLLNVAL)) != 0)
      return IoResult::kBroken;
  }
}

IoResult transfer_write(int descriptor, int error_descriptor, std::size_t &stderr_retained,
                        const void *data, std::size_t size, Clock::time_point deadline,
                        const std::shared_ptr<Operation> &operation) noexcept {
  const auto *source = static_cast<const unsigned char *>(data);
  std::size_t offset = 0;
  while (offset != size) {
    const auto ready =
        wait_io(descriptor, POLLOUT, error_descriptor, stderr_retained, deadline, operation);
    if (ready != IoResult::kOk)
      return ready;
    sigset_t blocked{};
    sigset_t prior{};
    sigset_t pending{};
    ::sigemptyset(&blocked);
    ::sigaddset(&blocked, SIGPIPE);
    const bool changed = ::pthread_sigmask(SIG_BLOCK, &blocked, &prior) == 0;
    (void)::sigpending(&pending);
    const bool pending_before = ::sigismember(&pending, SIGPIPE) == 1;
    const ssize_t count = ::write(descriptor, source + offset, size - offset);
    const int write_error = errno;
    if (count < 0 && write_error == EPIPE && changed && !pending_before) {
      timespec immediate{};
      while (::sigtimedwait(&blocked, nullptr, &immediate) < 0 && errno == EINTR) {
      }
    }
    if (changed)
      (void)::pthread_sigmask(SIG_SETMASK, &prior, nullptr);
    if (count < 0 && (write_error == EINTR || write_error == EAGAIN))
      continue;
    if (count <= 0)
      return IoResult::kBroken;
    offset += static_cast<std::size_t>(count);
  }
  return IoResult::kOk;
}

IoResult transfer_read(int descriptor, int error_descriptor, std::size_t &stderr_retained,
                       void *data, std::size_t size, Clock::time_point deadline,
                       const std::shared_ptr<Operation> &operation) noexcept {
  auto *target = static_cast<unsigned char *>(data);
  std::size_t offset = 0;
  while (offset != size) {
    const auto ready =
        wait_io(descriptor, POLLIN, error_descriptor, stderr_retained, deadline, operation);
    if (ready != IoResult::kOk)
      return ready;
    const ssize_t count = ::read(descriptor, target + offset, size - offset);
    if (count < 0 && (errno == EINTR || errno == EAGAIN))
      continue;
    if (count <= 0)
      return IoResult::kBroken;
    offset += static_cast<std::size_t>(count);
  }
  return IoResult::kOk;
}
#endif

#if !defined(_WIN32)
bool discard_worker(templarity_v0_2_renderer &renderer) noexcept {
  pid_t pid = -1;
  {
    std::lock_guard<std::mutex> lock(renderer.worker_control);
    pid = renderer.worker.pid;
    close_fd(renderer.worker.input);
    close_fd(renderer.worker.output);
    close_fd(renderer.worker.error);
    renderer.worker.ready = false;
  }
  if (pid <= 0)
    return true;
  if (::kill(pid, SIGKILL) != 0 && errno != ESRCH) {
  }
  const auto deadline = Clock::now() + kCleanupTimeout;
  bool reaped = false;
  for (;;) {
    const pid_t result = ::waitpid(pid, nullptr, WNOHANG);
    if (result == pid || (result < 0 && errno == ECHILD)) {
      reaped = true;
      break;
    }
    if (result < 0 && errno != EINTR)
      break;
    if (Clock::now() >= deadline)
      break;
    (void)::poll(nullptr, 0, 10);
  }
  std::lock_guard<std::mutex> lock(renderer.worker_control);
  if (renderer.worker.pid == pid && reaped)
    renderer.worker.pid = -1;
  return reaped;
}

bool observe_worker_exit(templarity_v0_2_renderer &renderer) noexcept {
  pid_t pid = -1;
  {
    std::lock_guard<std::mutex> lock(renderer.worker_control);
    pid = renderer.worker.pid;
  }
  if (pid <= 0)
    return false;
  pid_t observed = -1;
  do {
    observed = ::waitpid(pid, nullptr, WNOHANG);
  } while (observed < 0 && errno == EINTR);
  if (observed == 0 || (observed < 0 && errno != ECHILD))
    return false;
  std::lock_guard<std::mutex> lock(renderer.worker_control);
  if (renderer.worker.pid == pid) {
    close_fd(renderer.worker.input);
    close_fd(renderer.worker.output);
    close_fd(renderer.worker.error);
    renderer.worker.pid = -1;
    renderer.worker.ready = false;
  }
  return true;
}

IoResult send_frame(templarity_v0_2_renderer &renderer, std::string_view payload,
                    Clock::time_point deadline, const std::shared_ptr<Operation> &operation,
                    std::size_t &stderr_retained) noexcept {
  if (payload.size() > kFrameMaximum || payload.size() > UINT32_MAX)
    return IoResult::kBroken;
  const std::uint32_t size = static_cast<std::uint32_t>(payload.size());
  const std::array<unsigned char, 4> prefix{
      static_cast<unsigned char>(size), static_cast<unsigned char>(size >> 8U),
      static_cast<unsigned char>(size >> 16U), static_cast<unsigned char>(size >> 24U)};
  int input = -1;
  int error = -1;
  {
    std::lock_guard<std::mutex> lock(renderer.worker_control);
    input = renderer.worker.input;
    error = renderer.worker.error;
  }
  auto status = transfer_write(input, error, stderr_retained, prefix.data(), prefix.size(),
                               deadline, operation);
  if (status == IoResult::kOk)
    status = transfer_write(input, error, stderr_retained, payload.data(), payload.size(), deadline,
                            operation);
  return status;
}

IoResult receive_frame(templarity_v0_2_renderer &renderer, std::string &payload,
                       Clock::time_point deadline, const std::shared_ptr<Operation> &operation,
                       std::size_t &stderr_retained) {
  int output = -1;
  int error = -1;
  {
    std::lock_guard<std::mutex> lock(renderer.worker_control);
    output = renderer.worker.output;
    error = renderer.worker.error;
  }
  std::array<unsigned char, 4> prefix{};
  auto status = transfer_read(output, error, stderr_retained, prefix.data(), prefix.size(),
                              deadline, operation);
  if (status != IoResult::kOk)
    return status;
  const std::uint32_t size = static_cast<std::uint32_t>(prefix[0]) |
                             (static_cast<std::uint32_t>(prefix[1]) << 8U) |
                             (static_cast<std::uint32_t>(prefix[2]) << 16U) |
                             (static_cast<std::uint32_t>(prefix[3]) << 24U);
  if (size > kFrameMaximum)
    return IoResult::kBroken;
  try {
    worker_exception_checkpoint(2);
    payload.resize(size);
  } catch (...) {
    discard_worker(renderer);
    throw;
  }
  return transfer_read(output, error, stderr_retained, payload.data(), payload.size(), deadline,
                       operation);
}

IoResult start_worker(templarity_v0_2_renderer &renderer, Clock::time_point deadline,
                      const std::shared_ptr<Operation> &operation) {
  if (renderer.managed_root.empty() || renderer.managed_root.front() != '/')
    return IoResult::kBroken;
  {
    std::lock_guard<std::mutex> lock(renderer.worker_control);
    if (renderer.worker.pid > 0)
      return IoResult::kBroken;
    if (renderer.worker.generation == std::numeric_limits<std::uint64_t>::max())
      return IoResult::kBroken;
  }
  int to_child[2]{-1, -1};
  int from_child[2]{-1, -1};
  int from_error[2]{-1, -1};
  int exec_status[2]{-1, -1};
  if (!pipe_cloexec(to_child) || !pipe_cloexec(from_child) || !pipe_cloexec(from_error) ||
      !pipe_cloexec(exec_status)) {
    close_fd(to_child[0]);
    close_fd(to_child[1]);
    close_fd(from_child[0]);
    close_fd(from_child[1]);
    close_fd(from_error[0]);
    close_fd(from_error[1]);
    close_fd(exec_status[0]);
    close_fd(exec_status[1]);
    return IoResult::kBroken;
  }
  std::string interpreter = renderer.managed_root;
  if (!interpreter.empty() && interpreter.back() != '/')
    interpreter.push_back('/');
  interpreter += "bin/python";
  const pid_t pid = ::fork();
  if (pid == 0) {
    (void)::dup2(to_child[0], STDIN_FILENO);
    (void)::dup2(from_child[1], STDOUT_FILENO);
    (void)::dup2(from_error[1], STDERR_FILENO);
    close_fd(to_child[0]);
    close_fd(to_child[1]);
    close_fd(from_child[0]);
    close_fd(from_child[1]);
    close_fd(from_error[0]);
    close_fd(from_error[1]);
    close_fd(exec_status[0]);
    ::execl(interpreter.c_str(), interpreter.c_str(), "-I", "-m", "templarity_worker",
            static_cast<char *>(nullptr));
    const int child_error = errno;
    (void)::write(exec_status[1], &child_error, sizeof(child_error));
    _exit(127);
  }
  close_fd(to_child[0]);
  close_fd(from_child[1]);
  close_fd(from_error[1]);
  close_fd(exec_status[1]);
  if (pid < 0) {
    close_fd(to_child[1]);
    close_fd(from_child[0]);
    close_fd(from_error[0]);
    close_fd(exec_status[0]);
    return IoResult::kBroken;
  }
  {
    std::lock_guard<std::mutex> lock(renderer.worker_control);
    ++renderer.worker.generation;
    renderer.worker.request_id = 0;
    renderer.worker.pid = pid;
    renderer.worker.input = to_child[1];
    renderer.worker.output = from_child[0];
    renderer.worker.error = from_error[0];
    renderer.worker.ready = false;
  }
  struct WorkerGenerationGuard {
    templarity_v0_2_renderer &renderer;
    bool active = true;
    ~WorkerGenerationGuard() {
      if (active)
        (void)discard_worker(renderer);
    }
  } generation_guard{renderer};
  if (!set_nonblocking(to_child[1]) || !set_nonblocking(from_child[0]) ||
      !set_nonblocking(from_error[0])) {
    close_fd(exec_status[0]);
    return IoResult::kBroken;
  }
  for (;;) {
    if (operation && operation->cancelled.load(std::memory_order_acquire)) {
      close_fd(exec_status[0]);
      return IoResult::kCancelled;
    }
    const int wait = remaining_ms(deadline);
    if (wait == 0) {
      close_fd(exec_status[0]);
      return IoResult::kDeadline;
    }
    pollfd descriptor{exec_status[0], POLLIN | POLLHUP, 0};
    const int observed = ::poll(&descriptor, 1, wait);
    if (observed < 0 && errno == EINTR)
      continue;
    if (observed < 0) {
      close_fd(exec_status[0]);
      return IoResult::kBroken;
    }
    if (observed == 0)
      continue;
    int child_error = 0;
    const ssize_t count = ::read(exec_status[0], &child_error, sizeof(child_error));
    close_fd(exec_status[0]);
    if (count > 0) {
      return IoResult::kBroken;
    }
    break;
  }
  worker_exception_checkpoint(1);
  static std::atomic<std::uint64_t> nonce_counter{0};
  const auto seed = std::to_string(static_cast<long long>(pid)) + ":" +
                    std::to_string(++nonce_counter) + ":" +
                    std::to_string(Clock::now().time_since_epoch().count());
  const std::string identity = templarity::core::sha256_identity(seed);
  const std::string nonce = identity.substr(7, 32);
  std::ostringstream hello;
  hello << "{\"message\":\"hello\",\"protocol\":";
  escape_json(hello, kProtocol);
  hello << ",\"nonce\":\"" << nonce << "\"}";
  std::size_t stderr_retained = 0;
  auto status = send_frame(renderer, hello.str(), deadline, operation, stderr_retained);
  std::string payload;
  if (status == IoResult::kOk)
    status = receive_frame(renderer, payload, deadline, operation, stderr_retained);
  if (status != IoResult::kOk) {
    return status;
  }
  templarity::core::json::Value response;
  if (!templarity::core::json::parse(payload, {8, 32, false, false}, response).ok() ||
      !exact_keys(response,
                  {"message", "protocol", "nonce", "worker_implementation", "self_test"}) ||
      !json_text(response.find("message"), "hello") ||
      !json_text(response.find("protocol"), kProtocol) ||
      !json_text(response.find("nonce"), nonce) ||
      !json_text(response.find("worker_implementation"), "templarity-worker-v0.2-jinja") ||
      !json_text(response.find("self_test"),
                 "5ea8ddd371ff8f43215d5243da3b087bd4380c48d12e0f78ec170cd01f23d1f4")) {
    return IoResult::kBroken;
  }
  {
    std::lock_guard<std::mutex> lock(renderer.worker_control);
    renderer.worker.ready = true;
  }
  generation_guard.active = false;
  return IoResult::kOk;
}
#endif
std::optional<templarity_v0_2_logical_category> category_value(std::string_view name) {
  static constexpr std::pair<std::string_view, templarity_v0_2_logical_category> values[] = {
      {"InvalidRequest", TEMPLARITY_V0_2_CATEGORY_INVALID_REQUEST},
      {"TemplateSelection", TEMPLARITY_V0_2_CATEGORY_TEMPLATE_SELECTION},
      {"ResourceLimit", TEMPLARITY_V0_2_CATEGORY_RESOURCE_LIMIT},
      {"UnsupportedEnvironment", TEMPLARITY_V0_2_CATEGORY_UNSUPPORTED_ENVIRONMENT},
      {"TemplateSyntax", TEMPLARITY_V0_2_CATEGORY_TEMPLATE_SYNTAX},
      {"UndefinedUse", TEMPLARITY_V0_2_CATEGORY_UNDEFINED_USE},
      {"TemplateControlled", TEMPLARITY_V0_2_CATEGORY_TEMPLATE_CONTROLLED},
      {"TemplateEvaluation", TEMPLARITY_V0_2_CATEGORY_TEMPLATE_EVALUATION},
      {"ContinuationFailure", TEMPLARITY_V0_2_CATEGORY_CONTINUATION_FAILURE},
      {"DeadlineExpired", TEMPLARITY_V0_2_CATEGORY_DEADLINE_EXPIRED},
      {"Cancelled", TEMPLARITY_V0_2_CATEGORY_CANCELLED},
      {"NativeIneligible", TEMPLARITY_V0_2_CATEGORY_NATIVE_INELIGIBLE},
      {"FallbackDisabled", TEMPLARITY_V0_2_CATEGORY_FALLBACK_DISABLED},
      {"FallbackUnavailable", TEMPLARITY_V0_2_CATEGORY_FALLBACK_UNAVAILABLE},
      {"ComparisonMismatch", TEMPLARITY_V0_2_CATEGORY_COMPARISON_MISMATCH},
      {"InternalInvariant", TEMPLARITY_V0_2_CATEGORY_INTERNAL_INVARIANT},
  };
  const auto found = std::find_if(std::begin(values), std::end(values),
                                  [name](const auto &item) { return item.first == name; });
  return found == std::end(values) ? std::nullopt : std::optional(found->second);
}

std::optional<templarity_v0_2_logical_detail> detail_value(std::string_view name) {
#define D(logical_name, symbol)                                                                    \
  std::pair<std::string_view, templarity_v0_2_logical_detail> { logical_name, symbol }
  static constexpr std::pair<std::string_view, templarity_v0_2_logical_detail> values[] = {
      D("InvalidUtf8", TEMPLARITY_V0_2_DETAIL_INVALID_UTF8),
      D("BomNotPermitted", TEMPLARITY_V0_2_DETAIL_BOM_NOT_PERMITTED),
      D("EmbeddedNul", TEMPLARITY_V0_2_DETAIL_EMBEDDED_NUL),
      D("JsonSyntax", TEMPLARITY_V0_2_DETAIL_JSON_SYNTAX),
      D("DuplicateMember", TEMPLARITY_V0_2_DETAIL_DUPLICATE_MEMBER),
      D("InvalidNumber", TEMPLARITY_V0_2_DETAIL_INVALID_NUMBER),
      D("SchemaViolation", TEMPLARITY_V0_2_DETAIL_SCHEMA_VIOLATION),
      D("SemanticViolation", TEMPLARITY_V0_2_DETAIL_SEMANTIC_VIOLATION),
      D("InvalidBundle", TEMPLARITY_V0_2_DETAIL_INVALID_BUNDLE),
      D("DuplicateTemplateName", TEMPLARITY_V0_2_DETAIL_DUPLICATE_TEMPLATE_NAME),
      D("SelectedMemberMissing", TEMPLARITY_V0_2_DETAIL_SELECTED_MEMBER_MISSING),
      D("CheckedOverflow", TEMPLARITY_V0_2_DETAIL_CHECKED_OVERFLOW),
      D("RawContextJson", TEMPLARITY_V0_2_DETAIL_RAW_CONTEXT_JSON),
      D("JsonDepth", TEMPLARITY_V0_2_DETAIL_JSON_DEPTH),
      D("JsonNodes", TEMPLARITY_V0_2_DETAIL_JSON_NODES),
      D("ObjectMembers", TEMPLARITY_V0_2_DETAIL_OBJECT_MEMBERS),
      D("ObjectMembersTotal", TEMPLARITY_V0_2_DETAIL_OBJECT_MEMBERS_TOTAL),
      D("ArrayItems", TEMPLARITY_V0_2_DETAIL_ARRAY_ITEMS),
      D("ArrayItemsTotal", TEMPLARITY_V0_2_DETAIL_ARRAY_ITEMS_TOTAL),
      D("ObjectKey", TEMPLARITY_V0_2_DETAIL_OBJECT_KEY),
      D("StringValue", TEMPLARITY_V0_2_DETAIL_STRING_VALUE),
      D("NumberToken", TEMPLARITY_V0_2_DETAIL_NUMBER_TOKEN),
      D("OperationId", TEMPLARITY_V0_2_DETAIL_OPERATION_ID),
      D("TokenizerIdentity", TEMPLARITY_V0_2_DETAIL_TOKENIZER_IDENTITY),
      D("ContinuationFieldName", TEMPLARITY_V0_2_DETAIL_CONTINUATION_FIELD_NAME),
      D("TemplateSource", TEMPLARITY_V0_2_DETAIL_TEMPLATE_SOURCE),
      D("TemplateMemberName", TEMPLARITY_V0_2_DETAIL_TEMPLATE_MEMBER_NAME),
      D("TemplateMembers", TEMPLARITY_V0_2_DETAIL_TEMPLATE_MEMBERS),
      D("TemplateSourcesTotal", TEMPLARITY_V0_2_DETAIL_TEMPLATE_SOURCES_TOTAL),
      D("TemplateAstNodes", TEMPLARITY_V0_2_DETAIL_TEMPLATE_AST_NODES),
      D("IncludeInheritanceDepth", TEMPLARITY_V0_2_DETAIL_INCLUDE_INHERITANCE_DEPTH),
      D("IncludeCycle", TEMPLARITY_V0_2_DETAIL_INCLUDE_CYCLE),
      D("LoopIterations", TEMPLARITY_V0_2_DETAIL_LOOP_ITERATIONS),
      D("RangeItems", TEMPLARITY_V0_2_DETAIL_RANGE_ITEMS),
      D("MacroTemplateRecursion", TEMPLARITY_V0_2_DETAIL_MACRO_TEMPLATE_RECURSION),
      D("GenerationRegions", TEMPLARITY_V0_2_DETAIL_GENERATION_REGIONS),
      D("RenderedUtf8", TEMPLARITY_V0_2_DETAIL_RENDERED_UTF8),
      D("DiagnosticUtf8", TEMPLARITY_V0_2_DETAIL_DIAGNOSTIC_UTF8),
      D("OperationTimeoutMaximum", TEMPLARITY_V0_2_DETAIL_OPERATION_TIMEOUT_MAXIMUM),
      D("UnsupportedGlobal", TEMPLARITY_V0_2_DETAIL_UNSUPPORTED_GLOBAL),
      D("UnsupportedFilter", TEMPLARITY_V0_2_DETAIL_UNSUPPORTED_FILTER),
      D("UnsupportedTest", TEMPLARITY_V0_2_DETAIL_UNSUPPORTED_TEST),
      D("UnsupportedExtension", TEMPLARITY_V0_2_DETAIL_UNSUPPORTED_EXTENSION),
      D("RandomUnavailable", TEMPLARITY_V0_2_DETAIL_RANDOM_UNAVAILABLE),
      D("LipsumUnavailable", TEMPLARITY_V0_2_DETAIL_LIPSUM_UNAVAILABLE),
      D("TimeHelperUnavailable", TEMPLARITY_V0_2_DETAIL_TIME_HELPER_UNAVAILABLE),
      D("UnsafeAccess", TEMPLARITY_V0_2_DETAIL_UNSAFE_ACCESS),
      D("InvalidSyntax", TEMPLARITY_V0_2_DETAIL_INVALID_SYNTAX),
      D("UndefinedOperation", TEMPLARITY_V0_2_DETAIL_UNDEFINED_OPERATION),
      D("RaisedByTemplate", TEMPLARITY_V0_2_DETAIL_RAISED_BY_TEMPLATE),
      D("InvalidOperation", TEMPLARITY_V0_2_DETAIL_INVALID_OPERATION),
      D("ConflictWithGenerationPrompt", TEMPLARITY_V0_2_DETAIL_CONFLICT_WITH_GENERATION_PROMPT),
      D("ConflictWithGenerationTracking", TEMPLARITY_V0_2_DETAIL_CONFLICT_WITH_GENERATION_TRACKING),
      D("FinalMessageMissing", TEMPLARITY_V0_2_DETAIL_FINAL_MESSAGE_MISSING),
      D("SelectedFieldMissing", TEMPLARITY_V0_2_DETAIL_SELECTED_FIELD_MISSING),
      D("SelectedFieldNotReferenced", TEMPLARITY_V0_2_DETAIL_SELECTED_FIELD_NOT_REFERENCED),
      D("StructuredTextMissing", TEMPLARITY_V0_2_DETAIL_STRUCTURED_TEXT_MISSING),
      D("FinalValueNotRendered", TEMPLARITY_V0_2_DETAIL_FINAL_VALUE_NOT_RENDERED),
      D("AlreadyExpired", TEMPLARITY_V0_2_DETAIL_ALREADY_EXPIRED),
      D("ExpiredDuringOperation", TEMPLARITY_V0_2_DETAIL_EXPIRED_DURING_OPERATION),
      D("ExactBoundary", TEMPLARITY_V0_2_DETAIL_EXACT_BOUNDARY),
      D("HostCancellation", TEMPLARITY_V0_2_DETAIL_HOST_CANCELLATION),
      D("ExactTemplateNotEligible", TEMPLARITY_V0_2_DETAIL_EXACT_TEMPLATE_NOT_ELIGIBLE),
      D("DisabledByPolicy", TEMPLARITY_V0_2_DETAIL_DISABLED_BY_POLICY),
      D("QualifiedFallbackUnavailable", TEMPLARITY_V0_2_DETAIL_QUALIFIED_FALLBACK_UNAVAILABLE),
      D("SuccessMismatch", TEMPLARITY_V0_2_DETAIL_SUCCESS_MISMATCH),
      D("ErrorMismatch", TEMPLARITY_V0_2_DETAIL_ERROR_MISMATCH),
      D("SuccessErrorMismatch", TEMPLARITY_V0_2_DETAIL_SUCCESS_ERROR_MISMATCH),
      D("InvariantViolation", TEMPLARITY_V0_2_DETAIL_INVARIANT_VIOLATION),
  };
#undef D
  const auto found = std::find_if(std::begin(values), std::end(values),
                                  [name](const auto &item) { return item.first == name; });
  return found == std::end(values) ? std::nullopt : std::optional(found->second);
}

std::string worker_request_json(const RequestValue &request, std::uint64_t request_id,
                                std::uint64_t remaining) {
  std::ostringstream output;
  output << "{\"message\":\"render\",\"protocol\":";
  escape_json(output, kProtocol);
  output << ",\"request_id\":" << request_id << ",\"request\":{";
  output << "\"operation_id\":";
  escape_json(output, request.operation_id);
  output << ",\"template\":{";
  if (request.selected.kind == TEMPLARITY_V0_2_TEMPLATE_SINGLE) {
    output << "\"kind\":\"single\",\"source\":";
    escape_json(output, request.selected.source);
  } else {
    output << "\"kind\":\"bundle\",\"members\":[";
    for (std::size_t index = 0; index < request.selected.members.size(); ++index) {
      if (index != 0)
        output << ',';
      output << "{\"name\":";
      escape_json(output, request.selected.members[index].first);
      output << ",\"source\":";
      escape_json(output, request.selected.members[index].second);
      output << '}';
    }
    output << "],\"selected\":";
    escape_json(output, *request.selected.name);
  }
  output << "},\"chat_options\":{";
  bool option = false;
  auto separator = [&]() {
    if (option)
      output << ',';
    option = true;
  };
  if (request.generation_prompt != TEMPLARITY_V0_2_NULLABLE_BOOL_ABSENT) {
    separator();
    output << "\"add_generation_prompt\":";
    if (request.generation_prompt == TEMPLARITY_V0_2_NULLABLE_BOOL_NULL)
      output << "null";
    else
      output << (request.generation_prompt == TEMPLARITY_V0_2_NULLABLE_BOOL_TRUE ? "true"
                                                                                 : "false");
  }
  if (request.continuation != TEMPLARITY_V0_2_CONTINUATION_ABSENT) {
    separator();
    output << "\"continue_final_message\":";
    if (request.continuation == TEMPLARITY_V0_2_CONTINUATION_NULL)
      output << "null";
    else if (request.continuation == TEMPLARITY_V0_2_CONTINUATION_FIELD)
      escape_json(output, request.continuation_field);
    else
      output << (request.continuation == TEMPLARITY_V0_2_CONTINUATION_TRUE ? "true" : "false");
  }
  if (request.track_generation != TEMPLARITY_V0_2_OPTIONAL_BOOL_ABSENT) {
    separator();
    output << "\"track_generation\":"
           << (request.track_generation == TEMPLARITY_V0_2_OPTIONAL_BOOL_TRUE ? "true" : "false");
  }
  output << "},\"tokenization\":{\"tokenizer_identity\":";
  escape_json(output, request.tokenizer_identity);
  output << ",\"add_special_tokens\":"
         << (request.add_special_tokens == TEMPLARITY_V0_2_TRUE ? "true" : "false")
         << "},\"fallback_policy\":\"AllowPython\",\"operation_timeout_ms\":" << request.timeout_ms
         << "},\"context_json\":";
  escape_json(output, request.context_json);
  output << ",\"remaining_timeout_ms\":" << remaining << '}';
  return output.str();
}

bool category_detail_pair(templarity_v0_2_logical_category category,
                          templarity_v0_2_logical_detail detail) noexcept {
  switch (category) {
  case TEMPLARITY_V0_2_CATEGORY_INVALID_REQUEST:
    return detail >= 0x1001 && detail <= 0x1008;
  case TEMPLARITY_V0_2_CATEGORY_TEMPLATE_SELECTION:
    return detail >= 0x1101 && detail <= 0x1103;
  case TEMPLARITY_V0_2_CATEGORY_RESOURCE_LIMIT:
    return detail >= 0x1201 && detail <= 0x121c;
  case TEMPLARITY_V0_2_CATEGORY_UNSUPPORTED_ENVIRONMENT:
    return detail >= 0x1301 && detail <= 0x1308;
  case TEMPLARITY_V0_2_CATEGORY_TEMPLATE_SYNTAX:
    return detail == 0x1401;
  case TEMPLARITY_V0_2_CATEGORY_UNDEFINED_USE:
    return detail == 0x1501;
  case TEMPLARITY_V0_2_CATEGORY_TEMPLATE_CONTROLLED:
    return detail == 0x1601;
  case TEMPLARITY_V0_2_CATEGORY_TEMPLATE_EVALUATION:
    return detail == 0x1701;
  case TEMPLARITY_V0_2_CATEGORY_CONTINUATION_FAILURE:
    return detail >= 0x1801 && detail <= 0x1807;
  case TEMPLARITY_V0_2_CATEGORY_DEADLINE_EXPIRED:
    return detail >= 0x1901 && detail <= 0x1903;
  case TEMPLARITY_V0_2_CATEGORY_CANCELLED:
    return detail == 0x1a01;
  case TEMPLARITY_V0_2_CATEGORY_NATIVE_INELIGIBLE:
    return detail == 0x1b01;
  case TEMPLARITY_V0_2_CATEGORY_FALLBACK_DISABLED:
    return detail == 0x1c01;
  case TEMPLARITY_V0_2_CATEGORY_FALLBACK_UNAVAILABLE:
    return detail == 0x1d01;
  case TEMPLARITY_V0_2_CATEGORY_COMPARISON_MISMATCH:
    return detail >= 0x1e01 && detail <= 0x1e03;
  case TEMPLARITY_V0_2_CATEGORY_INTERNAL_INVARIANT:
    return detail == 0x1f01;
  default:
    return false;
  }
}

bool utf8_boundaries(std::string_view rendered,
                     const std::vector<templarity_v0_2_generation_span> &spans) {
  std::set<std::uint64_t> boundaries{0, static_cast<std::uint64_t>(rendered.size())};
  for (std::size_t index = 0; index < rendered.size();) {
    const auto byte = static_cast<unsigned char>(rendered[index]);
    std::size_t width = 1;
    if ((byte & 0xe0U) == 0xc0U)
      width = 2;
    else if ((byte & 0xf0U) == 0xe0U)
      width = 3;
    else if ((byte & 0xf8U) == 0xf0U)
      width = 4;
    index += width;
    boundaries.insert(static_cast<std::uint64_t>(index));
  }
  std::uint64_t prior = 0;
  for (const auto &span : spans) {
    if (span.start_byte > span.end_byte || span.start_byte < prior ||
        boundaries.count(span.start_byte) == 0 || boundaries.count(span.end_byte) == 0)
      return false;
    prior = span.end_byte;
  }
  return true;
}

struct RenderOutcome {
  std::string rendered;
  std::vector<templarity_v0_2_generation_span> spans;
  std::optional<FailureValue> failure;
};

bool parse_worker_response(std::string_view payload, std::uint64_t request_id,
                           std::string_view operation_id, RenderOutcome &outcome) {
  templarity::core::json::Value root;
  if (!templarity::core::json::parse(payload, {64, 100000, true, false}, root).ok())
    return false;
  std::uint64_t observed_id = 0;
  if (!json_text(root.find("protocol"), kProtocol) ||
      !json_uint(root.find("request_id"), observed_id) || observed_id != request_id ||
      !json_text(root.find("operation_id"), operation_id))
    return false;
  if (json_text(root.find("message"), "failure")) {
    if (!exact_keys(root, {"message", "protocol", "request_id", "operation_id", "category",
                           "detail", "diagnostic"}))
      return false;
    const auto *category_text = root.find("category");
    const auto *detail_text = root.find("detail");
    const auto *diagnostic = root.find("diagnostic");
    if (category_text == nullptr || category_text->type != templarity::core::json::Type::kString ||
        detail_text == nullptr || detail_text->type != templarity::core::json::Type::kString ||
        diagnostic == nullptr ||
        (diagnostic->type != templarity::core::json::Type::kNull &&
         diagnostic->type != templarity::core::json::Type::kString))
      return false;
    if (diagnostic->type == templarity::core::json::Type::kString &&
        (diagnostic->string.size() > 4096 || !valid_utf8(diagnostic->string)))
      return false;
    const auto category = category_value(category_text->string);
    const auto detail = detail_value(detail_text->string);
    if (!category || !detail || !category_detail_pair(*category, *detail))
      return false;
    outcome.failure = logical(*category, *detail, std::string(operation_id));
    return true;
  }
  if (!json_text(root.find("message"), "success") ||
      !exact_keys(root, {"message", "protocol", "request_id", "operation_id", "rendered_utf8",
                         "generation_spans"}))
    return false;
  const auto *rendered = root.find("rendered_utf8");
  const auto *spans = root.find("generation_spans");
  if (rendered == nullptr || rendered->type != templarity::core::json::Type::kString ||
      rendered->string.size() > 8388608 || !valid_utf8(rendered->string, false) ||
      spans == nullptr || spans->type != templarity::core::json::Type::kArray ||
      spans->array.size() > 8192)
    return false;
  outcome.rendered = rendered->string;
  for (const auto &item : spans->array) {
    if (!exact_keys(item, {"start_byte", "end_byte"}))
      return false;
    std::uint64_t start = 0;
    std::uint64_t end = 0;
    if (!json_uint(item.find("start_byte"), start) || !json_uint(item.find("end_byte"), end))
      return false;
    outcome.spans.push_back({start, end});
  }
  if (!utf8_boundaries(outcome.rendered, outcome.spans))
    return false;
  return true;
}

std::optional<FailureValue> compare(const RenderOutcome &native, const RenderOutcome &python,
                                    const std::optional<std::string> &operation_id) {
  if (python.failure &&
      python.failure->category == TEMPLARITY_V0_2_CATEGORY_FALLBACK_UNAVAILABLE)
    return python.failure;
  const auto mismatch = [&operation_id](templarity_v0_2_logical_detail detail) {
    return logical(TEMPLARITY_V0_2_CATEGORY_COMPARISON_MISMATCH, detail, operation_id);
  };
  if (native.failure.has_value() != python.failure.has_value())
    return mismatch(TEMPLARITY_V0_2_DETAIL_SUCCESS_ERROR_MISMATCH);
  if (native.failure)
    return native.failure->category == python.failure->category &&
                   native.failure->detail == python.failure->detail
               ? *native.failure
               : mismatch(TEMPLARITY_V0_2_DETAIL_ERROR_MISMATCH);
  // Selection and tokenization metadata come from the same request; hashes
  // are derived from the exact bytes, not independently returned by either arm.
  const bool spans_equal = std::equal(
      native.spans.begin(), native.spans.end(), python.spans.begin(), python.spans.end(),
      [](const auto &a, const auto &b) {
        return a.start_byte == b.start_byte && a.end_byte == b.end_byte;
      });
  if (native.rendered != python.rendered || !spans_equal)
    return mismatch(TEMPLARITY_V0_2_DETAIL_SUCCESS_MISMATCH);
  return std::nullopt;
}

std::uint64_t total_remaining_ms(Clock::time_point deadline) noexcept {
  const auto now = Clock::now();
  if (now >= deadline)
    return 0;
  const auto remaining = std::chrono::ceil<std::chrono::milliseconds>(deadline - now);
  return static_cast<std::uint64_t>(
      std::min<std::int64_t>(remaining.count(), static_cast<std::int64_t>(600000)));
}

std::optional<FailureValue> io_failure(IoResult status, std::string_view operation_id) {
  if (status == IoResult::kCancelled)
    return logical(TEMPLARITY_V0_2_CATEGORY_CANCELLED, TEMPLARITY_V0_2_DETAIL_HOST_CANCELLATION,
                   std::string(operation_id));
  if (status == IoResult::kDeadline)
    return logical(TEMPLARITY_V0_2_CATEGORY_DEADLINE_EXPIRED,
                   TEMPLARITY_V0_2_DETAIL_EXPIRED_DURING_OPERATION, std::string(operation_id));
  return logical(TEMPLARITY_V0_2_CATEGORY_FALLBACK_UNAVAILABLE,
                 TEMPLARITY_V0_2_DETAIL_QUALIFIED_FALLBACK_UNAVAILABLE, std::string(operation_id));
}

RenderOutcome run_worker(templarity_v0_2_renderer &renderer, const RequestValue &request,
                         Clock::time_point deadline, const std::shared_ptr<Operation> &operation,
                         std::unique_lock<std::mutex> &serial) {
  RenderOutcome outcome;
#if defined(_WIN32)
  (void)serial;
  outcome.failure =
      logical(TEMPLARITY_V0_2_CATEGORY_FALLBACK_UNAVAILABLE,
              TEMPLARITY_V0_2_DETAIL_QUALIFIED_FALLBACK_UNAVAILABLE, request.operation_id);
  return outcome;
#else
  serial = std::unique_lock<std::mutex>(renderer.worker_serial);
  if (operation->cancelled.load(std::memory_order_acquire)) {
    outcome.failure = logical(TEMPLARITY_V0_2_CATEGORY_CANCELLED,
                              TEMPLARITY_V0_2_DETAIL_HOST_CANCELLATION, request.operation_id);
    return outcome;
  }
  if (Clock::now() >= deadline) {
    outcome.failure =
        logical(TEMPLARITY_V0_2_CATEGORY_DEADLINE_EXPIRED,
                TEMPLARITY_V0_2_DETAIL_EXPIRED_DURING_OPERATION, request.operation_id);
    return outcome;
  }
  {
    std::lock_guard<std::mutex> lock(renderer.worker_control);
    renderer.worker_operation = operation;
  }
  (void)observe_worker_exit(renderer);
  bool ready = false;
  {
    std::lock_guard<std::mutex> lock(renderer.worker_control);
    ready = renderer.worker.ready;
  }
  if (!ready) {
    const auto started = start_worker(renderer, deadline, operation);
    if (started != IoResult::kOk) {
      outcome.failure = io_failure(started, request.operation_id);
      return outcome;
    }
  }
  std::uint64_t request_id = 0;
  {
    std::lock_guard<std::mutex> lock(renderer.worker_control);
    if (renderer.worker.request_id == std::numeric_limits<std::uint64_t>::max()) {
      outcome.failure = logical(TEMPLARITY_V0_2_CATEGORY_INTERNAL_INVARIANT,
                                TEMPLARITY_V0_2_DETAIL_INVARIANT_VIOLATION, request.operation_id);
      return outcome;
    }
    request_id = ++renderer.worker.request_id;
  }
  const auto remaining = total_remaining_ms(deadline);
  if (remaining == 0) {
    discard_worker(renderer);
    outcome.failure =
        logical(TEMPLARITY_V0_2_CATEGORY_DEADLINE_EXPIRED,
                TEMPLARITY_V0_2_DETAIL_EXPIRED_DURING_OPERATION, request.operation_id);
    return outcome;
  }
  const std::string payload = worker_request_json(request, request_id, remaining);
  std::size_t stderr_retained = 0;
  auto status = send_frame(renderer, payload, deadline, operation, stderr_retained);
  std::string response;
  if (status == IoResult::kOk)
    status = receive_frame(renderer, response, deadline, operation, stderr_retained);
  if (status != IoResult::kOk) {
    discard_worker(renderer);
    outcome.failure = io_failure(status, request.operation_id);
    return outcome;
  }
  if (operation->cancelled.load(std::memory_order_acquire)) {
    discard_worker(renderer);
    outcome.failure = logical(TEMPLARITY_V0_2_CATEGORY_CANCELLED,
                              TEMPLARITY_V0_2_DETAIL_HOST_CANCELLATION, request.operation_id);
    return outcome;
  }
  if (Clock::now() >= deadline) {
    discard_worker(renderer);
    outcome.failure =
        logical(TEMPLARITY_V0_2_CATEGORY_DEADLINE_EXPIRED,
                TEMPLARITY_V0_2_DETAIL_EXPIRED_DURING_OPERATION, request.operation_id);
    return outcome;
  }
  if (!parse_worker_response(response, request_id, request.operation_id, outcome)) {
    discard_worker(renderer);
    outcome.failure =
        logical(TEMPLARITY_V0_2_CATEGORY_FALLBACK_UNAVAILABLE,
                TEMPLARITY_V0_2_DETAIL_QUALIFIED_FALLBACK_UNAVAILABLE, request.operation_id);
  } else {
    (void)observe_worker_exit(renderer);
    backend_publication_checkpoint();
  }
  return outcome;
#endif
}

#if !defined(_WIN32)
bool shutdown_worker(templarity_v0_2_renderer &renderer) noexcept {
  try {
    std::unique_lock<std::mutex> serial(renderer.worker_serial);
    bool ready = false;
    pid_t pid = -1;
    {
      std::lock_guard<std::mutex> lock(renderer.worker_control);
      ready = renderer.worker.ready;
      pid = renderer.worker.pid;
    }
    if (pid <= 0)
      return true;
    const auto deadline = Clock::now() + kCleanupTimeout;
    bool graceful = false;
    if (ready) {
      std::ostringstream request;
      request << "{\"message\":\"shutdown\",\"protocol\":";
      escape_json(request, kProtocol);
      request << '}';
      std::size_t stderr_retained = 0;
      auto status = send_frame(renderer, request.str(), deadline, {}, stderr_retained);
      std::string response;
      if (status == IoResult::kOk)
        status = receive_frame(renderer, response, deadline, {}, stderr_retained);
      if (status == IoResult::kOk) {
        templarity::core::json::Value root;
        graceful = templarity::core::json::parse(response, {4, 8, false, false}, root).ok() &&
                   exact_keys(root, {"message", "protocol"}) &&
                   json_text(root.find("message"), "shutdown") &&
                   json_text(root.find("protocol"), kProtocol);
      }
    }
    if (graceful) {
      {
        std::lock_guard<std::mutex> lock(renderer.worker_control);
        close_fd(renderer.worker.input);
        close_fd(renderer.worker.output);
        close_fd(renderer.worker.error);
        renderer.worker.ready = false;
      }
      for (;;) {
        int child_status = 0;
        const pid_t observed = ::waitpid(pid, &child_status, WNOHANG);
        if (observed == pid) {
          std::lock_guard<std::mutex> lock(renderer.worker_control);
          renderer.worker.pid = -1;
          return WIFEXITED(child_status) && WEXITSTATUS(child_status) == 0;
        }
        if (observed < 0 && errno != EINTR)
          break;
        if (Clock::now() >= deadline)
          break;
        (void)::poll(nullptr, 0, 10);
      }
    }
    discard_worker(renderer);
    return false;
  } catch (...) {
    (void)discard_worker(renderer);
    return false;
  }
}
#endif

} // namespace
namespace {

class OperationRegistration {
public:
  OperationRegistration(templarity_v0_2_renderer &renderer,
                        const std::shared_ptr<Operation> &operation)
      : renderer_(renderer), operation_(operation) {
    if (!operation_)
      return;
    std::lock_guard<std::mutex> lock(renderer_.lifecycle_mutex);
    if (renderer_.operations.count(operation_->id) != 0) {
      status_ = TEMPLARITY_V0_2_INVOKE_OPERATION_ID_IN_USE;
      return;
    }
    renderer_.operations.emplace(operation_->id, operation_);
    registered_ = true;
  }

  ~OperationRegistration() {
    if (registered_)
      std::terminate();
  }

  templarity_v0_2_invocation_status status() const noexcept { return status_; }

  enum class Completion { kOrdinary, kCancelled, kDeadlineExact, kDeadlineAfter };

  Completion complete(const std::optional<Clock::time_point> &deadline) noexcept {
    const auto deadline_completion = [&deadline]() noexcept {
      if (!deadline)
        return Completion::kOrdinary;
      switch (deadline_relation(completion_observation(*deadline), *deadline)) {
      case DeadlineRelation::kBefore:
        return Completion::kOrdinary;
      case DeadlineRelation::kExact:
        return Completion::kDeadlineExact;
      case DeadlineRelation::kAfter:
        return Completion::kDeadlineAfter;
      }
      std::terminate();
    };
    if (!registered_)
      return deadline_completion();
    Completion outcome = Completion::kOrdinary;
    bool discard_nonordinary_worker = false;
    {
      std::lock_guard<std::mutex> lifecycle_lock(renderer_.lifecycle_mutex);
      if (operation_->cancelled.load(std::memory_order_acquire))
        outcome = Completion::kCancelled;
      else
        outcome = deadline_completion();
#if !defined(_WIN32)
      {
        std::lock_guard<std::mutex> worker_lock(renderer_.worker_control);
        const auto active = renderer_.worker_operation.lock();
        if (active == operation_) {
          renderer_.worker_operation.reset();
          discard_nonordinary_worker = outcome != Completion::kOrdinary;
        }
      }
#endif
      renderer_.operations.erase(operation_->id);
      registered_ = false;
    }
#if !defined(_WIN32)
    if (discard_nonordinary_worker)
      (void)discard_worker(renderer_);
#endif
    return outcome;
  }

private:
  templarity_v0_2_renderer &renderer_;
  std::shared_ptr<Operation> operation_;
  bool registered_ = false;
  templarity_v0_2_invocation_status status_ = TEMPLARITY_V0_2_INVOKE_OK;
};

templarity_v0_2_logical_detail
deadline_detail(OperationRegistration::Completion completion) noexcept {
  switch (completion) {
  case OperationRegistration::Completion::kDeadlineExact:
    return TEMPLARITY_V0_2_DETAIL_EXACT_BOUNDARY;
  case OperationRegistration::Completion::kDeadlineAfter:
    return TEMPLARITY_V0_2_DETAIL_EXPIRED_DURING_OPERATION;
  default:
    std::terminate();
  }
}

templarity_v0_2_invocation_status
publish_failure(FailureValue value, std::unique_ptr<templarity_v0_2_logical_failure> reserved,
                OperationRegistration &registration,
                templarity_v0_2_logical_failure **out_failure,
                const std::optional<Clock::time_point> &deadline = std::nullopt) noexcept {
  reserved->value.category = value.category;
  reserved->value.detail = value.detail;
  reserved->value.diagnostic = std::move(value.diagnostic);
  const auto completion = registration.complete(deadline);
  if (completion == OperationRegistration::Completion::kCancelled) {
    reserved->value.category = TEMPLARITY_V0_2_CATEGORY_CANCELLED;
    reserved->value.detail = TEMPLARITY_V0_2_DETAIL_HOST_CANCELLATION;
    reserved->value.diagnostic.reset();
  } else if (completion != OperationRegistration::Completion::kOrdinary) {
    reserved->value.category = TEMPLARITY_V0_2_CATEGORY_DEADLINE_EXPIRED;
    reserved->value.detail = deadline_detail(completion);
    reserved->value.diagnostic.reset();
  }
  *out_failure = reserved.release();
  return TEMPLARITY_V0_2_INVOKE_LOGICAL_FAILURE;
}

templarity_v0_2_invocation_status publish_invocation_failure(
    templarity_v0_2_invocation_status status,
    std::unique_ptr<templarity_v0_2_logical_failure> reserved,
    OperationRegistration &registration, templarity_v0_2_logical_failure **out_failure,
    const std::optional<Clock::time_point> &deadline = std::nullopt) noexcept {
  const auto completion = registration.complete(deadline);
  if (completion == OperationRegistration::Completion::kOrdinary)
    return status;
  reserved->value.category = completion == OperationRegistration::Completion::kCancelled
                                 ? TEMPLARITY_V0_2_CATEGORY_CANCELLED
                                 : TEMPLARITY_V0_2_CATEGORY_DEADLINE_EXPIRED;
  reserved->value.detail = completion == OperationRegistration::Completion::kCancelled
                               ? TEMPLARITY_V0_2_DETAIL_HOST_CANCELLATION
                               : deadline_detail(completion);
  reserved->value.diagnostic.reset();
  *out_failure = reserved.release();
  return TEMPLARITY_V0_2_INVOKE_LOGICAL_FAILURE;
}

templarity_v0_2_invocation_status
publish_result(std::unique_ptr<templarity_v0_2_result> result,
               std::unique_ptr<templarity_v0_2_logical_failure> reserved,
               OperationRegistration &registration, templarity_v0_2_result **out_result,
               templarity_v0_2_logical_failure **out_failure, Clock::time_point deadline) noexcept {
  const auto completion = registration.complete(deadline);
  if (completion != OperationRegistration::Completion::kOrdinary) {
    reserved->value.category = completion == OperationRegistration::Completion::kCancelled
                                   ? TEMPLARITY_V0_2_CATEGORY_CANCELLED
                                   : TEMPLARITY_V0_2_CATEGORY_DEADLINE_EXPIRED;
    reserved->value.detail = completion == OperationRegistration::Completion::kCancelled
                                 ? TEMPLARITY_V0_2_DETAIL_HOST_CANCELLATION
                                 : deadline_detail(completion);
    reserved->value.diagnostic.reset();
    *out_failure = reserved.release();
    return TEMPLARITY_V0_2_INVOKE_LOGICAL_FAILURE;
  }
  *out_result = result.release();
  return TEMPLARITY_V0_2_INVOKE_OK;
}

template <typename Info> templarity_v0_2_invocation_status prepare_info(Info *info) noexcept {
  if (info == nullptr)
    return TEMPLARITY_V0_2_INVOKE_NULL_POINTER;
  if (info->struct_size < sizeof(Info))
    return TEMPLARITY_V0_2_INVOKE_STRUCT_TOO_SMALL;
  if (info->struct_size > sizeof(Info) || info->abi_version != TEMPLARITY_V0_2_ABI_VERSION)
    return TEMPLARITY_V0_2_INVOKE_UNSUPPORTED_ABI_VERSION;
  if (info->reserved_zero != 0)
    return TEMPLARITY_V0_2_INVOKE_RESERVED_NONZERO;
  std::memset(info, 0, sizeof(Info));
  return TEMPLARITY_V0_2_INVOKE_OK;
}

} // namespace

extern "C" {

#if defined(TEMPLARITY_V0_2_TESTING)
void templarity_v0_2_test_arm_allocation_failure() {
  std::lock_guard<std::mutex> lock(allocation_fault.mutex);
  allocation_fault.armed = true;
  allocation_fault.reached = false;
  allocation_fault.released = false;
}

void templarity_v0_2_test_wait_for_allocation_failure() {
  std::unique_lock<std::mutex> lock(allocation_fault.mutex);
  allocation_fault.condition.wait(lock, [] { return allocation_fault.reached; });
}

void templarity_v0_2_test_release_allocation_failure() {
  std::lock_guard<std::mutex> lock(allocation_fault.mutex);
  allocation_fault.released = true;
  allocation_fault.condition.notify_all();
}

void templarity_v0_2_test_arm_completion_clock_relation(int relation) {
  completion_clock_relation.store(relation, std::memory_order_release);
}

void templarity_v0_2_test_arm_worker_exception(int point) {
  worker_exception_fault.store(point, std::memory_order_release);
}

void templarity_v0_2_test_arm_blocking_worker_exception(int point) {
  {
    std::lock_guard<std::mutex> lock(worker_exception_barrier.mutex);
    worker_exception_barrier.armed = true;
    worker_exception_barrier.reached = false;
    worker_exception_barrier.released = false;
  }
  worker_exception_fault.store(point, std::memory_order_release);
}

void templarity_v0_2_test_wait_for_worker_exception() {
  std::unique_lock<std::mutex> lock(worker_exception_barrier.mutex);
  worker_exception_barrier.condition.wait(
      lock, [] { return worker_exception_barrier.reached; });
}

void templarity_v0_2_test_release_worker_exception() {
  std::lock_guard<std::mutex> lock(worker_exception_barrier.mutex);
  worker_exception_barrier.released = true;
  worker_exception_barrier.condition.notify_all();
}

void templarity_v0_2_test_arm_close_join() {
  std::lock_guard<std::mutex> lock(close_join_barrier.mutex);
  close_join_barrier.armed = true;
  close_join_barrier.reached = false;
}

void templarity_v0_2_test_wait_for_close_join() {
  std::unique_lock<std::mutex> lock(close_join_barrier.mutex);
  close_join_barrier.condition.wait(lock, [] { return close_join_barrier.reached; });
}

void templarity_v0_2_test_arm_worker_publication_barrier() {
  std::lock_guard<std::mutex> lock(worker_publication_barrier.mutex);
  worker_publication_barrier.armed = true;
  worker_publication_barrier.reached = false;
  worker_publication_barrier.released = false;
}

void templarity_v0_2_test_wait_for_worker_publication_barrier() {
  std::unique_lock<std::mutex> lock(worker_publication_barrier.mutex);
  worker_publication_barrier.condition.wait(lock, [] { return worker_publication_barrier.reached; });
}

void templarity_v0_2_test_release_worker_publication_barrier() {
  std::lock_guard<std::mutex> lock(worker_publication_barrier.mutex);
  worker_publication_barrier.released = true;
  worker_publication_barrier.condition.notify_all();
}

std::uint64_t templarity_v0_2_test_worker_generation(templarity_v0_2_renderer *renderer) {
  std::lock_guard<std::mutex> lock(renderer->worker_control);
  return renderer->worker.generation;
}

std::uint64_t templarity_v0_2_test_worker_request_id(templarity_v0_2_renderer *renderer) {
  std::lock_guard<std::mutex> lock(renderer->worker_control);
  return renderer->worker.request_id;
}

std::int64_t templarity_v0_2_test_worker_pid(templarity_v0_2_renderer *renderer) {
  std::lock_guard<std::mutex> lock(renderer->worker_control);
#if defined(_WIN32)
  return -1;
#else
  return static_cast<std::int64_t>(renderer->worker.pid);
#endif
}
#endif

templarity_v0_2_invocation_status TEMPLARITY_V0_2_CALL templarity_v0_2_renderer_create(
    const templarity_v0_2_renderer_config *config, templarity_v0_2_renderer **out_renderer) {
  if (out_renderer == nullptr)
    return TEMPLARITY_V0_2_INVOKE_NULL_POINTER;
  *out_renderer = nullptr;
  if (config == nullptr)
    return TEMPLARITY_V0_2_INVOKE_NULL_POINTER;
  if (config->struct_size < sizeof(*config))
    return TEMPLARITY_V0_2_INVOKE_STRUCT_TOO_SMALL;
  if (config->struct_size > sizeof(*config) || config->abi_version != TEMPLARITY_V0_2_ABI_VERSION)
    return TEMPLARITY_V0_2_INVOKE_UNSUPPORTED_ABI_VERSION;
  if (config->reserved_zero != 0 || !zeroes(config->reserved_zero_2) ||
      config->managed_fallback_root.reserved_zero != 0)
    return TEMPLARITY_V0_2_INVOKE_RESERVED_NONZERO;
  if (config->managed_fallback_root.state != TEMPLARITY_V0_2_VIEW_ABSENT &&
      config->managed_fallback_root.state != TEMPLARITY_V0_2_VIEW_PRESENT)
    return TEMPLARITY_V0_2_INVOKE_UNKNOWN_ENUM;
  if (!valid_shape(config->managed_fallback_root.value))
    return TEMPLARITY_V0_2_INVOKE_INVALID_BYTE_VIEW;
  const auto root = bytes(config->managed_fallback_root.value);
  const bool present = config->managed_fallback_root.state == TEMPLARITY_V0_2_VIEW_PRESENT;
  if ((!present && !root.empty()) ||
      (present && (root.empty() || root.size() > TEMPLARITY_V0_2_MANAGED_FALLBACK_ROOT_MAX ||
                   !valid_utf8(root))))
    return TEMPLARITY_V0_2_INVOKE_INVALID_CONFIGURATION;
  auto *renderer = new (std::nothrow) templarity_v0_2_renderer{};
  if (renderer == nullptr)
    return TEMPLARITY_V0_2_INVOKE_OUT_OF_MEMORY;
  try {
    renderer->root_present = present;
    if (present)
      renderer->managed_root.assign(root);
  } catch (const std::bad_alloc &) {
    delete renderer;
    return TEMPLARITY_V0_2_INVOKE_OUT_OF_MEMORY;
  }
  *out_renderer = renderer;
  return TEMPLARITY_V0_2_INVOKE_OK;
}

templarity_v0_2_invocation_status TEMPLARITY_V0_2_CALL templarity_v0_2_renderer_render(
    templarity_v0_2_renderer *renderer, const templarity_v0_2_render_request *request,
    templarity_v0_2_result **out_result, templarity_v0_2_logical_failure **out_failure) {
  const auto entry = Clock::now();
  if (out_result != nullptr)
    *out_result = nullptr;
  if (out_failure != nullptr)
    *out_failure = nullptr;
  if (out_result == nullptr || out_failure == nullptr)
    return TEMPLARITY_V0_2_INVOKE_NULL_POINTER;
  if (reinterpret_cast<void *>(out_result) == reinterpret_cast<void *>(out_failure))
    return TEMPLARITY_V0_2_INVOKE_INVALID_OUTPUT_LOCATIONS;
  if (renderer == nullptr || request == nullptr)
    return TEMPLARITY_V0_2_INVOKE_NULL_POINTER;
  const auto shape = validate_request_shape(*request);
  if (shape)
    return *shape;
  Admission admission(renderer);
  if (admission.status() != TEMPLARITY_V0_2_INVOKE_OK)
    return admission.status();

  std::shared_ptr<Operation> operation;
  try {
    const auto submitted_id = bytes(request->operation_id);
    const auto id_failure = classify_operation_id(submitted_id);
    const std::optional<std::string> valid_id =
        id_failure ? std::nullopt : std::optional<std::string>(submitted_id);
    operation = valid_id ? std::make_shared<Operation>(*valid_id) : nullptr;
    auto reserved_failure = std::unique_ptr<templarity_v0_2_logical_failure>(
        new (std::nothrow) templarity_v0_2_logical_failure{});
    if (!reserved_failure)
      return TEMPLARITY_V0_2_INVOKE_OUT_OF_MEMORY;
    if (valid_id) {
      reserved_failure->value.operation_id_state = TEMPLARITY_V0_2_FAILURE_OPERATION_ID_AVAILABLE;
      reserved_failure->value.operation_id = *valid_id;
    }
    OperationRegistration registration(*renderer, operation);
    if (registration.status() != TEMPLARITY_V0_2_INVOKE_OK) {
      return registration.status();
    }
    std::optional<Clock::time_point> operation_deadline;
    try {
      if (request->operation_timeout_ms > 600000)
        return publish_failure(logical(TEMPLARITY_V0_2_CATEGORY_RESOURCE_LIMIT,
                                       TEMPLARITY_V0_2_DETAIL_OPERATION_TIMEOUT_MAXIMUM, valid_id),
                               std::move(reserved_failure), registration, out_failure);
      operation_deadline = entry + std::chrono::milliseconds(request->operation_timeout_ms);
      if (request->operation_timeout_ms == 0)
        return publish_failure(logical(TEMPLARITY_V0_2_CATEGORY_DEADLINE_EXPIRED,
                                       TEMPLARITY_V0_2_DETAIL_ALREADY_EXPIRED, valid_id),
                               std::move(reserved_failure), registration, out_failure);
      allocation_fault_checkpoint();
      ContextState context;
      if (auto failure = validate_context(bytes(request->context_json), valid_id, context))
        return publish_failure(std::move(*failure), std::move(reserved_failure), registration,
                               out_failure, operation_deadline);
      if (id_failure)
        return publish_failure(*id_failure, std::move(reserved_failure), registration, out_failure,
                               operation_deadline);
      if (operation->cancelled.load(std::memory_order_acquire))
        return publish_failure(logical(TEMPLARITY_V0_2_CATEGORY_CANCELLED,
                                       TEMPLARITY_V0_2_DETAIL_HOST_CANCELLATION, valid_id),
                               std::move(reserved_failure), registration, out_failure,
                               operation_deadline);
      if (Clock::now() >= *operation_deadline)
        return publish_failure(logical(TEMPLARITY_V0_2_CATEGORY_DEADLINE_EXPIRED,
                                       TEMPLARITY_V0_2_DETAIL_EXPIRED_DURING_OPERATION, valid_id),
                               std::move(reserved_failure), registration, out_failure,
                               operation_deadline);

      RequestValue copied;
      if (auto failure = copy_logical_request(*request, valid_id, copied))
        return publish_failure(std::move(*failure), std::move(reserved_failure), registration,
                               out_failure, operation_deadline);
      if (auto failure = validate_projected_context(context, valid_id))
        return publish_failure(std::move(*failure), std::move(reserved_failure), registration,
                               out_failure, operation_deadline);
      const auto &source = copied.selected.source;
      const templarity::native::Input native_input{
          context.root, copied.generation_prompt == TEMPLARITY_V0_2_NULLABLE_BOOL_TRUE,
          copied.continuation == TEMPLARITY_V0_2_CONTINUATION_TRUE ||
              copied.continuation == TEMPLARITY_V0_2_CONTINUATION_FIELD,
          copied.continuation_field, copied.track_generation == TEMPLARITY_V0_2_OPTIONAL_BOOL_TRUE};
      const templarity::native::Stop stop{operation->cancelled, *operation_deadline};
      std::optional<templarity_v0_2_sha256> source_digest;
      std::optional<templarity::native::Gemma4> native;
      if (copied.selected.kind == TEMPLARITY_V0_2_TEMPLATE_SINGLE &&
          templarity::native::gemma4_candidate_size(source.size())) {
        source_digest = digest(source);
        native = templarity::native::gemma4_identity(source.size(), *source_digest);
        if (native) {
          try {
            if (!templarity::native::gemma4_eligible(native_input, stop))
              native.reset();
          } catch (const templarity::native::Error &error) {
            return publish_failure(logical(error.category, error.detail, valid_id),
                                   std::move(reserved_failure), registration, out_failure,
                                   operation_deadline);
          }
        }
      }
      const bool compare_backends = copied.policy == TEMPLARITY_V0_2_COMPARE_WITH_PYTHON;
      if (!native && copied.policy == TEMPLARITY_V0_2_NATIVE_ONLY)
        return publish_failure(logical(TEMPLARITY_V0_2_CATEGORY_FALLBACK_DISABLED,
                                       TEMPLARITY_V0_2_DETAIL_DISABLED_BY_POLICY, valid_id),
                               std::move(reserved_failure), registration, out_failure,
                               operation_deadline);
      if (!native && compare_backends)
        return publish_failure(logical(TEMPLARITY_V0_2_CATEGORY_NATIVE_INELIGIBLE,
                                       TEMPLARITY_V0_2_DETAIL_EXACT_TEMPLATE_NOT_ELIGIBLE,
                                       valid_id),
                               std::move(reserved_failure), registration, out_failure,
                               operation_deadline);
      if ((!native || compare_backends) && !renderer->root_present)
        return publish_failure(logical(TEMPLARITY_V0_2_CATEGORY_FALLBACK_UNAVAILABLE,
                                       TEMPLARITY_V0_2_DETAIL_QUALIFIED_FALLBACK_UNAVAILABLE,
                                       valid_id),
                               std::move(reserved_failure), registration, out_failure,
                               operation_deadline);

      std::unique_lock<std::mutex> worker_serial;
      RenderOutcome outcome;
      auto backend = TEMPLARITY_V0_2_BACKEND_PYTHON_FALLBACK;
      if (native) {
        auto rendered = templarity::native::render_gemma4(*native, native_input, stop);
        outcome.rendered = std::move(rendered.rendered);
        outcome.spans = std::move(rendered.spans);
        if (rendered.error)
          outcome.failure = logical(rendered.error->category, rendered.error->detail, valid_id);
        backend = TEMPLARITY_V0_2_BACKEND_NATIVE;
        backend_publication_checkpoint();
        if (compare_backends) {
          auto python = run_worker(*renderer, copied, *operation_deadline, operation, worker_serial);
          outcome.failure = compare(outcome, python, valid_id);
          backend = TEMPLARITY_V0_2_BACKEND_COMPARED_NATIVE_AND_PYTHON;
        }
      } else {
        outcome = run_worker(*renderer, copied, *operation_deadline, operation, worker_serial);
      }
      if (outcome.failure)
        return publish_failure(std::move(*outcome.failure), std::move(reserved_failure),
                               registration, out_failure, operation_deadline);
      auto result =
          std::unique_ptr<templarity_v0_2_result>(new (std::nothrow) templarity_v0_2_result{});
      if (!result) {
        return publish_invocation_failure(TEMPLARITY_V0_2_INVOKE_OUT_OF_MEMORY,
                                          std::move(reserved_failure), registration, out_failure,
                                          operation_deadline);
      }
      try {
        result->operation_id = copied.operation_id;
        result->rendered_utf8 = std::move(outcome.rendered);
        result->backend = backend;
        result->template_kind = copied.selected.kind;
        result->selected_name = copied.selected.name;
        result->selected_digest = source_digest ? *source_digest : digest(source);
        result->spans = std::move(outcome.spans);
        result->tokenizer_identity = copied.tokenizer_identity;
        result->add_special_tokens = copied.add_special_tokens;
        result->rendered_digest = digest(result->rendered_utf8);
        reserved_failure->value.operation_id = copied.operation_id;
      } catch (const std::bad_alloc &) {
        return publish_invocation_failure(TEMPLARITY_V0_2_INVOKE_OUT_OF_MEMORY,
                                          std::move(reserved_failure), registration, out_failure,
                                          operation_deadline);
      }
      return publish_result(std::move(result), std::move(reserved_failure), registration,
                            out_result, out_failure, *operation_deadline);
    } catch (const std::bad_alloc &) {
      return publish_invocation_failure(TEMPLARITY_V0_2_INVOKE_OUT_OF_MEMORY,
                                        std::move(reserved_failure), registration, out_failure,
                                        operation_deadline);
    } catch (...) {
      return publish_invocation_failure(TEMPLARITY_V0_2_INVOKE_INTERNAL_FAILURE,
                                        std::move(reserved_failure), registration, out_failure,
                                        operation_deadline);
    }
  } catch (const std::bad_alloc &) {
    return TEMPLARITY_V0_2_INVOKE_OUT_OF_MEMORY;
  } catch (...) {
    return TEMPLARITY_V0_2_INVOKE_INTERNAL_FAILURE;
  }
}

templarity_v0_2_invocation_status TEMPLARITY_V0_2_CALL templarity_v0_2_renderer_cancel(
    templarity_v0_2_renderer *renderer, templarity_v0_2_byte_view operation_id) {
  if (renderer == nullptr)
    return TEMPLARITY_V0_2_INVOKE_NULL_POINTER;
  if (!valid_shape(operation_id))
    return TEMPLARITY_V0_2_INVOKE_INVALID_BYTE_VIEW;
  if (operation_id.size == 0 || operation_id.size > 256)
    return TEMPLARITY_V0_2_INVOKE_OPERATION_NOT_FOUND;
  std::shared_ptr<Operation> operation;
  try {
    std::lock_guard<std::mutex> lock(renderer->lifecycle_mutex);
    if (renderer->state == RendererState::kClosed)
      return TEMPLARITY_V0_2_INVOKE_RENDERER_CLOSED;
    const auto found = renderer->operations.find(std::string(bytes(operation_id)));
    if (found == renderer->operations.end())
      return TEMPLARITY_V0_2_INVOKE_OPERATION_NOT_FOUND;
    operation = found->second;
    operation->cancelled.store(true, std::memory_order_release);
  } catch (const std::bad_alloc &) {
    return TEMPLARITY_V0_2_INVOKE_OPERATION_NOT_FOUND;
  }
#if !defined(_WIN32)
  {
    std::lock_guard<std::mutex> lock(renderer->worker_control);
    const auto active = renderer->worker_operation.lock();
    if (active == operation && renderer->worker.pid > 0)
      (void)::kill(renderer->worker.pid, SIGKILL);
  }
#endif
  return TEMPLARITY_V0_2_INVOKE_OK;
}

templarity_v0_2_invocation_status TEMPLARITY_V0_2_CALL
templarity_v0_2_renderer_close(templarity_v0_2_renderer *renderer) {
  if (renderer == nullptr)
    return TEMPLARITY_V0_2_INVOKE_NULL_POINTER;
  {
    std::unique_lock<std::mutex> lock(renderer->lifecycle_mutex);
    if (renderer->state == RendererState::kClosed)
      return TEMPLARITY_V0_2_INVOKE_OK;
    if (renderer->state == RendererState::kClosing) {
      close_join_checkpoint();
      renderer->lifecycle_cv.wait(lock, [&] { return renderer->state == RendererState::kClosed; });
      return renderer->close_status;
    }
    renderer->state = RendererState::kClosing;
    renderer->lifecycle_cv.wait(lock, [&] { return renderer->active_calls == 0; });
  }
  bool cleaned = true;
#if !defined(_WIN32)
  cleaned = shutdown_worker(*renderer);
#endif
  {
    std::lock_guard<std::mutex> lock(renderer->lifecycle_mutex);
    renderer->close_status =
        cleaned ? TEMPLARITY_V0_2_INVOKE_OK : TEMPLARITY_V0_2_INVOKE_INTERNAL_FAILURE;
    renderer->state = RendererState::kClosed;
    renderer->lifecycle_cv.notify_all();
  }
  return renderer->close_status;
}

templarity_v0_2_invocation_status TEMPLARITY_V0_2_CALL
templarity_v0_2_renderer_release(templarity_v0_2_renderer *renderer) {
  if (renderer == nullptr)
    return TEMPLARITY_V0_2_INVOKE_OK;
  const auto status = templarity_v0_2_renderer_close(renderer);
  delete renderer;
  return status;
}

templarity_v0_2_invocation_status TEMPLARITY_V0_2_CALL templarity_v0_2_result_get_info(
    const templarity_v0_2_result *result, templarity_v0_2_result_info *out_info) {
  const auto status = prepare_info(out_info);
  if (status != TEMPLARITY_V0_2_INVOKE_OK)
    return status;
  if (result == nullptr)
    return TEMPLARITY_V0_2_INVOKE_NULL_POINTER;
  templarity_v0_2_result_info value{};
  value.struct_size = sizeof(value);
  value.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
  value.operation_id = {reinterpret_cast<const std::uint8_t *>(result->operation_id.data()),
                        result->operation_id.size()};
  value.rendered_utf8 = {reinterpret_cast<const std::uint8_t *>(result->rendered_utf8.data()),
                         result->rendered_utf8.size()};
  value.template_kind = result->template_kind;
  value.backend = result->backend;
  if (result->selected_name) {
    value.selected_template_name.state = TEMPLARITY_V0_2_VIEW_PRESENT;
    value.selected_template_name.value = {
        reinterpret_cast<const std::uint8_t *>(result->selected_name->data()),
        result->selected_name->size()};
  }
  value.selected_source_sha256 = result->selected_digest;
  value.generation_spans = {result->spans.data(), result->spans.size()};
  value.tokenizer_identity = {
      reinterpret_cast<const std::uint8_t *>(result->tokenizer_identity.data()),
      result->tokenizer_identity.size()};
  value.add_special_tokens = result->add_special_tokens;
  value.rendered_sha256 = result->rendered_digest;
  *out_info = value;
  return TEMPLARITY_V0_2_INVOKE_OK;
}

void TEMPLARITY_V0_2_CALL templarity_v0_2_result_release(templarity_v0_2_result *result) {
  delete result;
}

templarity_v0_2_invocation_status TEMPLARITY_V0_2_CALL
templarity_v0_2_logical_failure_get_info(const templarity_v0_2_logical_failure *failure,
                                         templarity_v0_2_logical_failure_info *out_info) {
  const auto status = prepare_info(out_info);
  if (status != TEMPLARITY_V0_2_INVOKE_OK)
    return status;
  if (failure == nullptr)
    return TEMPLARITY_V0_2_INVOKE_NULL_POINTER;
  templarity_v0_2_logical_failure_info value{};
  value.struct_size = sizeof(value);
  value.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
  value.operation_id_state = failure->value.operation_id_state;
  if (failure->value.operation_id_state == TEMPLARITY_V0_2_FAILURE_OPERATION_ID_AVAILABLE) {
    value.operation_id = {
        reinterpret_cast<const std::uint8_t *>(failure->value.operation_id.data()),
        failure->value.operation_id.size()};
  }
  value.category = failure->value.category;
  value.detail = failure->value.detail;
  if (failure->value.diagnostic) {
    value.diagnostic.state = TEMPLARITY_V0_2_VIEW_PRESENT;
    value.diagnostic.value = {
        reinterpret_cast<const std::uint8_t *>(failure->value.diagnostic->data()),
        failure->value.diagnostic->size()};
  }
  *out_info = value;
  return TEMPLARITY_V0_2_INVOKE_OK;
}

void TEMPLARITY_V0_2_CALL
templarity_v0_2_logical_failure_release(templarity_v0_2_logical_failure *failure) {
  delete failure;
}

} // extern "C"
