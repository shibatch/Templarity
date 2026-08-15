#include <templarity/templarity_v0_2.h>

#include <cassert>
#include <cstdint>
#include <cstring>
#include <string>
#include <thread>
#include <vector>

namespace {

templarity_v0_2_byte_view view(const std::string &value) {
  return {reinterpret_cast<const std::uint8_t *>(value.data()), value.size()};
}

templarity_v0_2_renderer *renderer(const char *root) {
  templarity_v0_2_renderer_config config{};
  config.struct_size = sizeof(config);
  config.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
  std::string retained;
  if (root != nullptr) {
    retained = root;
    config.managed_fallback_root.state = TEMPLARITY_V0_2_VIEW_PRESENT;
    config.managed_fallback_root.value = view(retained);
  }
  templarity_v0_2_renderer *result = nullptr;
  assert(templarity_v0_2_renderer_create(&config, &result) == TEMPLARITY_V0_2_INVOKE_OK);
  return result;
}

struct Input {
  std::string operation;
  std::string source;
  std::string context;
  std::string tokenizer = "tokenizer:lifecycle";
  templarity_v0_2_render_request request{};

  Input(std::string operation_value, std::string source_value, std::string context_value)
      : operation(std::move(operation_value)), source(std::move(source_value)),
        context(std::move(context_value)) {
    request.struct_size = sizeof(request);
    request.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
    request.operation_id = view(operation);
    request.template_kind = TEMPLARITY_V0_2_TEMPLATE_SINGLE;
    request.template_source = view(source);
    request.context_json = view(context);
    request.add_generation_prompt = TEMPLARITY_V0_2_NULLABLE_BOOL_ABSENT;
    request.continuation = TEMPLARITY_V0_2_CONTINUATION_ABSENT;
    request.track_generation = TEMPLARITY_V0_2_OPTIONAL_BOOL_FALSE;
    request.add_special_tokens = TEMPLARITY_V0_2_FALSE;
    request.fallback_policy = TEMPLARITY_V0_2_ALLOW_PYTHON;
    request.tokenizer_identity = view(tokenizer);
    request.operation_timeout_ms = 10000;
  }
};

std::string rendered(templarity_v0_2_result *result) {
  templarity_v0_2_result_info info{};
  info.struct_size = sizeof(info);
  info.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
  assert(templarity_v0_2_result_get_info(result, &info) == TEMPLARITY_V0_2_INVOKE_OK);
  return {reinterpret_cast<const char *>(info.rendered_utf8.data), info.rendered_utf8.size};
}

void render_success(templarity_v0_2_renderer *owner, Input &input, const std::string &expected) {
  templarity_v0_2_result *result = nullptr;
  templarity_v0_2_logical_failure *failure = nullptr;
  assert(templarity_v0_2_renderer_render(owner, &input.request, &result, &failure) ==
         TEMPLARITY_V0_2_INVOKE_OK);
  assert(result != nullptr && failure == nullptr && rendered(result) == expected);
  templarity_v0_2_result_release(result);
}

} // namespace

int main() {
  auto *native = renderer(nullptr);
  assert(templarity_v0_2_renderer_close(native) == TEMPLARITY_V0_2_INVOKE_OK);
  assert(templarity_v0_2_renderer_release(native) == TEMPLARITY_V0_2_INVOKE_OK);

#if defined(TEMPLARITY_V0_2_TEST_MANAGED_ROOT)
  auto *first = renderer(TEMPLARITY_V0_2_TEST_MANAGED_ROOT);
  auto *second = renderer(TEMPLARITY_V0_2_TEST_MANAGED_ROOT);
  Input warm_first("warm-first", "{{ value }}", "{\"value\":1}");
  Input warm_second("warm-second", "{{ value }}", "{\"value\":2}");
  render_success(first, warm_first, "1");
  render_success(second, warm_second, "2");

  constexpr std::size_t count = 8;
  std::vector<Input> inputs;
  inputs.reserve(count);
  for (std::size_t index = 0; index < count; ++index) {
    inputs.emplace_back("concurrent-" + std::to_string(index), "{{ value }}",
                        "{\"value\":" + std::to_string(index) + "}");
  }
  std::vector<std::thread> threads;
  for (std::size_t index = 0; index < count; ++index) {
    threads.emplace_back([&, index] {
      render_success(first, inputs[index], std::to_string(index));
    });
  }
  for (auto &thread : threads)
    thread.join();

  templarity_v0_2_invocation_status close_status[4]{};
  threads.clear();
  for (std::size_t index = 0; index < 4; ++index) {
    threads.emplace_back(
        [&, index] { close_status[index] = templarity_v0_2_renderer_close(first); });
  }
  for (auto &thread : threads)
    thread.join();
  for (auto status : close_status)
    assert(status == TEMPLARITY_V0_2_INVOKE_OK);
  assert(templarity_v0_2_renderer_release(first) == TEMPLARITY_V0_2_INVOKE_OK);
  assert(templarity_v0_2_renderer_release(second) == TEMPLARITY_V0_2_INVOKE_OK);
#endif
  return 0;
}
