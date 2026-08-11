#include <templarity/templarity.h>

#include <stdint.h>
#include <string.h>

#if defined(TEMPLARITY_EXPECT_SHARED_USE) && !defined(TEMPLARITY_SHARED_USE)
#error "shared C consumer did not receive TEMPLARITY_SHARED_USE"
#endif
#if defined(TEMPLARITY_EXPECT_STATIC_USE) && defined(TEMPLARITY_SHARED_USE)
#error "static C consumer unexpectedly received TEMPLARITY_SHARED_USE"
#endif

static const char kProfile[] = "hf-transformers-b3a36037-cpython314-jinja316-v1";
static const char kRegistryIdentity[] =
    "urn:templarity:registry:sha256:"
    "ce33a8757671c2146cb41e8471d317de5a8ae2b6d208a5b0fbf5db0bf9ca769a";
static const char kRequestJson[] =
    "{\"schema\":\"templarity.render-request.v1\",\"template\":{"
    "\"owner\":\"tokenizer\",\"bundle\":{\"kind\":\"single\",\"source\":"
    "\"{{ messages[0].content }}\"},\"selection\":{\"mode\":"
    "\"profile_default\"}},\"render_input_normalizer_identity\":"
    "\"urn:templarity:normalizer:hft-b3a36037:none:v1:sha256:"
    "cefe34c1e00b9b58ba155772c30838354ec0aa526c7ceec6f8475e54808d308f\","
    "\"processor_identity\":null,\"messages\":[{\"role\":\"user\","
    "\"content\":\"Hello\"}],\"special_tokens\":[],\"tokenizer_identity\":"
    "\"urn:templarity:tokenizer:sha256:"
    "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\","
    "\"options\":{}}";

static int view_equals(templarity_string_view view, const char *expected) {
  const size_t size = strlen(expected);
  return view.size == size && view.data != NULL && memcmp(view.data, expected, size) == 0;
}

int main(void) {
  templarity_renderer_config config = {0};
  templarity_renderer *const renderer_sentinel = (templarity_renderer *)(uintptr_t)1;
  templarity_error *const error_sentinel = (templarity_error *)(uintptr_t)1;
  templarity_render_result *const result_sentinel = (templarity_render_result *)(uintptr_t)1;
  templarity_fallback_requirements *const requirements_sentinel =
      (templarity_fallback_requirements *)(uintptr_t)1;
  templarity_fallback_snapshot *const snapshot_sentinel =
      (templarity_fallback_snapshot *)(uintptr_t)1;
  templarity_renderer *renderer = renderer_sentinel;
  templarity_error *error = error_sentinel;
  templarity_render_result *result = result_sentinel;
  templarity_fallback_requirements *requirements = requirements_sentinel;
  templarity_fallback_snapshot *snapshot = snapshot_sentinel;
  templarity_status_code status;
  int failure = 0;

  config.struct_size = sizeof(config);
  config.abi_version = TEMPLARITY_ABI_VERSION;
  config.worker_discovery = TEMPLARITY_WORKER_DISABLED;
  config.registry_source = TEMPLARITY_REGISTRY_PROJECT_DEFAULT;
  config.limits.struct_size = sizeof(config.limits);
  config.limits.abi_version = TEMPLARITY_ABI_VERSION;

  status = templarity_renderer_create(&config, &renderer, &error);
  if (status != TEMPLARITY_STATUS_OK || renderer == NULL || error != NULL) {
    if (error != NULL && error != error_sentinel) {
      templarity_error_release(error);
    }
    if (renderer != NULL && renderer != renderer_sentinel) {
      (void)templarity_renderer_release(renderer);
    }
    return 1;
  }

  {
    templarity_render_request request = {0};
    templarity_requirements_info requirements_info = {0};
    templarity_fallback_info fallback_info = {0};
    const templarity_fallback_requirements *borrowed_requirements = requirements_sentinel;
    request.struct_size = sizeof(request);
    request.abi_version = TEMPLARITY_ABI_VERSION;
    request.request_json.data = kRequestJson;
    request.request_json.size = sizeof(kRequestJson) - 1;
    request.compatibility_profile.data = kProfile;
    request.compatibility_profile.size = sizeof(kProfile) - 1;
    request.fallback_policy = TEMPLARITY_FALLBACK_NATIVE_ONLY;

    error = error_sentinel;
    status = templarity_renderer_create_requirements(renderer, &request, &requirements, &error);
    if (status != TEMPLARITY_STATUS_OK || requirements == NULL || error != NULL) {
      failure = 1;
      if (error != NULL && error != error_sentinel) {
        templarity_error_release(error);
      }
      error = error_sentinel;
    } else {
      requirements_info.struct_size = sizeof(requirements_info);
      requirements_info.abi_version = TEMPLARITY_ABI_VERSION;
      if (templarity_fallback_requirements_get_info(requirements, &requirements_info) !=
              TEMPLARITY_STATUS_OK ||
          !view_equals(requirements_info.compatibility_profile, kProfile) ||
          requirements_info.processor_identity.presence != TEMPLARITY_PRESENCE_NULL ||
          requirements_info.required_capability_bits != TEMPLARITY_CAPABILITY_STRING_CONTENT) {
        failure = 1;
      }
    }

    if (requirements != NULL && requirements != requirements_sentinel) {
      error = error_sentinel;
      status = templarity_renderer_get_fallback_info(renderer, requirements, &snapshot, &error);
      if (status != TEMPLARITY_STATUS_OK || snapshot == NULL || error != NULL) {
        failure = 1;
        if (error != NULL && error != error_sentinel) {
          templarity_error_release(error);
        }
        error = error_sentinel;
      } else {
        fallback_info.struct_size = sizeof(fallback_info);
        fallback_info.abi_version = TEMPLARITY_ABI_VERSION;
        if (templarity_fallback_snapshot_get_info(snapshot, &fallback_info) !=
                TEMPLARITY_STATUS_OK ||
            fallback_info.state != TEMPLARITY_FALLBACK_STATE_UNKNOWN ||
            fallback_info.observation_generation != 0 ||
            templarity_fallback_snapshot_get_requirements(snapshot, &borrowed_requirements) !=
                TEMPLARITY_STATUS_OK ||
            borrowed_requirements == NULL) {
          failure = 1;
        }
      }
    }
    if (snapshot != NULL && snapshot != snapshot_sentinel) {
      templarity_fallback_snapshot_release(snapshot);
    }
    if (requirements != NULL && requirements != requirements_sentinel) {
      templarity_fallback_requirements_release(requirements);
    }
  }

  {
    templarity_render_request request = {0};
    templarity_error_info info = {0};
    request.struct_size = sizeof(request);
    request.abi_version = TEMPLARITY_ABI_VERSION;
    request.request_json.data = kRequestJson;
    request.request_json.size = sizeof(kRequestJson) - 1;
    request.compatibility_profile.data = kProfile;
    request.compatibility_profile.size = sizeof(kProfile) - 1;
    request.fallback_policy = TEMPLARITY_FALLBACK_NATIVE_ONLY;

    status = templarity_renderer_render(renderer, &request, &result, &error);
    if (status != TEMPLARITY_STATUS_UNSUPPORTED_TEMPLATE || result != NULL || error == NULL) {
      failure = 1;
    } else {
      info.struct_size = sizeof(info);
      info.abi_version = TEMPLARITY_ABI_VERSION;
      if (templarity_error_get_info(error, &info) != TEMPLARITY_STATUS_OK ||
          info.status != TEMPLARITY_STATUS_UNSUPPORTED_TEMPLATE ||
          info.detail != TEMPLARITY_DETAIL_UNSUPPORTED_TEMPLATE ||
          info.registry_semantic_identity.state != TEMPLARITY_INFORMATION_AVAILABLE ||
          !view_equals(info.registry_semantic_identity.value, kRegistryIdentity)) {
        failure = 1;
      }
    }
  }

  if (result != NULL && result != result_sentinel) {
    templarity_render_result_release(result);
  }
  if (error != NULL && error != error_sentinel) {
    templarity_error_release(error);
  }
  error = error_sentinel;
  status = templarity_renderer_close(renderer, &error);
  if (status != TEMPLARITY_STATUS_OK || error != NULL) {
    failure = 1;
    if (error != NULL && error != error_sentinel) {
      templarity_error_release(error);
    }
  }
  if (templarity_renderer_release(renderer) != TEMPLARITY_STATUS_OK) {
    failure = 1;
  }
  return failure;
}
