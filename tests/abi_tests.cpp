#include <templarity/templarity.h>

#include <cerrno>
#include <charconv>
#include <chrono>
#include <condition_variable>
#include <csignal>
#include <fstream>
#include <iostream>
#include <iterator>
#include <limits>
#include <locale>
#include <mutex>
#include <string>
#include <string_view>
#include <thread>
#include <utility>
#if !defined(_WIN32)
#include <sys/wait.h>
#include <unistd.h>
#endif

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

struct RenderOutcome {
  templarity_status_code status = TEMPLARITY_STATUS_INTERNAL_FAILURE;
  templarity_detail_code detail = TEMPLARITY_DETAIL_NONE;
  templarity_fallback_state fallback_state = TEMPLARITY_FALLBACK_STATE_UNKNOWN;
  bool has_requirements = false;
  bool has_complete_requirements = false;
};

RenderOutcome render_once(templarity_renderer *renderer, std::string json) {
  auto value = request(json, TEMPLARITY_FALLBACK_ALLOW_PYTHON);
  templarity_render_result *result = nullptr;
  templarity_error *error = nullptr;
  RenderOutcome outcome;
  outcome.status = templarity_renderer_render(renderer, &value, &result, &error);
  if (error != nullptr) {
    auto error_info = info<templarity_error_info>();
    if (templarity_error_get_info(error, &error_info) == TEMPLARITY_STATUS_OK) {
      outcome.detail = error_info.detail;
      outcome.fallback_state = error_info.fallback_state;
      outcome.has_requirements = error_info.has_fallback_requirements != 0;
      if (error_info.fallback_requirements != nullptr) {
        auto requirements = info<templarity_requirements_info>();
        outcome.has_complete_requirements =
            templarity_fallback_requirements_get_info(error_info.fallback_requirements,
                                                      &requirements) == TEMPLARITY_STATUS_OK &&
            std::string_view(requirements.compatibility_profile.data,
                             requirements.compatibility_profile.size) == kProfile &&
            std::string_view(requirements.render_input_normalizer_identity.data,
                             requirements.render_input_normalizer_identity.size) ==
                "urn:templarity:normalizer:hft-b3a36037:none:v1:sha256:"
                "cefe34c1e00b9b58ba155772c30838354ec0aa526c7ceec6f8475e54808d308f" &&
            requirements.processor_identity.presence == TEMPLARITY_PRESENCE_NULL &&
            requirements.required_capability_bits == TEMPLARITY_CAPABILITY_STRING_CONTENT;
      }
    }
  }
  templarity_render_result_release(result);
  templarity_error_release(error);
  return outcome;
}

#if defined(TEMPLARITY_MOCK_WORKER)
volatile std::sig_atomic_t mock_render_observed = 0;

void observe_mock_render(int) { mock_render_observed = 1; }

bool wait_for_mock_render() {
  const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(2);
  while (mock_render_observed == 0) {
    if (std::chrono::steady_clock::now() >= deadline)
      return false;
    std::this_thread::yield();
  }
  return true;
}

pid_t session_process(const templarity_fallback_info &fallback) {
  if (fallback.worker_session_identity.state != TEMPLARITY_INFORMATION_AVAILABLE)
    return -1;
  const std::string_view value(fallback.worker_session_identity.value.data,
                               fallback.worker_session_identity.value.size);
  if (value.rfind("session:", 0) != 0)
    return -1;
  std::uint64_t parsed = 0;
  const auto converted = std::from_chars(value.data() + 8, value.data() + value.size(), parsed, 16);
  if (converted.ec != std::errc{} || converted.ptr != value.data() + value.size() || parsed == 0 ||
      parsed > static_cast<std::uint64_t>(std::numeric_limits<pid_t>::max()))
    return -1;
  return static_cast<pid_t>(parsed);
}

bool child_is_reaped(pid_t pid) {
  if (pid <= 0)
    return false;
  int child_status = 0;
  errno = 0;
  const pid_t result = ::waitpid(pid, &child_status, WNOHANG);
  if (result < 0 && errno == ECHILD)
    return true;
  if (result == 0) {
    (void)::kill(pid, SIGKILL);
    while (::waitpid(pid, &child_status, 0) < 0 && errno == EINTR) {
    }
  }
  return false;
}

class ThreadGate {
public:
  explicit ThreadGate(std::size_t participants) : participants_(participants) {}

  void arrive_and_wait() {
    std::unique_lock<std::mutex> lock(mutex_);
    ++arrived_;
    condition_.notify_all();
    condition_.wait(lock, [this] { return open_; });
  }

  void open_when_ready() {
    std::unique_lock<std::mutex> lock(mutex_);
    condition_.wait(lock, [this] { return arrived_ == participants_; });
    open_ = true;
    condition_.notify_all();
  }

private:
  std::mutex mutex_;
  std::condition_variable condition_;
  std::size_t participants_;
  std::size_t arrived_ = 0;
  bool open_ = false;
};

class Completion {
public:
  void publish() {
    std::lock_guard<std::mutex> lock(mutex_);
    ++count_;
    condition_.notify_all();
  }

  void wait_for_one() {
    std::unique_lock<std::mutex> lock(mutex_);
    condition_.wait(lock, [this] { return count_ != 0; });
  }

private:
  std::mutex mutex_;
  std::condition_variable condition_;
  std::size_t count_ = 0;
};

std::string mock_path(const char *mode) {
  std::string path = TEMPLARITY_MOCK_WORKER;
  path.resize(path.find_last_of("/\\") + 1);
  path += "templarity-mock-";
  path += mode;
  return path;
}

templarity_renderer *mock_renderer(const char *mode, std::uint64_t concurrent = 4,
                                   std::uint64_t queued = 2, std::uint64_t startup_ms = 500,
                                   std::uint64_t handshake_ms = 500, std::uint64_t render_ms = 1000,
                                   std::uint64_t shutdown_ms = 500) {
  const std::string path = mock_path(mode);
  auto value = config(TEMPLARITY_WORKER_EXPLICIT_EXECUTABLE, path.c_str());
  value.limits.concurrent_renders = concurrent;
  value.limits.queued_worker_requests = queued;
  value.limits.worker_startup_timeout_ms = startup_ms;
  value.limits.worker_handshake_timeout_ms = handshake_ms;
  value.limits.worker_render_timeout_ms = render_ms;
  value.limits.worker_shutdown_timeout_ms = shutdown_ms;
  templarity_renderer *renderer = nullptr;
  check(templarity_renderer_create(&value, &renderer, nullptr) == TEMPLARITY_STATUS_OK,
        "mock renderer creation succeeds");
  return renderer;
}

templarity_fallback_requirements *probe_ready(templarity_renderer *renderer, std::string &json,
                                              std::uint64_t *generation = nullptr,
                                              pid_t *worker_pid = nullptr) {
  auto render_request = request(json, TEMPLARITY_FALLBACK_ALLOW_PYTHON);
  templarity_fallback_requirements *requirements = nullptr;
  templarity_fallback_snapshot *snapshot = nullptr;
  check(templarity_renderer_create_requirements(renderer, &render_request, &requirements,
                                                nullptr) == TEMPLARITY_STATUS_OK &&
            templarity_renderer_probe_fallback(renderer, requirements, &snapshot, nullptr) ==
                TEMPLARITY_STATUS_OK,
        "mock worker probe completes");
  auto fallback = info<templarity_fallback_info>();
  check(templarity_fallback_snapshot_get_info(snapshot, &fallback) == TEMPLARITY_STATUS_OK &&
            fallback.state == TEMPLARITY_FALLBACK_STATE_READY,
        "mock worker publishes Ready");
  if (generation != nullptr)
    *generation = fallback.observation_generation;
  if (worker_pid != nullptr)
    *worker_pid = session_process(fallback);
  templarity_fallback_snapshot_release(snapshot);
  return requirements;
}
#endif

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

#if defined(TEMPLARITY_MOCK_WORKER)
void bounded_admission_tests() {
  std::string json = fixture("minimal-single-string-request.json");
  templarity_renderer *renderer = mock_renderer("render-gated", 1, 1);
  pid_t worker_pid = -1;
  auto *requirements = probe_ready(renderer, json, nullptr, &worker_pid);
  mock_render_observed = 0;
  RenderOutcome first;
  std::thread active([&] { first = render_once(renderer, json); });
  const bool active_observed = wait_for_mock_render();
  const RenderOutcome over = active_observed ? render_once(renderer, "{not-json") : RenderOutcome{};
  (void)::kill(worker_pid, SIGUSR1);
  active.join();
  check(active_observed && first.status == TEMPLARITY_STATUS_OK,
        "concurrent render exact-fit operation reaches the gated worker");
  check(over.status == TEMPLARITY_STATUS_QUEUE_SATURATED &&
            over.detail == TEMPLARITY_DETAIL_RENDER_CONCURRENCY_SATURATED,
        "concurrent render one-over fails before malformed request parsing work");
  templarity_fallback_requirements_release(requirements);
  templarity_renderer_release(renderer);

  renderer = mock_renderer("render-gated", 3, 1);
  requirements = probe_ready(renderer, json, nullptr, &worker_pid);
  mock_render_observed = 0;
  RenderOutcome queue_active;
  RenderOutcome contenders[2];
  std::thread first_worker([&] { queue_active = render_once(renderer, json); });
  const bool queue_active_observed = wait_for_mock_render();
  ThreadGate gate(2);
  Completion completion;
  std::thread contender_a([&] {
    gate.arrive_and_wait();
    contenders[0] = render_once(renderer, json);
    completion.publish();
  });
  std::thread contender_b([&] {
    gate.arrive_and_wait();
    contenders[1] = render_once(renderer, json);
    completion.publish();
  });
  gate.open_when_ready();
  completion.wait_for_one();
  (void)::kill(worker_pid, SIGUSR1);
  first_worker.join();
  contender_a.join();
  contender_b.join();
  int queue_successes = 0;
  int queue_saturations = 0;
  for (const auto &outcome : contenders) {
    if (outcome.status == TEMPLARITY_STATUS_OK)
      ++queue_successes;
    if (outcome.status == TEMPLARITY_STATUS_QUEUE_SATURATED &&
        outcome.detail == TEMPLARITY_DETAIL_WORKER_QUEUE_SATURATED)
      ++queue_saturations;
  }
  check(queue_active_observed && queue_active.status == TEMPLARITY_STATUS_OK &&
            queue_successes == 1,
        "one active and one exact-fit queued worker request drain");
  check(queue_saturations == 1,
        "simultaneous one-over worker contender fails without worker interaction");
  templarity_fallback_requirements_release(requirements);
  templarity_renderer_release(renderer);
}

void deadline_tests() {
  std::string json = fixture("minimal-single-string-request.json");
  templarity_renderer *renderer = mock_renderer("handshake-budget", 2, 1, 500, 200);
  auto render_request = request(json, TEMPLARITY_FALLBACK_ALLOW_PYTHON);
  templarity_fallback_requirements *requirements = nullptr;
  check(templarity_renderer_create_requirements(renderer, &render_request, &requirements,
                                                nullptr) == TEMPLARITY_STATUS_OK,
        "deadline probe requirements created");
  templarity_fallback_snapshot *snapshot = nullptr;
  check(templarity_renderer_probe_fallback(renderer, requirements, &snapshot, nullptr) ==
            TEMPLARITY_STATUS_OK,
        "explicit handshake timeout returns a snapshot");
  auto fallback = info<templarity_fallback_info>();
  check(templarity_fallback_snapshot_get_info(snapshot, &fallback) == TEMPLARITY_STATUS_OK &&
            fallback.state == TEMPLARITY_FALLBACK_STATE_HANDSHAKE_FAILED,
        "complete explicit handshake uses one absolute deadline");
  const pid_t handshake_pid = session_process(fallback);
  templarity_fallback_snapshot_release(snapshot);
  check(child_is_reaped(handshake_pid),
        "explicit handshake failure is terminated and reaped before probe returns");
  templarity_fallback_requirements_release(requirements);
  templarity_renderer_release(renderer);

  renderer = mock_renderer("handshake-budget", 2, 1, 500, 200);
  const RenderOutcome lazy = render_once(renderer, json);
  check(lazy.status == TEMPLARITY_STATUS_WORKER_FAILURE &&
            lazy.detail == TEMPLARITY_DETAIL_WORKER_TIMEOUT && lazy.has_complete_requirements &&
            lazy.fallback_state != TEMPLARITY_FALLBACK_STATE_READY,
        "lazy handshake expiry is requirements-scoped WorkerTimeout");
  templarity_renderer_release(renderer);

  std::string large = json;
  const std::string selected_source = "{{ messages[0].content }}";
  large.replace(large.find(selected_source), selected_source.size(), std::string(200000, 'x'));
  renderer = mock_renderer("render-budget", 2, 1, 500, 500, 200);
  pid_t worker_pid = -1;
  requirements = probe_ready(renderer, large, nullptr, &worker_pid);
  const RenderOutcome render_budget = render_once(renderer, large);
  check(render_budget.status == TEMPLARITY_STATUS_WORKER_FAILURE &&
            render_budget.detail == TEMPLARITY_DETAIL_WORKER_TIMEOUT,
        "render send and receive share one absolute deadline");
  check(child_is_reaped(worker_pid),
        "render deadline failure is terminated and reaped before render returns");
  templarity_fallback_requirements_release(requirements);
  templarity_renderer_release(renderer);

  renderer = mock_renderer("shutdown-budget", 2, 1, 500, 500, 500, 200);
  requirements = probe_ready(renderer, json, nullptr, &worker_pid);
  templarity_fallback_requirements_release(requirements);
  templarity_error *error = nullptr;
  const auto close_status = templarity_renderer_close(renderer, &error);
  auto error_info = info<templarity_error_info>();
  check(close_status == TEMPLARITY_STATUS_WORKER_FAILURE && error != nullptr &&
            templarity_error_get_info(error, &error_info) == TEMPLARITY_STATUS_OK &&
            error_info.detail == TEMPLARITY_DETAIL_WORKER_TIMEOUT,
        "shutdown send, ack, exit, and reap share one absolute deadline");
  check(child_is_reaped(worker_pid),
        "shutdown deadline failure is terminated and reaped before close returns");
  templarity_error_release(error);
  check(templarity_renderer_release(renderer) == TEMPLARITY_STATUS_OK,
        "release after an already completed failed close observes idempotent Closed");

  renderer = mock_renderer("stderr-flood", 2, 1, 500, 500, 100, 500);
  requirements = probe_ready(renderer, json, nullptr, &worker_pid);
  const auto begin = std::chrono::steady_clock::now();
  const RenderOutcome stderr_timeout = render_once(renderer, json);
  const auto elapsed = std::chrono::duration_cast<std::chrono::milliseconds>(
                           std::chrono::steady_clock::now() - begin)
                           .count();
  check(stderr_timeout.status == TEMPLARITY_STATUS_WORKER_FAILURE &&
            stderr_timeout.detail == TEMPLARITY_DETAIL_WORKER_TIMEOUT && elapsed < 1000,
        "continuous stderr cannot prevent the absolute render deadline");
  check(child_is_reaped(worker_pid),
        "continuous-stderr timeout is terminated and reaped before render returns");
  templarity_fallback_requirements_release(requirements);
  templarity_renderer_release(renderer);
}

void worker_loss_case(const char *mode, std::uint64_t render_timeout,
                      templarity_detail_code expected_detail) {
  std::string json = fixture("minimal-single-string-request.json");
  std::string second_json = fixture("named-bundle-multiturn-request.json");
  templarity_renderer *renderer = mock_renderer(mode, 2, 1, 500, 500, render_timeout, 500);
  std::uint64_t ready_generation = 0;
  pid_t worker_pid = -1;
  auto *requirements = probe_ready(renderer, json, &ready_generation, &worker_pid);
  auto *second_requirements = probe_ready(renderer, second_json);
  const RenderOutcome outcome = render_once(renderer, json);
  check(outcome.status == TEMPLARITY_STATUS_WORKER_FAILURE && outcome.detail == expected_detail &&
            outcome.fallback_state == TEMPLARITY_FALLBACK_STATE_WORKER_LOST &&
            outcome.has_requirements && outcome.has_complete_requirements,
        "lost active worker returns WorkerLost with the complete requirements tuple");
  check(child_is_reaped(worker_pid),
        "terminal render failure is terminated and reaped before render returns");
  templarity_fallback_snapshot *snapshot = nullptr;
  check(templarity_renderer_get_fallback_info(renderer, requirements, &snapshot, nullptr) ==
            TEMPLARITY_STATUS_OK,
        "non-probing lookup after worker loss succeeds");
  auto fallback = info<templarity_fallback_info>();
  check(templarity_fallback_snapshot_get_info(snapshot, &fallback) == TEMPLARITY_STATUS_OK &&
            fallback.state == TEMPLARITY_FALLBACK_STATE_WORKER_LOST &&
            fallback.observation_generation > ready_generation,
        "Ready observation is atomically replaced by WorkerLost");
  const std::string lost_session(fallback.worker_session_identity.value.data,
                                 fallback.worker_session_identity.value.size);
  const std::uint64_t loss_generation = fallback.observation_generation;
  templarity_fallback_snapshot_release(snapshot);
  snapshot = nullptr;
  check(templarity_renderer_get_fallback_info(renderer, second_requirements, &snapshot, nullptr) ==
            TEMPLARITY_STATUS_OK,
        "second non-probing lookup after worker loss succeeds");
  fallback = info<templarity_fallback_info>();
  check(templarity_fallback_snapshot_get_info(snapshot, &fallback) == TEMPLARITY_STATUS_OK &&
            fallback.state == TEMPLARITY_FALLBACK_STATE_WORKER_LOST &&
            fallback.observation_generation == loss_generation,
        "all Ready observations for one session share one WorkerLost generation");
  templarity_fallback_snapshot_release(snapshot);
  if (std::string_view(mode) == "render-eof") {
    snapshot = nullptr;
    check(templarity_renderer_probe_fallback(renderer, requirements, &snapshot, nullptr) ==
              TEMPLARITY_STATUS_OK,
          "later explicit probe may start a replacement session");
    fallback = info<templarity_fallback_info>();
    check(templarity_fallback_snapshot_get_info(snapshot, &fallback) == TEMPLARITY_STATUS_OK &&
              fallback.state == TEMPLARITY_FALLBACK_STATE_READY &&
              std::string(fallback.worker_session_identity.value.data,
                          fallback.worker_session_identity.value.size) != lost_session,
          "replacement readiness uses a distinct worker session");
    templarity_fallback_snapshot_release(snapshot);
  }
  templarity_fallback_requirements_release(second_requirements);
  templarity_fallback_requirements_release(requirements);
  templarity_renderer_release(renderer);
}

void worker_loss_and_result_tests() {
  worker_loss_case("render-eof", 500, TEMPLARITY_DETAIL_WORKER_LOST);
  worker_loss_case("render-invalid", 500, TEMPLARITY_DETAIL_WORKER_INVALID_RESPONSE);
  worker_loss_case("render-timeout", 80, TEMPLARITY_DETAIL_WORKER_TIMEOUT);
  worker_loss_case("mode-nonnull", 500, TEMPLARITY_DETAIL_WORKER_INVALID_RESPONSE);
  worker_loss_case("mode-one-over", 500, TEMPLARITY_DETAIL_WORKER_INVALID_RESPONSE);

  std::string json = fixture("minimal-single-string-request.json");
  templarity_renderer *renderer = mock_renderer("render-gated", 3, 1, 500, 500, 1000, 500);
  pid_t worker_pid = -1;
  auto *requirements = probe_ready(renderer, json, nullptr, &worker_pid);
  mock_render_observed = 0;
  RenderOutcome active_timeout;
  RenderOutcome contenders[2];
  std::thread active([&] { active_timeout = render_once(renderer, json); });
  const bool active_observed = wait_for_mock_render();
  ThreadGate gate(2);
  Completion completion;
  std::thread contender_a([&] {
    gate.arrive_and_wait();
    contenders[0] = render_once(renderer, json);
    completion.publish();
  });
  std::thread contender_b([&] {
    gate.arrive_and_wait();
    contenders[1] = render_once(renderer, json);
    completion.publish();
  });
  gate.open_when_ready();
  completion.wait_for_one();
  active.join();
  contender_a.join();
  contender_b.join();
  int lost = 0;
  int saturated = 0;
  for (const auto &outcome : contenders) {
    if (outcome.status == TEMPLARITY_STATUS_WORKER_FAILURE &&
        outcome.detail == TEMPLARITY_DETAIL_WORKER_LOST && outcome.has_complete_requirements &&
        outcome.fallback_state == TEMPLARITY_FALLBACK_STATE_WORKER_LOST)
      ++lost;
    if (outcome.status == TEMPLARITY_STATUS_QUEUE_SATURATED &&
        outcome.detail == TEMPLARITY_DETAIL_WORKER_QUEUE_SATURATED)
      ++saturated;
  }
  check(active_observed && active_timeout.status == TEMPLARITY_STATUS_WORKER_FAILURE &&
            active_timeout.detail == TEMPLARITY_DETAIL_WORKER_TIMEOUT && lost == 1 &&
            saturated == 1,
        "one gated timeout fails exactly one queued request without retry");
  check(child_is_reaped(worker_pid),
        "active timeout is terminated and reaped before queued settlement");
  templarity_fallback_requirements_release(requirements);
  templarity_renderer_release(renderer);

  renderer = mock_renderer("shutdown-eof");
  requirements = probe_ready(renderer, json);
  templarity_fallback_requirements_release(requirements);
  check(templarity_renderer_release(renderer) == TEMPLARITY_STATUS_WORKER_FAILURE,
        "renderer release returns the initiating shutdown failure status");
}

class GroupedNumbers final : public std::numpunct<char> {
protected:
  char do_thousands_sep() const override { return '~'; }
  std::string do_grouping() const override { return "\3"; }
};

void locale_neutral_protocol_test() {
  const std::locale prior = std::locale();
  std::locale::global(std::locale(prior, new GroupedNumbers));
  std::string json = fixture("minimal-single-string-request.json");
  templarity_renderer *renderer = mock_renderer("normal");
  auto *requirements = probe_ready(renderer, json);
  bool renders_ok = true;
  for (int index = 0; index < 1000; ++index)
    renders_ok = render_once(renderer, json).status == TEMPLARITY_STATUS_OK && renders_ok;
  templarity_fallback_requirements_release(requirements);
  const auto release_status = templarity_renderer_release(renderer);
  std::locale::global(prior);
  check(renders_ok && release_status == TEMPLARITY_STATUS_OK,
        "limits and four-digit request IDs ignore the C++ global locale");
}
#endif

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
#if defined(TEMPLARITY_MOCK_WORKER)
  const auto prior_sigusr2 = std::signal(SIGUSR2, observe_mock_render);
  check(prior_sigusr2 != SIG_ERR, "mock render synchronization signal installs");
  bounded_admission_tests();
  deadline_tests();
  worker_loss_and_result_tests();
  locale_neutral_protocol_test();
  (void)std::signal(SIGUSR2, prior_sigusr2);
#endif
#if defined(TEMPLARITY_TEST_WORKER_EXECUTABLE)
  worker_end_to_end();
#endif
  if (failures != 0)
    return 1;
  std::cout << "PASS: ABI tests\n";
  return 0;
}
