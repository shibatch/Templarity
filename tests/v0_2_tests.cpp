#include <templarity/templarity_v0_2.h>

#include <cassert>
#include <cstdint>
#include <cstring>
#include <string>

namespace {

templarity_v0_2_byte_view view(const char *value) {
  return {reinterpret_cast<const std::uint8_t *>(value), std::strlen(value)};
}

templarity_v0_2_renderer *renderer(const char *root) {
  templarity_v0_2_renderer_config config{};
  config.struct_size = sizeof(config);
  config.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
  if (root != nullptr) {
    config.managed_fallback_root.state = TEMPLARITY_V0_2_VIEW_PRESENT;
    config.managed_fallback_root.value = view(root);
  }
  templarity_v0_2_renderer *result = nullptr;
  assert(templarity_v0_2_renderer_create(&config, &result) == TEMPLARITY_V0_2_INVOKE_OK);
  assert(result != nullptr);
  return result;
}

templarity_v0_2_render_request request(const char *operation, const char *source,
                                       const char *context,
                                       templarity_v0_2_fallback_policy policy) {
  templarity_v0_2_render_request value{};
  value.struct_size = sizeof(value);
  value.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
  value.operation_id = view(operation);
  value.template_kind = TEMPLARITY_V0_2_TEMPLATE_SINGLE;
  value.template_source = view(source);
  value.context_json = view(context);
  value.add_generation_prompt = TEMPLARITY_V0_2_NULLABLE_BOOL_ABSENT;
  value.continuation = TEMPLARITY_V0_2_CONTINUATION_ABSENT;
  value.track_generation = TEMPLARITY_V0_2_OPTIONAL_BOOL_FALSE;
  value.add_special_tokens = TEMPLARITY_V0_2_FALSE;
  value.fallback_policy = policy;
  value.tokenizer_identity = view("tokenizer:test");
  value.operation_timeout_ms = 5000;
  return value;
}

void expect_failure(templarity_v0_2_renderer *owner, templarity_v0_2_render_request &input,
                    templarity_v0_2_logical_category category,
                    templarity_v0_2_logical_detail detail) {
  templarity_v0_2_result *result = reinterpret_cast<templarity_v0_2_result *>(1);
  templarity_v0_2_logical_failure *failure = nullptr;
  assert(templarity_v0_2_renderer_render(owner, &input, &result, &failure) ==
         TEMPLARITY_V0_2_INVOKE_LOGICAL_FAILURE);
  assert(result == nullptr && failure != nullptr);
  templarity_v0_2_logical_failure_info info{};
  info.struct_size = sizeof(info);
  info.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
  assert(templarity_v0_2_logical_failure_get_info(failure, &info) == TEMPLARITY_V0_2_INVOKE_OK);
  assert(info.category == category && info.detail == detail);
  templarity_v0_2_logical_failure_release(failure);
}

} // namespace

int main() {
  auto *native = renderer(nullptr);
  auto native_request =
      request("native", "{{ value }}", "{\"value\":\"x\"}", TEMPLARITY_V0_2_NATIVE_ONLY);
  expect_failure(native, native_request, TEMPLARITY_V0_2_CATEGORY_FALLBACK_DISABLED,
                 TEMPLARITY_V0_2_DETAIL_DISABLED_BY_POLICY);
  for (const char *context : {"{\"value\":1.0}", "{\"value\":-0.0}",
                              "{\"value\":1e-7}", "{\"value\":1E+2}"}) {
    auto finite = request("finite", "{{ value }}", context, TEMPLARITY_V0_2_NATIVE_ONLY);
    expect_failure(native, finite, TEMPLARITY_V0_2_CATEGORY_FALLBACK_DISABLED,
                   TEMPLARITY_V0_2_DETAIL_DISABLED_BY_POLICY);
  }
  for (const char *context : {"{\"value\":-0}", "{\"value\":1e309}",
                              "{\"value\":1e-4000}"}) {
    auto excluded = request("excluded", "{{ value }}", context, TEMPLARITY_V0_2_NATIVE_ONLY);
    expect_failure(native, excluded, TEMPLARITY_V0_2_CATEGORY_INVALID_REQUEST,
                   TEMPLARITY_V0_2_DETAIL_INVALID_NUMBER);
  }
  assert(templarity_v0_2_renderer_release(native) == TEMPLARITY_V0_2_INVOKE_OK);

#if defined(TEMPLARITY_V0_2_TEST_MANAGED_ROOT)
  auto *fallback = renderer(TEMPLARITY_V0_2_TEST_MANAGED_ROOT);
  auto first =
      request("first", "Hello {{ name }}!", "{\"name\":\"世界\"}", TEMPLARITY_V0_2_ALLOW_PYTHON);
  templarity_v0_2_result *result = nullptr;
  templarity_v0_2_logical_failure *failure = nullptr;
  assert(templarity_v0_2_renderer_render(fallback, &first, &result, &failure) ==
         TEMPLARITY_V0_2_INVOKE_OK);
  assert(result != nullptr && failure == nullptr);
  templarity_v0_2_result_info info{};
  info.struct_size = sizeof(info);
  info.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
  assert(templarity_v0_2_result_get_info(result, &info) == TEMPLARITY_V0_2_INVOKE_OK);
  assert(std::string(reinterpret_cast<const char *>(info.rendered_utf8.data),
                     info.rendered_utf8.size) == "Hello 世界!");
  assert(info.backend == TEMPLARITY_V0_2_BACKEND_PYTHON_FALLBACK);
  templarity_v0_2_result_release(result);

  auto numbers = request("numbers", "{{ a }}|{{ b }}|{{ c }}|{{ d }}",
                         "{\"a\":1.0,\"b\":-0.0,\"c\":1e-7,\"d\":1.2300}",
                         TEMPLARITY_V0_2_ALLOW_PYTHON);
  assert(templarity_v0_2_renderer_render(fallback, &numbers, &result, &failure) ==
         TEMPLARITY_V0_2_INVOKE_OK);
  info = {};
  info.struct_size = sizeof(info);
  info.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
  assert(templarity_v0_2_result_get_info(result, &info) == TEMPLARITY_V0_2_INVOKE_OK);
  assert(std::string(reinterpret_cast<const char *>(info.rendered_utf8.data),
                     info.rendered_utf8.size) == "1.0|-0.0|1e-07|1.23");
  templarity_v0_2_result_release(result);

  auto controlled =
      request("controlled", "{{ raise_exception('stop') }}", "{}", TEMPLARITY_V0_2_ALLOW_PYTHON);
  expect_failure(fallback, controlled, TEMPLARITY_V0_2_CATEGORY_TEMPLATE_CONTROLLED,
                 TEMPLARITY_V0_2_DETAIL_RAISED_BY_TEMPLATE);

  auto second =
      request("second", "{% generation %}é{% endgeneration %}", "{}", TEMPLARITY_V0_2_ALLOW_PYTHON);
  second.track_generation = TEMPLARITY_V0_2_OPTIONAL_BOOL_TRUE;
  assert(templarity_v0_2_renderer_render(fallback, &second, &result, &failure) ==
         TEMPLARITY_V0_2_INVOKE_OK);
  info = {};
  info.struct_size = sizeof(info);
  info.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
  assert(templarity_v0_2_result_get_info(result, &info) == TEMPLARITY_V0_2_INVOKE_OK);
  assert(info.generation_spans.count == 1);
  assert(info.generation_spans.data[0].start_byte == 0 &&
         info.generation_spans.data[0].end_byte == 2);
  templarity_v0_2_result_release(result);
  assert(templarity_v0_2_renderer_release(fallback) == TEMPLARITY_V0_2_INVOKE_OK);
#endif
  return 0;
}
