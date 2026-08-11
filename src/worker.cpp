#include "worker.h"

#include "json.h"
#include "sha256.h"

#include <algorithm>
#include <array>
#include <cerrno>
#include <chrono>
#include <cstring>
#include <limits>
#include <locale>
#include <new>
#include <sstream>
#include <string_view>
#include <utility>

#if !defined(_WIN32)
#include <dlfcn.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#if defined(__linux__)
#include <sys/random.h>
#endif
#include <pthread.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#endif

namespace templarity::core {
namespace {

constexpr std::string_view kProtocol = "templarity-worker-pipe-v1";
constexpr std::string_view kQualification =
    "sha256:0289437fac9b7c01acadd995943ed6d0e44d464e0508336661af893be133af3b";
constexpr std::string_view kRendererIdentity =
    "urn:templarity:renderer:sha256:"
    "d0142a7403bfc01b164da9aeb6e7f44415c190e91c8b1366ea018019893ba253";
constexpr std::string_view kReferenceEnvironment =
    "urn:templarity:reference-environment:sha256:"
    "676956624f9b84319598a57c76b47deafde42188c8105bf5c38305ec9d13ef49";

constexpr Status kWorkerGeneral{TEMPLARITY_STATUS_WORKER_FAILURE,
                                TEMPLARITY_DETAIL_WORKER_GENERAL_FAILURE};
constexpr Status kWorkerTimeout{TEMPLARITY_STATUS_WORKER_FAILURE, TEMPLARITY_DETAIL_WORKER_TIMEOUT};
constexpr Status kWorkerLost{TEMPLARITY_STATUS_WORKER_FAILURE, TEMPLARITY_DETAIL_WORKER_LOST};
constexpr Status kWorkerInvalid{TEMPLARITY_STATUS_WORKER_FAILURE,
                                TEMPLARITY_DETAIL_WORKER_INVALID_RESPONSE};

void package_anchor() {}

bool same(const RequirementsFacts &left, const RequirementsFacts &right) noexcept {
  return left.compatibility_profile == right.compatibility_profile &&
         left.render_input_normalizer_identity == right.render_input_normalizer_identity &&
         left.processor_identity == right.processor_identity &&
         left.required_capability_bits == right.required_capability_bits;
}

void escaped(std::ostream &output, std::string_view value) {
  output << '"';
  static constexpr char hex[] = "0123456789abcdef";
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
      if (byte < 0x20U) {
        output << "\\u00" << hex[byte >> 4U] << hex[byte & 0x0fU];
      } else {
        output << static_cast<char>(byte);
      }
    }
  }
  output << '"';
}

// clang-format off
#define TEMPLARITY_ALL_LIMIT_FIELDS(X)       \
  X(request_json)                            \
  X(json_nesting)                           \
  X(json_nodes)                             \
  X(templates)                              \
  X(template_name)                          \
  X(template_source)                        \
  X(template_sources_total)                 \
  X(messages)                               \
  X(role)                                   \
  X(content_blocks_per_message)             \
  X(content_blocks_total)                   \
  X(text_or_reasoning_value)                \
  X(text_values_total)                      \
  X(reasoning_values_total)                 \
  X(tool_definitions)                       \
  X(tool_calls)                             \
  X(tool_results)                           \
  X(tool_or_function_name)                  \
  X(tool_call_id)                           \
  X(tool_definitions_and_arguments)         \
  X(documents)                              \
  X(documents_raw_slice)                    \
  X(ordered_object_members)                 \
  X(ordered_object_key)                     \
  X(media_blocks)                           \
  X(media_id)                               \
  X(media_metadata)                         \
  X(special_tokens)                         \
  X(special_token_name)                     \
  X(special_token_value)                    \
  X(special_token_values_total)             \
  X(built_in_tools)                         \
  X(option_non_identity_string)             \
  X(profile_or_authenticated_identity)      \
  X(rendered_utf8)                          \
  X(media_annotations)                      \
  X(emitted_media_literal)                  \
  X(media_required_metadata_names)          \
  X(media_required_metadata_name)           \
  X(fixed_media_expansion_count)            \
  X(media_count_validation_rule)            \
  X(tokenizer_mode)                         \
  X(logical_capability_set)                 \
  X(canonicalizer_version)                  \
  X(result_metadata)                        \
  X(concurrent_renders)                     \
  X(queued_worker_requests)                 \
  X(worker_startup_timeout_ms)              \
  X(worker_handshake_timeout_ms)            \
  X(worker_render_timeout_ms)               \
  X(worker_shutdown_timeout_ms)             \
  X(worker_frame_payload_bytes)             \
  X(diagnostic_bytes)                       \
  X(retained_availability_observations)
// clang-format on

std::string limits_json(const templarity_limits_v1 &limits) {
  std::ostringstream output;
  output.imbue(std::locale::classic());
  output << '{';
  bool first = true;
#define EMIT_LIMIT(field)                                                                          \
  if (!first)                                                                                      \
    output << ',';                                                                                 \
  first = false;                                                                                   \
  output << "\"" #field "\":" << limits.field;
  TEMPLARITY_ALL_LIMIT_FIELDS(EMIT_LIMIT)
#undef EMIT_LIMIT
  output << '}';
  return output.str();
}

std::string requirements_json(const RequirementsFacts &facts) {
  std::ostringstream output;
  output.imbue(std::locale::classic());
  output << "{\"compatibility_profile\":";
  escaped(output, facts.compatibility_profile);
  output << ",\"render_input_normalizer_identity\":";
  escaped(output, facts.render_input_normalizer_identity);
  output << ",\"processor_identity\":";
  if (facts.processor_identity)
    escaped(output, *facts.processor_identity);
  else
    output << "null";
  output << ",\"required_capability_bits\":" << facts.required_capability_bits << '}';
  return output.str();
}

bool exact_keys(const json::Value &value, std::initializer_list<std::string_view> names) {
  if (value.type != json::Type::kObject || value.object.size() != names.size())
    return false;
  return std::all_of(names.begin(), names.end(),
                     [&value](std::string_view name) { return value.find(name) != nullptr; });
}

bool text(const json::Value *value, std::string_view expected) {
  return value != nullptr && value->type == json::Type::kString && value->string == expected;
}

bool positive(const json::Value *value, std::uint64_t expected) {
  return value != nullptr && value->type == json::Type::kInteger &&
         (value->integer_exceeds_int64 || value->integer >= 0) &&
         value->unsigned_integer == expected;
}

bool session_syntax(std::string_view value) noexcept {
  if (value.size() != 40 || value.substr(0, 8) != "session:")
    return false;
  return std::all_of(value.begin() + 8, value.end(), [](char character) {
    return (character >= '0' && character <= '9') || (character >= 'a' && character <= 'f');
  });
}

bool identity_syntax(const json::Value *value) noexcept {
  return value != nullptr && value->type == json::Type::kString && !value->string.empty() &&
         value->string.size() <= 512 && value->string.find('\0') == std::string::npos;
}

bool lowercase_hex(std::string_view value) noexcept {
  return std::all_of(value.begin(), value.end(), [](char character) {
    return (character >= '0' && character <= '9') || (character >= 'a' && character <= 'f');
  });
}

bool sha_urn(std::string_view value, std::string_view prefix) noexcept {
  return value.size() == prefix.size() + 64 && value.substr(0, prefix.size()) == prefix &&
         lowercase_hex(value.substr(prefix.size()));
}

bool profile_syntax(std::string_view value) noexcept {
  return !value.empty() && value.size() <= 512 && value.front() >= 'a' && value.front() <= 'z' &&
         std::all_of(value.begin(), value.end(), [](char character) {
           return (character >= 'a' && character <= 'z') ||
                  (character >= '0' && character <= '9') || character == '.' || character == '_' ||
                  character == '-';
         });
}

bool protocol_failure(const json::Value &root, std::string_view expected_session,
                      std::string &reason) {
  if (!text(root.find("message"), "protocol_failure"))
    return false;
  if (!exact_keys(root, {"message", "protocol_version", "session_identity", "reason"}) ||
      !positive(root.find("protocol_version"), 1))
    return false;
  const auto *session = root.find("session_identity");
  const auto *reported_reason = root.find("reason");
  if (session == nullptr || session->type != json::Type::kString ||
      !session_syntax(session->string) ||
      (!expected_session.empty() && session->string != expected_session) ||
      reported_reason == nullptr || reported_reason->type != json::Type::kString)
    return false;
  reason = reported_reason->string;
  return reason == "invalid_message" || reason == "unsupported_version" ||
         reason == "invalid_sequence" || reason == "invalid_limits" ||
         reason == "internal_worker_failure";
}

Status active_protocol_failure(std::string_view reason) noexcept {
  if (reason == "unsupported_version" || reason == "invalid_limits")
    return {TEMPLARITY_STATUS_WORKER_FAILURE, TEMPLARITY_DETAIL_WORKER_INCOMPATIBLE_PROTOCOL};
  if (reason == "internal_worker_failure")
    return {TEMPLARITY_STATUS_WORKER_FAILURE, TEMPLARITY_DETAIL_WORKER_GENERAL_FAILURE};
  return kWorkerInvalid;
}

using Clock = std::chrono::steady_clock;

#if !defined(_WIN32)
int remaining_ms(Clock::time_point deadline) noexcept {
  const auto remaining =
      std::chrono::duration_cast<std::chrono::milliseconds>(deadline - Clock::now());
  if (remaining.count() <= 0)
    return 0;
  return static_cast<int>(
      std::min<std::int64_t>(remaining.count(), std::numeric_limits<int>::max()));
}

void close_fd(int &fd) noexcept {
  if (fd >= 0) {
    while (::close(fd) < 0 && errno == EINTR) {
    }
    fd = -1;
  }
}

struct StderrRing {
  std::array<char, 65536> bytes{};
  std::size_t next = 0;
  std::size_t size = 0;

  void append(const char *source, std::size_t count) noexcept {
    for (std::size_t index = 0; index < count; ++index) {
      bytes[next] = source[index];
      next = (next + 1) % bytes.size();
      if (size != bytes.size())
        ++size;
    }
  }
};

void drain_stderr(int fd, StderrRing &ring) noexcept {
  if (fd < 0)
    return;
  constexpr std::size_t kMaximumDrainBytes = 16384;
  std::array<char, 4096> bytes{};
  std::size_t drained = 0;
  while (drained != kMaximumDrainBytes) {
    const std::size_t remaining = kMaximumDrainBytes - drained;
    const ssize_t count = ::read(fd, bytes.data(), std::min(bytes.size(), remaining));
    if (count <= 0)
      break;
    const auto transferred = static_cast<std::size_t>(count);
    ring.append(bytes.data(), transferred);
    drained += transferred;
  }
}

Status wait_io(int fd, short events, int stderr_fd, StderrRing &ring,
               Clock::time_point deadline) noexcept {
  for (;;) {
    pollfd descriptors[2]{{fd, events, 0}, {stderr_fd, POLLIN, 0}};
    const nfds_t count = stderr_fd >= 0 ? 2U : 1U;
    const int timeout = remaining_ms(deadline);
    if (timeout == 0)
      return kWorkerTimeout;
    const int result = ::poll(descriptors, count, timeout);
    if (result < 0 && errno == EINTR)
      continue;
    if (result <= 0)
      return result == 0 ? kWorkerTimeout : kWorkerGeneral;
    if (stderr_fd >= 0 && (descriptors[1].revents & POLLIN) != 0)
      drain_stderr(stderr_fd, ring);
    if ((descriptors[0].revents & events) != 0)
      return kOk;
    if ((descriptors[0].revents & (POLLERR | POLLHUP | POLLNVAL)) != 0)
      return kWorkerGeneral;
  }
}

Status write_all(int fd, int stderr_fd, StderrRing &ring, const void *data, std::size_t size,
                 Clock::time_point deadline) noexcept {
  const auto *bytes = static_cast<const unsigned char *>(data);
  std::size_t offset = 0;
  while (offset != size) {
    Status ready = wait_io(fd, POLLOUT, stderr_fd, ring, deadline);
    if (!ready.ok())
      return ready;
    sigset_t blocked{};
    sigset_t prior{};
    sigset_t pending{};
    ::sigemptyset(&blocked);
    ::sigaddset(&blocked, SIGPIPE);
    const bool mask_changed = ::pthread_sigmask(SIG_BLOCK, &blocked, &prior) == 0;
    (void)::sigpending(&pending);
    const bool already_pending = ::sigismember(&pending, SIGPIPE) == 1;
    const ssize_t count = ::write(fd, bytes + offset, size - offset);
    const int write_error = errno;
    if (count < 0 && write_error == EPIPE && mask_changed && !already_pending) {
      timespec immediate{};
      while (::sigtimedwait(&blocked, nullptr, &immediate) < 0 && errno == EINTR) {
      }
    }
    if (mask_changed)
      (void)::pthread_sigmask(SIG_SETMASK, &prior, nullptr);
    if (count < 0 && (write_error == EINTR || write_error == EAGAIN))
      continue;
    if (count <= 0)
      return kWorkerGeneral;
    offset += static_cast<std::size_t>(count);
  }
  return kOk;
}

Status read_all(int fd, int stderr_fd, StderrRing &ring, void *data, std::size_t size,
                Clock::time_point deadline) noexcept {
  auto *bytes = static_cast<unsigned char *>(data);
  std::size_t offset = 0;
  while (offset != size) {
    Status ready = wait_io(fd, POLLIN, stderr_fd, ring, deadline);
    if (!ready.ok())
      return ready;
    const ssize_t count = ::read(fd, bytes + offset, size - offset);
    if (count < 0 && (errno == EINTR || errno == EAGAIN))
      continue;
    if (count <= 0)
      return kWorkerGeneral;
    offset += static_cast<std::size_t>(count);
  }
  return kOk;
}
#endif

#if !defined(_WIN32)
bool make_pipe(int descriptors[2]) noexcept {
  if (::pipe(descriptors) != 0)
    return false;
  if (::fcntl(descriptors[0], F_SETFD, FD_CLOEXEC) != 0 ||
      ::fcntl(descriptors[1], F_SETFD, FD_CLOEXEC) != 0) {
    close_fd(descriptors[0]);
    close_fd(descriptors[1]);
    return false;
  }
  return true;
}
#endif

} // namespace

struct WorkerSession::Impl {
  Impl(templarity_worker_discovery selected_discovery, std::string selected_executable,
       templarity_limits_v1 selected_limits)
      : discovery(selected_discovery), configured_executable(std::move(selected_executable)),
        limits(selected_limits) {}

  templarity_worker_discovery discovery;
  std::string configured_executable;
  templarity_limits_v1 limits;
  std::uint64_t generation = 0;
  std::uint64_t request_id = 0;
  std::vector<std::pair<RequirementsFacts, WorkerObservation>> observations;
  std::vector<RequirementsFacts> supported;
  std::string executable;
  std::string session_identity;
  std::string last_session_identity;
  std::string implementation_identity;
  std::string reference_identity;
#if !defined(_WIN32)
  pid_t pid = -1;
  int input = -1;
  int output = -1;
  int error = -1;
  StderrRing stderr_ring;
#endif

  bool running() const noexcept {
#if defined(_WIN32)
    return false;
#else
    return pid > 0 && input >= 0 && output >= 0;
#endif
  }

  Status terminate(Clock::time_point deadline) noexcept {
    supported.clear();
#if !defined(_WIN32)
    close_fd(input);
    close_fd(output);
    close_fd(error);
    if (pid > 0) {
      if (::kill(pid, SIGKILL) != 0 && errno != ESRCH)
        return kWorkerGeneral;
      for (;;) {
        const pid_t result = ::waitpid(pid, nullptr, WNOHANG);
        if (result == pid || (result < 0 && errno == ECHILD)) {
          pid = -1;
          break;
        }
        if (result < 0 && errno != EINTR)
          return kWorkerGeneral;
        const int remaining = remaining_ms(deadline);
        if (remaining == 0)
          return kWorkerTimeout;
        (void)::poll(nullptr, 0, std::min(remaining, 10));
      }
    }
#endif
    return kOk;
  }

  Clock::time_point cleanup_deadline() const noexcept {
    return Clock::now() + std::chrono::milliseconds(limits.worker_shutdown_timeout_ms);
  }

#if !defined(_WIN32)
  Status reap_after_ack(Clock::time_point deadline) noexcept {
    close_fd(input);
    close_fd(output);
    close_fd(error);
    for (;;) {
      int child_status = 0;
      const pid_t result = ::waitpid(pid, &child_status, WNOHANG);
      if (result == pid) {
        pid = -1;
        supported.clear();
        return WIFEXITED(child_status) && WEXITSTATUS(child_status) == 0 ? kOk : kWorkerGeneral;
      }
      if (result < 0 && errno != EINTR) {
        pid = -1;
        supported.clear();
        return kWorkerGeneral;
      }
      const int remaining = remaining_ms(deadline);
      if (remaining == 0)
        return kWorkerTimeout;
      (void)::poll(nullptr, 0, std::min(remaining, 10));
    }
  }
#endif

  Status invalidate_ready() noexcept {
    const std::string_view lost_session = session_identity;
#if !defined(_WIN32)
    const Status cleanup = terminate(cleanup_deadline());
#else
    supported.clear();
    const Status cleanup = kOk;
#endif
    const bool has_ready =
        std::any_of(observations.begin(), observations.end(), [&lost_session](const auto &item) {
          return item.second.state == TEMPLARITY_FALLBACK_STATE_READY &&
                 item.second.session_identity == lost_session;
        });
    if (!has_ready)
      return cleanup;
    if (generation == std::numeric_limits<std::uint64_t>::max())
      return {TEMPLARITY_STATUS_INTERNAL_FAILURE, TEMPLARITY_DETAIL_INTERNAL_INVARIANT};
    const std::uint64_t replacement_generation = ++generation;
    for (auto &item : observations) {
      if (item.second.state == TEMPLARITY_FALLBACK_STATE_READY &&
          item.second.session_identity == lost_session) {
        item.second.state = TEMPLARITY_FALLBACK_STATE_WORKER_LOST;
        item.second.generation = replacement_generation;
        item.second.diagnostic.clear();
      }
    }
    return cleanup;
  }

  Status publish(const RequirementsFacts &requirements, templarity_fallback_state state,
                 std::string diagnostic, WorkerObservation &output) noexcept {
    if (generation == std::numeric_limits<std::uint64_t>::max())
      return {TEMPLARITY_STATUS_INTERNAL_FAILURE, TEMPLARITY_DETAIL_INTERNAL_INVARIANT};
    try {
      WorkerObservation value;
      value.state = state;
      value.generation = ++generation;
      value.session_identity = session_identity;
      if (!session_identity.empty())
        value.protocol_identity = std::string(kProtocol);
      value.implementation_identity = implementation_identity;
      value.reference_environment_identity = reference_identity;
      value.diagnostic = std::move(diagnostic);
      auto found =
          std::find_if(observations.begin(), observations.end(), [&requirements](const auto &item) {
            return same(item.first, requirements);
          });
      if (found == observations.end()) {
        if (observations.size() == limits.retained_availability_observations) {
          auto victim = observations.end();
          for (auto current = observations.begin(); current != observations.end(); ++current) {
            if (current->second.state == TEMPLARITY_FALLBACK_STATE_READY)
              continue;
            if (victim == observations.end() ||
                current->second.generation < victim->second.generation)
              victim = current;
          }
          if (victim == observations.end()) {
            victim = std::min_element(observations.begin(), observations.end(),
                                      [](const auto &left, const auto &right) {
                                        return left.second.generation < right.second.generation;
                                      });
          }
          observations.erase(victim);
        }
        observations.emplace_back(requirements, value);
      } else {
        found->second = value;
      }
      output = std::move(value);
      return kOk;
    } catch (const std::bad_alloc &) {
      return {TEMPLARITY_STATUS_OUT_OF_MEMORY, TEMPLARITY_DETAIL_OUT_OF_MEMORY};
    }
  }

  Status current(const RequirementsFacts &requirements, WorkerObservation &output) const noexcept {
    try {
      const auto found =
          std::find_if(observations.begin(), observations.end(), [&requirements](const auto &item) {
            return same(item.first, requirements);
          });
      output = found == observations.end() ? WorkerObservation{} : found->second;
      return kOk;
    } catch (const std::bad_alloc &) {
      return {TEMPLARITY_STATUS_OUT_OF_MEMORY, TEMPLARITY_DETAIL_OUT_OF_MEMORY};
    }
  }

  templarity_fallback_state classify(const RequirementsFacts &requirements) const noexcept {
    bool profile = false;
    bool normalizer = false;
    bool processor = false;
    for (const auto &candidate : supported) {
      if (candidate.compatibility_profile != requirements.compatibility_profile)
        continue;
      profile = true;
      if (candidate.render_input_normalizer_identity !=
          requirements.render_input_normalizer_identity)
        continue;
      normalizer = true;
      if (candidate.processor_identity != requirements.processor_identity)
        continue;
      processor = true;
      if (requirements.required_capability_bits == candidate.required_capability_bits)
        return TEMPLARITY_FALLBACK_STATE_READY;
    }
    if (!profile)
      return TEMPLARITY_FALLBACK_STATE_UNSUPPORTED_PROFILE;
    if (!normalizer)
      return TEMPLARITY_FALLBACK_STATE_UNSUPPORTED_NORMALIZER;
    if (!processor)
      return TEMPLARITY_FALLBACK_STATE_UNSUPPORTED_PROCESSOR;
    return TEMPLARITY_FALLBACK_STATE_UNSUPPORTED_CAPABILITIES;
  }

#if !defined(_WIN32)
  Status send_frame(std::string_view payload, Clock::time_point deadline) {
    if (payload.size() > limits.worker_frame_payload_bytes || payload.size() > UINT32_MAX)
      return kWorkerGeneral;
    const std::uint32_t size = static_cast<std::uint32_t>(payload.size());
    const std::array<unsigned char, 4> prefix{
        {static_cast<unsigned char>(size), static_cast<unsigned char>(size >> 8U),
         static_cast<unsigned char>(size >> 16U), static_cast<unsigned char>(size >> 24U)}};
    Status status = write_all(input, error, stderr_ring, prefix.data(), prefix.size(), deadline);
    if (!status.ok())
      return status;
    return write_all(input, error, stderr_ring, payload.data(), payload.size(), deadline);
  }

  Status receive_frame(std::string &payload, Clock::time_point deadline) {
    std::array<unsigned char, 4> prefix{};
    Status status = read_all(output, error, stderr_ring, prefix.data(), prefix.size(), deadline);
    if (!status.ok())
      return status;
    const std::uint32_t size = static_cast<std::uint32_t>(prefix[0]) |
                               (static_cast<std::uint32_t>(prefix[1]) << 8U) |
                               (static_cast<std::uint32_t>(prefix[2]) << 16U) |
                               (static_cast<std::uint32_t>(prefix[3]) << 24U);
    if (size > limits.worker_frame_payload_bytes)
      return kWorkerInvalid;
    try {
      payload.resize(size);
    } catch (const std::bad_alloc &) {
      return {TEMPLARITY_STATUS_OUT_OF_MEMORY, TEMPLARITY_DETAIL_OUT_OF_MEMORY};
    }
    return read_all(output, error, stderr_ring, payload.data(), payload.size(), deadline);
  }

  Status resolve(std::string &path, templarity_fallback_state &failure) {
    if (discovery == TEMPLARITY_WORKER_DISABLED) {
      failure = TEMPLARITY_FALLBACK_STATE_DISABLED;
      return kOk;
    }
    if (discovery == TEMPLARITY_WORKER_EXPLICIT_EXECUTABLE) {
      if (configured_executable.empty()) {
        failure = TEMPLARITY_FALLBACK_STATE_NOT_CONFIGURED;
        return kOk;
      }
      path = configured_executable;
    } else {
      Dl_info info{};
      if (::dladdr(reinterpret_cast<const void *>(&package_anchor), &info) == 0 ||
          info.dli_fname == nullptr) {
        failure = TEMPLARITY_FALLBACK_STATE_NOT_INSTALLED;
        return kOk;
      }
      path = info.dli_fname;
      const auto slash = path.find_last_of('/');
      if (slash == std::string::npos) {
        failure = TEMPLARITY_FALLBACK_STATE_NOT_INSTALLED;
        return kOk;
      }
      path.resize(slash + 1);
      path += "templarity-worker";
    }
    struct stat metadata{};
    if (::stat(path.c_str(), &metadata) != 0 || !S_ISREG(metadata.st_mode) ||
        ::access(path.c_str(), X_OK) != 0) {
      failure = TEMPLARITY_FALLBACK_STATE_NOT_INSTALLED;
      return kOk;
    }
    return kOk;
  }

  Status start(templarity_fallback_state &failure, bool lazy_render) {
    const auto startup_deadline =
        Clock::now() + std::chrono::milliseconds(limits.worker_startup_timeout_ms);
    if (pid > 0) {
      const Status cleanup = terminate(cleanup_deadline());
      if (!cleanup.ok()) {
        failure = TEMPLARITY_FALLBACK_STATE_START_FAILED;
        return cleanup;
      }
    }
    session_identity.clear();
    implementation_identity.clear();
    reference_identity.clear();
    std::string path;
    Status status = resolve(path, failure);
    if (!status.ok() || failure != TEMPLARITY_FALLBACK_STATE_UNKNOWN)
      return status;
    request_id = 0;
    stderr_ring = StderrRing{};
    int to_child[2]{-1, -1};
    int from_child[2]{-1, -1};
    int from_error[2]{-1, -1};
    int exec_status[2]{-1, -1};
    if (!make_pipe(to_child) || !make_pipe(from_child) || !make_pipe(from_error) ||
        !make_pipe(exec_status)) {
      close_fd(to_child[0]);
      close_fd(to_child[1]);
      close_fd(from_child[0]);
      close_fd(from_child[1]);
      close_fd(from_error[0]);
      close_fd(from_error[1]);
      close_fd(exec_status[0]);
      close_fd(exec_status[1]);
      failure = TEMPLARITY_FALLBACK_STATE_START_FAILED;
      return kOk;
    }
    pid = ::fork();
    if (pid == 0) {
      (void)::dup2(to_child[0], STDIN_FILENO);
      (void)::dup2(from_child[1], STDOUT_FILENO);
      (void)::dup2(from_error[1], STDERR_FILENO);
      ::execl(path.c_str(), path.c_str(), "--templarity-worker-pipe-v1",
              static_cast<char *>(nullptr));
      const int child_errno = errno;
      (void)::write(exec_status[1], &child_errno, sizeof(child_errno));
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
      failure = TEMPLARITY_FALLBACK_STATE_START_FAILED;
      return kOk;
    }
    input = to_child[1];
    output = from_child[0];
    error = from_error[0];
    executable = path;
    (void)::fcntl(input, F_SETFL, ::fcntl(input, F_GETFL) | O_NONBLOCK);
    (void)::fcntl(output, F_SETFL, ::fcntl(output, F_GETFL) | O_NONBLOCK);
    (void)::fcntl(error, F_SETFL, ::fcntl(error, F_GETFL) | O_NONBLOCK);
    pollfd descriptor{exec_status[0], POLLIN | POLLHUP, 0};
    int waited = -1;
    do {
      waited = ::poll(&descriptor, 1, remaining_ms(startup_deadline));
    } while (waited < 0 && errno == EINTR && remaining_ms(startup_deadline) != 0);
    int child_errno = 0;
    const ssize_t count =
        waited > 0 ? ::read(exec_status[0], &child_errno, sizeof(child_errno)) : -1;
    close_fd(exec_status[0]);
    if (waited <= 0 || count > 0) {
      failure = TEMPLARITY_FALLBACK_STATE_START_FAILED;
      const bool timed_out = waited == 0 || (waited < 0 && remaining_ms(startup_deadline) == 0);
      const Status cleanup = terminate(cleanup_deadline());
      if (!cleanup.ok())
        return cleanup;
      return lazy_render && timed_out ? kWorkerTimeout : kOk;
    }
    return handshake(failure, lazy_render);
  }

  Status handshake(templarity_fallback_state &failure, bool lazy_render) {
    const auto deadline =
        Clock::now() + std::chrono::milliseconds(limits.worker_handshake_timeout_ms);
    const auto fail = [this, lazy_render](templarity_fallback_state &target,
                                          templarity_fallback_state state, Status cause = kOk) {
      target = state;
      const Status cleanup = terminate(cleanup_deadline());
      if (!cleanup.ok())
        return cleanup;
      if (lazy_render && cause.detail == TEMPLARITY_DETAIL_WORKER_TIMEOUT)
        return cause;
      return kOk;
    };
    std::array<unsigned char, 16> nonce_bytes{};
#if defined(__linux__)
    std::size_t nonce_offset = 0;
    while (nonce_offset != nonce_bytes.size()) {
      const ssize_t count =
          ::getrandom(nonce_bytes.data() + nonce_offset, nonce_bytes.size() - nonce_offset, 0);
      if (count < 0 && errno == EINTR)
        continue;
      if (count <= 0)
        break;
      nonce_offset += static_cast<std::size_t>(count);
    }
    if (nonce_offset != nonce_bytes.size()) {
      return fail(failure, TEMPLARITY_FALLBACK_STATE_START_FAILED);
    }
#else
    return fail(failure, TEMPLARITY_FALLBACK_STATE_START_FAILED);
#endif
    static constexpr char hex[] = "0123456789abcdef";
    std::string nonce(32, '0');
    for (std::size_t i = 0; i < nonce_bytes.size(); ++i) {
      nonce[i * 2] = hex[nonce_bytes[i] >> 4U];
      nonce[i * 2 + 1] = hex[nonce_bytes[i] & 0x0fU];
    }
    const std::string effective = limits_json(limits);
    const std::string identity = sha256_identity(effective);
    std::ostringstream hello;
    hello.imbue(std::locale::classic());
    hello << "{\"message\":\"renderer_hello\",\"magic\":\"TMPL\","
             "\"protocol_identity\":\"templarity-worker-pipe-v1\",\"protocol_version\":1,"
             "\"renderer_implementation_identity\":";
    escaped(hello, kRendererIdentity);
    hello << ",\"session_nonce\":\"" << nonce << "\",\"effective_limits\":" << effective
          << ",\"limits_identity\":\"" << identity
          << "\",\"maximum_frame_payload_bytes\":" << limits.worker_frame_payload_bytes << '}';
    Status status = send_frame(hello.str(), deadline);
    if (!status.ok()) {
      return fail(failure, TEMPLARITY_FALLBACK_STATE_HANDSHAKE_FAILED, status);
    }
    std::string payload;
    status = receive_frame(payload, deadline);
    if (!status.ok()) {
      return fail(failure, TEMPLARITY_FALLBACK_STATE_HANDSHAKE_FAILED, status);
    }
    json::Value root;
    status = json::parse(payload, {64, 1000000, true}, root);
    std::string failure_reason;
    if (status.ok() && protocol_failure(root, {}, failure_reason)) {
      return fail(failure,
                  failure_reason == "unsupported_version" || failure_reason == "invalid_limits"
                      ? TEMPLARITY_FALLBACK_STATE_INCOMPATIBLE_PROTOCOL
                      : TEMPLARITY_FALLBACK_STATE_HANDSHAKE_FAILED);
    }
    if (!status.ok() ||
        !exact_keys(root, {"message", "magic", "protocol_identity", "protocol_version",
                           "renderer_session_nonce", "session_identity",
                           "worker_implementation_identity", "reference_environment_identity",
                           "qualification_evidence_identity", "accepted_limits_identity",
                           "maximum_frame_payload_bytes", "supported_combinations"})) {
      return fail(failure, TEMPLARITY_FALLBACK_STATE_HANDSHAKE_FAILED);
    }
    if (!text(root.find("message"), "worker_hello") || !text(root.find("magic"), "TMPL") ||
        !text(root.find("protocol_identity"), kProtocol) ||
        !positive(root.find("protocol_version"), 1) ||
        !text(root.find("renderer_session_nonce"), nonce) ||
        !text(root.find("qualification_evidence_identity"), kQualification) ||
        !text(root.find("accepted_limits_identity"), identity) ||
        !positive(root.find("maximum_frame_payload_bytes"), limits.worker_frame_payload_bytes)) {
      return fail(failure, TEMPLARITY_FALLBACK_STATE_INCOMPATIBLE_PROTOCOL);
    }
    const auto *session = root.find("session_identity");
    const auto *implementation = root.find("worker_implementation_identity");
    const auto *reference = root.find("reference_environment_identity");
    const auto *combinations = root.find("supported_combinations");
    if (session == nullptr || session->type != json::Type::kString ||
        !session_syntax(session->string) || !identity_syntax(implementation) ||
        session->string == last_session_identity || !text(reference, kReferenceEnvironment) ||
        combinations == nullptr || combinations->type != json::Type::kArray ||
        combinations->array.empty() ||
        combinations->array.size() > limits.retained_availability_observations) {
      return fail(failure, TEMPLARITY_FALLBACK_STATE_HANDSHAKE_FAILED);
    }
    session_identity = session->string;
    last_session_identity = session_identity;
    implementation_identity = implementation->string;
    reference_identity = reference->string;
    supported.clear();
    for (const auto &item : combinations->array) {
      if (!exact_keys(item, {"compatibility_profile", "render_input_normalizer_identity",
                             "processor_identity", "required_capability_bits"})) {
        return fail(failure, TEMPLARITY_FALLBACK_STATE_HANDSHAKE_FAILED);
      }
      const auto *profile = item.find("compatibility_profile");
      const auto *normalizer = item.find("render_input_normalizer_identity");
      const auto *processor = item.find("processor_identity");
      const auto *bits = item.find("required_capability_bits");
      if (profile == nullptr || profile->type != json::Type::kString || normalizer == nullptr ||
          normalizer->type != json::Type::kString || !profile_syntax(profile->string) ||
          normalizer->string.size() < 64 || normalizer->string.size() > 512 ||
          normalizer->string.rfind("urn:templarity:normalizer:", 0) != 0 ||
          normalizer->string.find(":v1:sha256:") == std::string::npos ||
          !lowercase_hex(normalizer->string.substr(normalizer->string.size() - 64)) ||
          processor == nullptr ||
          (processor->type != json::Type::kNull && processor->type != json::Type::kString) ||
          bits == nullptr || bits->type != json::Type::kInteger || bits->integer < 0 ||
          bits->integer_exceeds_int64 ||
          static_cast<std::uint64_t>(bits->integer) > TEMPLARITY_CAPABILITY_ALL_KNOWN) {
        return fail(failure, TEMPLARITY_FALLBACK_STATE_HANDSHAKE_FAILED);
      }
      if (processor->type == json::Type::kString &&
          !sha_urn(processor->string, "urn:templarity:processor:sha256:")) {
        return fail(failure, TEMPLARITY_FALLBACK_STATE_HANDSHAKE_FAILED);
      }
      RequirementsFacts facts{profile->string, normalizer->string, std::nullopt,
                              static_cast<std::uint64_t>(bits->integer)};
      if (processor->type == json::Type::kString)
        facts.processor_identity = processor->string;
      if (std::any_of(supported.begin(), supported.end(),
                      [&facts](const auto &prior) { return same(prior, facts); })) {
        return fail(failure, TEMPLARITY_FALLBACK_STATE_HANDSHAKE_FAILED);
      }
      supported.push_back(std::move(facts));
    }
    payload.clear();
    status = receive_frame(payload, deadline);
    if (!status.ok()) {
      return fail(failure, TEMPLARITY_FALLBACK_STATE_HANDSHAKE_FAILED, status);
    }
    status = json::parse(payload, {16, 64, true}, root);
    failure_reason.clear();
    if (status.ok() && protocol_failure(root, session_identity, failure_reason)) {
      return fail(failure,
                  failure_reason == "unsupported_version" || failure_reason == "invalid_limits"
                      ? TEMPLARITY_FALLBACK_STATE_INCOMPATIBLE_PROTOCOL
                      : TEMPLARITY_FALLBACK_STATE_HANDSHAKE_FAILED);
    }
    const auto *passed = root.find("passed");
    const auto *diagnostic = root.find("diagnostic");
    if (!status.ok() ||
        !exact_keys(root, {"message", "protocol_version", "session_identity", "passed",
                           "qualification_evidence_identity", "diagnostic"}) ||
        !text(root.find("message"), "self_test_result") ||
        !positive(root.find("protocol_version"), 1) ||
        !text(root.find("session_identity"), session_identity) || passed == nullptr ||
        passed->type != json::Type::kBoolean || !passed->boolean ||
        !text(root.find("qualification_evidence_identity"), kQualification) ||
        diagnostic == nullptr || diagnostic->type != json::Type::kString ||
        diagnostic->string.size() > limits.diagnostic_bytes ||
        diagnostic->string.find('\0') != std::string::npos) {
      return fail(failure, TEMPLARITY_FALLBACK_STATE_HANDSHAKE_FAILED);
    }
    return kOk;
  }
#endif
};

WorkerSession::WorkerSession(templarity_worker_discovery discovery, std::string executable,
                             templarity_limits_v1 limits)
    : impl_(new Impl(discovery, std::move(executable), limits)) {}

WorkerSession::~WorkerSession() { (void)shutdown(); }

Status WorkerSession::get(const RequirementsFacts &requirements,
                          WorkerObservation &observation) const noexcept {
  return impl_->current(requirements, observation);
}

Status WorkerSession::probe(const RequirementsFacts &requirements,
                            WorkerObservation &observation) noexcept {
  try {
    templarity_fallback_state failure = TEMPLARITY_FALLBACK_STATE_UNKNOWN;
    if (!impl_->running()) {
#if defined(_WIN32)
      if (impl_->discovery == TEMPLARITY_WORKER_DISABLED)
        failure = TEMPLARITY_FALLBACK_STATE_DISABLED;
      else if (impl_->discovery == TEMPLARITY_WORKER_EXPLICIT_EXECUTABLE &&
               impl_->configured_executable.empty())
        failure = TEMPLARITY_FALLBACK_STATE_NOT_CONFIGURED;
      else
        failure = TEMPLARITY_FALLBACK_STATE_NOT_INSTALLED;
#else
      Status status = impl_->start(failure, false);
      if (!status.ok())
        return status;
#endif
    }
    const auto state =
        failure == TEMPLARITY_FALLBACK_STATE_UNKNOWN ? impl_->classify(requirements) : failure;
    return impl_->publish(requirements, state, {}, observation);
  } catch (const std::bad_alloc &) {
    return {TEMPLARITY_STATUS_OUT_OF_MEMORY, TEMPLARITY_DETAIL_OUT_OF_MEMORY};
  }
}

Status WorkerSession::render(const ValidatedRequest &request, templarity_fallback_policy policy,
                             WorkerRenderResult &result, WorkerObservation &observation) noexcept {
  try {
    templarity_fallback_state startup_failure = TEMPLARITY_FALLBACK_STATE_UNKNOWN;
    if (!impl_->running()) {
#if defined(_WIN32)
      if (impl_->discovery == TEMPLARITY_WORKER_DISABLED)
        startup_failure = TEMPLARITY_FALLBACK_STATE_DISABLED;
      else if (impl_->discovery == TEMPLARITY_WORKER_EXPLICIT_EXECUTABLE &&
               impl_->configured_executable.empty())
        startup_failure = TEMPLARITY_FALLBACK_STATE_NOT_CONFIGURED;
      else
        startup_failure = TEMPLARITY_FALLBACK_STATE_NOT_INSTALLED;
#else
      Status status = impl_->start(startup_failure, true);
      if (!status.ok()) {
        (void)impl_->current(request.requirements, observation);
        return status;
      }
#endif
    }
    const auto state = startup_failure == TEMPLARITY_FALLBACK_STATE_UNKNOWN
                           ? impl_->classify(request.requirements)
                           : startup_failure;
    Status status = impl_->publish(request.requirements, state, {}, observation);
    if (!status.ok())
      return status;
    if (observation.state != TEMPLARITY_FALLBACK_STATE_READY)
      return {TEMPLARITY_STATUS_FALLBACK_UNAVAILABLE,
              observation.state == TEMPLARITY_FALLBACK_STATE_DISABLED
                  ? TEMPLARITY_DETAIL_FALLBACK_DISABLED
                  : TEMPLARITY_DETAIL_WORKER_GENERAL_FAILURE};
#if defined(_WIN32)
    (void)policy;
    (void)result;
    return kWorkerGeneral;
#else
    const auto operation_deadline =
        Clock::now() + std::chrono::milliseconds(impl_->limits.worker_render_timeout_ms);
    const auto fail_session = [this, &request, &observation](Status failure) {
      const Status invalidation = impl_->invalidate_ready();
      const Status observed = impl_->current(request.requirements, observation);
      if (!invalidation.ok())
        return invalidation;
      if (!observed.ok())
        return observed;
      return failure;
    };
    if (impl_->request_id == std::numeric_limits<std::uint64_t>::max()) {
      return fail_session(kWorkerGeneral);
    }
    const std::uint64_t request_id = ++impl_->request_id;
    std::ostringstream message;
    message.imbue(std::locale::classic());
    message << "{\"message\":\"render_request\",\"protocol_version\":1,\"session_identity\":";
    escaped(message, impl_->session_identity);
    message << ",\"request_id\":" << request_id << ",\"compatibility_profile\":";
    escaped(message, request.requirements.compatibility_profile);
    message << ",\"fallback_policy\":\""
            << (policy == TEMPLARITY_FALLBACK_COMPARE_WITH_PYTHON ? "CompareWithPython"
                                                                  : "AllowPython")
            << "\",\"requirements\":" << requirements_json(request.requirements)
            << ",\"request\":" << request.request_json << '}';
    status = impl_->send_frame(message.str(), operation_deadline);
    if (!status.ok())
      return fail_session(status.detail == TEMPLARITY_DETAIL_WORKER_GENERAL_FAILURE ? kWorkerLost
                                                                                    : status);
    std::string payload;
    status = impl_->receive_frame(payload, operation_deadline);
    if (!status.ok())
      return fail_session(status.detail == TEMPLARITY_DETAIL_WORKER_GENERAL_FAILURE ? kWorkerLost
                                                                                    : status);
    json::Value root;
    const auto protocol_depth = static_cast<std::size_t>(impl_->limits.json_nesting) + 4U;
    const auto protocol_nodes = static_cast<std::size_t>(impl_->limits.json_nodes) + 64U;
    status = json::parse(payload, {protocol_depth, protocol_nodes, true}, root);
    std::string failure_reason;
    if (status.ok() && protocol_failure(root, impl_->session_identity, failure_reason)) {
      const Status failure = active_protocol_failure(failure_reason);
      return fail_session(failure);
    }
    if (!status.ok() || root.type != json::Type::kObject ||
        !positive(root.find("protocol_version"), 1) ||
        !text(root.find("session_identity"), impl_->session_identity) ||
        !positive(root.find("request_id"), request_id)) {
      return fail_session(kWorkerInvalid);
    }
    if (text(root.find("message"), "render_failure")) {
      if (!exact_keys(root, {"message", "protocol_version", "session_identity", "request_id",
                             "category", "detail", "diagnostic"})) {
        return fail_session(kWorkerInvalid);
      }
      const auto *category = root.find("category");
      const auto *detail = root.find("detail");
      const auto *diagnostic = root.find("diagnostic");
      if (category == nullptr || category->type != json::Type::kString || detail == nullptr ||
          detail->type != json::Type::kInteger || detail->integer_exceeds_int64 ||
          diagnostic == nullptr || diagnostic->type != json::Type::kString ||
          diagnostic->string.size() > impl_->limits.diagnostic_bytes ||
          diagnostic->string.find('\0') != std::string::npos) {
        return fail_session(kWorkerInvalid);
      }
      const int value = static_cast<int>(detail->integer);
      if (category->string == "InvalidRequest" && value >= 20 && value <= 25)
        return {TEMPLARITY_STATUS_INVALID_REQUEST, static_cast<templarity_detail_code>(value)};
      if (category->string == "ResourceLimit" && value >= 1000 && value <= 1046)
        return {TEMPLARITY_STATUS_RESOURCE_LIMIT, static_cast<templarity_detail_code>(value)};
      if (category->string == "MissingTemplate" && (value == 40 || value == 41))
        return {TEMPLARITY_STATUS_MISSING_TEMPLATE, static_cast<templarity_detail_code>(value)};
      if (category->string == "AmbiguousTemplate" && value == 42)
        return {TEMPLARITY_STATUS_AMBIGUOUS_TEMPLATE, TEMPLARITY_DETAIL_TEMPLATE_AMBIGUOUS};
      if (category->string == "TemplateFailure" && value == 0)
        return {TEMPLARITY_STATUS_TEMPLATE_FAILURE, TEMPLARITY_DETAIL_NONE};
      if (category->string == "MissingVariable" && value == 44)
        return {TEMPLARITY_STATUS_MISSING_VARIABLE, TEMPLARITY_DETAIL_TEMPLATE_MISSING_VARIABLE};
      return fail_session(kWorkerInvalid);
    }
    if (!text(root.find("message"), "render_success") ||
        !exact_keys(root,
                    {"message", "protocol_version", "session_identity", "request_id", "result"})) {
      return fail_session(kWorkerInvalid);
    }
    const auto *worker_result = root.find("result");
    if (worker_result == nullptr || worker_result->type != json::Type::kObject) {
      return fail_session(kWorkerInvalid);
    }
    result.result_json = payload.substr(worker_result->source_begin,
                                        worker_result->source_end - worker_result->source_begin);
    return kOk;
#endif
  } catch (const std::bad_alloc &) {
    return {TEMPLARITY_STATUS_OUT_OF_MEMORY, TEMPLARITY_DETAIL_OUT_OF_MEMORY};
  }
}

Status WorkerSession::shutdown() noexcept {
  try {
#if !defined(_WIN32)
    if (!impl_)
      return kOk;
    const auto deadline =
        Clock::now() + std::chrono::milliseconds(impl_->limits.worker_shutdown_timeout_ms);
    if (!impl_->running()) {
      if (impl_->pid > 0)
        return impl_->terminate(deadline);
      return kOk;
    }
    std::ostringstream request;
    request.imbue(std::locale::classic());
    request << "{\"message\":\"shutdown_request\",\"protocol_version\":1,\"session_identity\":";
    escaped(request, impl_->session_identity);
    request << '}';
    Status status = impl_->send_frame(request.str(), deadline);
    std::string payload;
    if (status.ok())
      status = impl_->receive_frame(payload, deadline);
    if (!status.ok() && status.detail == TEMPLARITY_DETAIL_WORKER_GENERAL_FAILURE)
      status = kWorkerLost;
    if (status.ok()) {
      json::Value root;
      status = json::parse(payload, {8, 16, true}, root);
      std::string failure_reason;
      const bool reported_failure =
          status.ok() && protocol_failure(root, impl_->session_identity, failure_reason);
      if (reported_failure)
        status = active_protocol_failure(failure_reason);
      else if (!status.ok() ||
               !exact_keys(root, {"message", "protocol_version", "session_identity"}) ||
               !text(root.find("message"), "shutdown_ack") ||
               !positive(root.find("protocol_version"), 1) ||
               !text(root.find("session_identity"), impl_->session_identity))
        status = kWorkerInvalid;
    }
    if (status.ok()) {
      status = impl_->reap_after_ack(deadline);
      if (status.ok())
        return status;
    }
    const Status invalidation = impl_->invalidate_ready();
    if (!invalidation.ok())
      return invalidation;
    return status;
#else
    return kOk;
#endif
  } catch (const std::bad_alloc &) {
#if !defined(_WIN32)
    const Status cleanup = impl_->invalidate_ready();
    if (!cleanup.ok())
      return cleanup;
#endif
    return {TEMPLARITY_STATUS_OUT_OF_MEMORY, TEMPLARITY_DETAIL_OUT_OF_MEMORY};
  }
}

Status WorkerSession::invalidate(const RequirementsFacts &requirements,
                                 WorkerObservation &observation) noexcept {
  try {
    const Status invalidation = impl_->invalidate_ready();
    const Status observed = impl_->current(requirements, observation);
    return invalidation.ok() ? observed : invalidation;
  } catch (const std::bad_alloc &) {
    return {TEMPLARITY_STATUS_OUT_OF_MEMORY, TEMPLARITY_DETAIL_OUT_OF_MEMORY};
  }
}

} // namespace templarity::core
