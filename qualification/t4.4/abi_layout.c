#include <templarity/templarity.h>

#include <stddef.h>
#include <stdint.h>

#define CHECK_VALUE(name, value) _Static_assert((name) == (value), #name " changed")
#define CHECK_LAYOUT(type, expected_size, expected_alignment)                                      \
  _Static_assert(sizeof(type) == (expected_size), #type " size changed");                          \
  _Static_assert(_Alignof(type) == (expected_alignment), #type " alignment changed")
#define CHECK_OFFSET(type, member, expected)                                                       \
  _Static_assert(offsetof(type, member) == (expected), #type "." #member " offset changed")
#define CHECK_ALIAS_WIDTH(type) _Static_assert(sizeof(type) == 4, #type " width changed")
#define CHECK_SIGNATURE(function, type)                                                            \
  _Static_assert(_Generic(&(function), type: 1, default: 0), #function " signature changed")

#if !defined(__linux__) || !defined(__x86_64__) || UINTPTR_MAX != UINT64_MAX
#error "T4.4 ABI layout evidence is defined for Linux x86_64"
#endif

typedef templarity_status_code(TEMPLARITY_CALL *renderer_create_signature)(
    const templarity_renderer_config *, templarity_renderer **, templarity_error **);
typedef templarity_status_code(TEMPLARITY_CALL *renderer_close_signature)(templarity_renderer *,
                                                                          templarity_error **);
typedef templarity_status_code(TEMPLARITY_CALL *renderer_release_signature)(templarity_renderer *);
typedef templarity_status_code(TEMPLARITY_CALL *renderer_create_requirements_signature)(
    const templarity_renderer *, const templarity_render_request *,
    templarity_fallback_requirements **, templarity_error **);
typedef templarity_status_code(TEMPLARITY_CALL *fallback_requirements_get_info_signature)(
    const templarity_fallback_requirements *, templarity_requirements_info *);
typedef void(TEMPLARITY_CALL *fallback_requirements_release_signature)(
    templarity_fallback_requirements *);
typedef templarity_status_code(TEMPLARITY_CALL *renderer_probe_fallback_signature)(
    templarity_renderer *, const templarity_fallback_requirements *,
    templarity_fallback_snapshot **, templarity_error **);
typedef templarity_status_code(TEMPLARITY_CALL *renderer_get_fallback_info_signature)(
    const templarity_renderer *, const templarity_fallback_requirements *,
    templarity_fallback_snapshot **, templarity_error **);
typedef templarity_status_code(TEMPLARITY_CALL *fallback_snapshot_get_info_signature)(
    const templarity_fallback_snapshot *, templarity_fallback_info *);
typedef templarity_status_code(TEMPLARITY_CALL *fallback_snapshot_get_requirements_signature)(
    const templarity_fallback_snapshot *, const templarity_fallback_requirements **);
typedef void(TEMPLARITY_CALL *fallback_snapshot_release_signature)(templarity_fallback_snapshot *);
typedef templarity_status_code(TEMPLARITY_CALL *renderer_render_signature)(
    templarity_renderer *, const templarity_render_request *, templarity_render_result **,
    templarity_error **);
typedef templarity_status_code(TEMPLARITY_CALL *render_result_get_info_signature)(
    const templarity_render_result *, templarity_render_result_info *);
typedef void(TEMPLARITY_CALL *render_result_release_signature)(templarity_render_result *);
typedef templarity_status_code(TEMPLARITY_CALL *error_get_info_signature)(const templarity_error *,
                                                                          templarity_error_info *);
typedef void(TEMPLARITY_CALL *error_release_signature)(templarity_error *);

CHECK_SIGNATURE(templarity_renderer_create, renderer_create_signature);
CHECK_SIGNATURE(templarity_renderer_close, renderer_close_signature);
CHECK_SIGNATURE(templarity_renderer_release, renderer_release_signature);
CHECK_SIGNATURE(templarity_renderer_create_requirements, renderer_create_requirements_signature);
CHECK_SIGNATURE(templarity_fallback_requirements_get_info,
                fallback_requirements_get_info_signature);
CHECK_SIGNATURE(templarity_fallback_requirements_release, fallback_requirements_release_signature);
CHECK_SIGNATURE(templarity_renderer_probe_fallback, renderer_probe_fallback_signature);
CHECK_SIGNATURE(templarity_renderer_get_fallback_info, renderer_get_fallback_info_signature);
CHECK_SIGNATURE(templarity_fallback_snapshot_get_info, fallback_snapshot_get_info_signature);
CHECK_SIGNATURE(templarity_fallback_snapshot_get_requirements,
                fallback_snapshot_get_requirements_signature);
CHECK_SIGNATURE(templarity_fallback_snapshot_release, fallback_snapshot_release_signature);
CHECK_SIGNATURE(templarity_renderer_render, renderer_render_signature);
CHECK_SIGNATURE(templarity_render_result_get_info, render_result_get_info_signature);
CHECK_SIGNATURE(templarity_render_result_release, render_result_release_signature);
CHECK_SIGNATURE(templarity_error_get_info, error_get_info_signature);
CHECK_SIGNATURE(templarity_error_release, error_release_signature);

CHECK_VALUE(TEMPLARITY_API_VERSION, UINT32_C(1));
CHECK_VALUE(TEMPLARITY_ABI_VERSION, UINT32_C(1));
CHECK_VALUE(TEMPLARITY_CAPABILITY_ALL_KNOWN, UINT64_C(0x003fffff));

CHECK_VALUE(TEMPLARITY_STATUS_OK, 0);
CHECK_VALUE(TEMPLARITY_STATUS_INVALID_ARGUMENT, 1);
CHECK_VALUE(TEMPLARITY_STATUS_INVALID_UTF8, 2);
CHECK_VALUE(TEMPLARITY_STATUS_INVALID_REQUEST, 3);
CHECK_VALUE(TEMPLARITY_STATUS_RESOURCE_LIMIT, 4);
CHECK_VALUE(TEMPLARITY_STATUS_UNSUPPORTED_PROFILE, 5);
CHECK_VALUE(TEMPLARITY_STATUS_UNSUPPORTED_TEMPLATE, 6);
CHECK_VALUE(TEMPLARITY_STATUS_UNSUPPORTED_NORMALIZER, 7);
CHECK_VALUE(TEMPLARITY_STATUS_UNSUPPORTED_PROCESSOR, 8);
CHECK_VALUE(TEMPLARITY_STATUS_UNSUPPORTED_CAPABILITY, 9);
CHECK_VALUE(TEMPLARITY_STATUS_MISSING_TEMPLATE, 10);
CHECK_VALUE(TEMPLARITY_STATUS_AMBIGUOUS_TEMPLATE, 11);
CHECK_VALUE(TEMPLARITY_STATUS_MISSING_VARIABLE, 12);
CHECK_VALUE(TEMPLARITY_STATUS_NATIVE_FORMATTER_FAILURE, 13);
CHECK_VALUE(TEMPLARITY_STATUS_FALLBACK_DISABLED, 14);
CHECK_VALUE(TEMPLARITY_STATUS_FALLBACK_UNAVAILABLE, 15);
CHECK_VALUE(TEMPLARITY_STATUS_TEMPLATE_FAILURE, 16);
CHECK_VALUE(TEMPLARITY_STATUS_WORKER_FAILURE, 17);
CHECK_VALUE(TEMPLARITY_STATUS_INCOMPATIBLE_REGISTRY, 18);
CHECK_VALUE(TEMPLARITY_STATUS_QUEUE_SATURATED, 19);
CHECK_VALUE(TEMPLARITY_STATUS_RENDERER_CLOSED, 20);
CHECK_VALUE(TEMPLARITY_STATUS_CONFORMANCE_MISMATCH, 21);
CHECK_VALUE(TEMPLARITY_STATUS_OUT_OF_MEMORY, 22);
CHECK_VALUE(TEMPLARITY_STATUS_INTERNAL_FAILURE, 23);

CHECK_VALUE(TEMPLARITY_DETAIL_NONE, 0);
CHECK_VALUE(TEMPLARITY_DETAIL_NULL_POINTER, 1);
CHECK_VALUE(TEMPLARITY_DETAIL_STRUCT_TOO_SMALL, 2);
CHECK_VALUE(TEMPLARITY_DETAIL_UNSUPPORTED_ABI_VERSION, 3);
CHECK_VALUE(TEMPLARITY_DETAIL_UNKNOWN_ENUM, 4);
CHECK_VALUE(TEMPLARITY_DETAIL_RESERVED_NONZERO, 5);
CHECK_VALUE(TEMPLARITY_DETAIL_INVALID_STRING_VIEW, 6);
CHECK_VALUE(TEMPLARITY_DETAIL_UNKNOWN_CAPABILITY_BITS, 7);
CHECK_VALUE(TEMPLARITY_DETAIL_INVALID_LIMIT_CONFIGURATION, 8);
CHECK_VALUE(TEMPLARITY_DETAIL_INVALID_UTF8, 19);
CHECK_VALUE(TEMPLARITY_DETAIL_JSON_SYNTAX, 20);
CHECK_VALUE(TEMPLARITY_DETAIL_JSON_DUPLICATE_KEY, 21);
CHECK_VALUE(TEMPLARITY_DETAIL_JSON_LEXICAL_NUMBER, 22);
CHECK_VALUE(TEMPLARITY_DETAIL_JSON_NUMBER_RANGE, 23);
CHECK_VALUE(TEMPLARITY_DETAIL_REQUEST_SCHEMA, 24);
CHECK_VALUE(TEMPLARITY_DETAIL_REQUEST_SEMANTIC, 25);
CHECK_VALUE(TEMPLARITY_DETAIL_TEMPLATE_MISSING_DEFAULT, 40);
CHECK_VALUE(TEMPLARITY_DETAIL_TEMPLATE_MISSING_NAMED, 41);
CHECK_VALUE(TEMPLARITY_DETAIL_TEMPLATE_AMBIGUOUS, 42);
CHECK_VALUE(TEMPLARITY_DETAIL_TEMPLATE_UNSUPPORTED_SYNTAX, 43);
CHECK_VALUE(TEMPLARITY_DETAIL_TEMPLATE_MISSING_VARIABLE, 44);
CHECK_VALUE(TEMPLARITY_DETAIL_NATIVE_INVARIANT, 45);
CHECK_VALUE(TEMPLARITY_DETAIL_UNSUPPORTED_PROFILE, 60);
CHECK_VALUE(TEMPLARITY_DETAIL_UNSUPPORTED_TEMPLATE, 61);
CHECK_VALUE(TEMPLARITY_DETAIL_UNSUPPORTED_NORMALIZER, 62);
CHECK_VALUE(TEMPLARITY_DETAIL_UNSUPPORTED_PROCESSOR, 63);
CHECK_VALUE(TEMPLARITY_DETAIL_UNSUPPORTED_CAPABILITIES, 64);
CHECK_VALUE(TEMPLARITY_DETAIL_FALLBACK_DISABLED, 80);
CHECK_VALUE(TEMPLARITY_DETAIL_WORKER_NOT_CONFIGURED, 81);
CHECK_VALUE(TEMPLARITY_DETAIL_WORKER_NOT_INSTALLED, 82);
CHECK_VALUE(TEMPLARITY_DETAIL_WORKER_START_FAILED, 83);
CHECK_VALUE(TEMPLARITY_DETAIL_WORKER_HANDSHAKE_FAILED, 84);
CHECK_VALUE(TEMPLARITY_DETAIL_WORKER_INCOMPATIBLE_PROTOCOL, 85);
CHECK_VALUE(TEMPLARITY_DETAIL_WORKER_LOST, 86);
CHECK_VALUE(TEMPLARITY_DETAIL_WORKER_INVALID_RESPONSE, 87);
CHECK_VALUE(TEMPLARITY_DETAIL_WORKER_TIMEOUT, 88);
CHECK_VALUE(TEMPLARITY_DETAIL_WORKER_GENERAL_FAILURE, 89);
CHECK_VALUE(TEMPLARITY_DETAIL_WORKER_QUEUE_SATURATED, 90);
CHECK_VALUE(TEMPLARITY_DETAIL_RENDER_CONCURRENCY_SATURATED, 91);
CHECK_VALUE(TEMPLARITY_DETAIL_RENDERER_CLOSING, 100);
CHECK_VALUE(TEMPLARITY_DETAIL_RENDERER_CLOSED, 101);
CHECK_VALUE(TEMPLARITY_DETAIL_REGISTRY_SOURCE, 110);
CHECK_VALUE(TEMPLARITY_DETAIL_REGISTRY_DIGEST, 111);
CHECK_VALUE(TEMPLARITY_DETAIL_REGISTRY_SEMANTICS, 112);
CHECK_VALUE(TEMPLARITY_DETAIL_COMPARE_RESULT_MISMATCH, 120);
CHECK_VALUE(TEMPLARITY_DETAIL_COMPARE_ERROR_MISMATCH, 121);
CHECK_VALUE(TEMPLARITY_DETAIL_OUT_OF_MEMORY, 130);
CHECK_VALUE(TEMPLARITY_DETAIL_INTERNAL_INVARIANT, 140);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_REQUEST_JSON, 1000);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_JSON_NESTING, 1001);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_JSON_NODES, 1002);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_TEMPLATES, 1003);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_TEMPLATE_NAME, 1004);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_TEMPLATE_SOURCE, 1005);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_TEMPLATE_SOURCES_TOTAL, 1006);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_MESSAGES, 1007);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_ROLE, 1008);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_CONTENT_BLOCKS_PER_MESSAGE, 1009);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_CONTENT_BLOCKS_TOTAL, 1010);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_TEXT_OR_REASONING_VALUE, 1011);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_TEXT_VALUES_TOTAL, 1012);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_REASONING_VALUES_TOTAL, 1013);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_TOOL_DEFINITIONS, 1014);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_TOOL_CALLS, 1015);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_TOOL_RESULTS, 1016);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_TOOL_OR_FUNCTION_NAME, 1017);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_TOOL_CALL_ID, 1018);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_TOOL_DEFINITIONS_AND_ARGUMENTS, 1019);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_DOCUMENTS, 1020);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_DOCUMENTS_RAW_SLICE, 1021);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_ORDERED_OBJECT_MEMBERS, 1022);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_ORDERED_OBJECT_KEY, 1023);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_MEDIA_BLOCKS, 1024);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_MEDIA_ID, 1025);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_MEDIA_METADATA, 1026);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_SPECIAL_TOKENS, 1027);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_SPECIAL_TOKEN_NAME, 1028);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_SPECIAL_TOKEN_VALUE, 1029);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_SPECIAL_TOKEN_VALUES_TOTAL, 1030);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_BUILT_IN_TOOLS, 1031);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_OPTION_NON_IDENTITY_STRING, 1032);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_PROFILE_OR_AUTHENTICATED_IDENTITY, 1033);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_RENDERED_UTF8, 1034);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_MEDIA_ANNOTATIONS, 1035);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_EMITTED_MEDIA_LITERAL, 1036);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_MEDIA_REQUIRED_METADATA_NAMES, 1037);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_MEDIA_REQUIRED_METADATA_NAME, 1038);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_FIXED_MEDIA_EXPANSION_COUNT, 1039);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_MEDIA_COUNT_VALIDATION_RULE, 1040);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_TOKENIZER_MODE, 1041);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_LOGICAL_CAPABILITY_SET, 1042);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_CANONICALIZER_VERSION, 1043);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_RESULT_METADATA, 1044);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_CONCURRENT_RENDERS, 1045);
CHECK_VALUE(TEMPLARITY_DETAIL_LIMIT_QUEUED_WORKER_REQUESTS, 1046);

CHECK_VALUE(TEMPLARITY_PRESENCE_ABSENT, 0);
CHECK_VALUE(TEMPLARITY_PRESENCE_NULL, 1);
CHECK_VALUE(TEMPLARITY_PRESENCE_VALUE, 2);
CHECK_VALUE(TEMPLARITY_INFORMATION_NOT_APPLICABLE, 0);
CHECK_VALUE(TEMPLARITY_INFORMATION_UNKNOWN, 1);
CHECK_VALUE(TEMPLARITY_INFORMATION_AVAILABLE, 2);
CHECK_VALUE(TEMPLARITY_FALLBACK_NATIVE_ONLY, 1);
CHECK_VALUE(TEMPLARITY_FALLBACK_ALLOW_PYTHON, 2);
CHECK_VALUE(TEMPLARITY_FALLBACK_COMPARE_WITH_PYTHON, 3);
CHECK_VALUE(TEMPLARITY_BACKEND_NONE, 0);
CHECK_VALUE(TEMPLARITY_BACKEND_NATIVE, 1);
CHECK_VALUE(TEMPLARITY_BACKEND_PYTHON, 2);
CHECK_VALUE(TEMPLARITY_WORKER_DISABLED, 0);
CHECK_VALUE(TEMPLARITY_WORKER_PACKAGE_RELATIVE, 1);
CHECK_VALUE(TEMPLARITY_WORKER_EXPLICIT_EXECUTABLE, 2);
CHECK_VALUE(TEMPLARITY_REGISTRY_PROJECT_DEFAULT, 0);
CHECK_VALUE(TEMPLARITY_REGISTRY_EMBEDDED, 1);
CHECK_VALUE(TEMPLARITY_REGISTRY_EXTERNAL, 2);
CHECK_VALUE(TEMPLARITY_RENDERER_OPEN, 0);
CHECK_VALUE(TEMPLARITY_RENDERER_CLOSING, 1);
CHECK_VALUE(TEMPLARITY_RENDERER_CLOSED, 2);
CHECK_VALUE(TEMPLARITY_FALLBACK_STATE_UNKNOWN, 0);
CHECK_VALUE(TEMPLARITY_FALLBACK_STATE_DISABLED, 1);
CHECK_VALUE(TEMPLARITY_FALLBACK_STATE_NOT_CONFIGURED, 2);
CHECK_VALUE(TEMPLARITY_FALLBACK_STATE_NOT_INSTALLED, 3);
CHECK_VALUE(TEMPLARITY_FALLBACK_STATE_START_FAILED, 4);
CHECK_VALUE(TEMPLARITY_FALLBACK_STATE_HANDSHAKE_FAILED, 5);
CHECK_VALUE(TEMPLARITY_FALLBACK_STATE_INCOMPATIBLE_PROTOCOL, 6);
CHECK_VALUE(TEMPLARITY_FALLBACK_STATE_UNSUPPORTED_PROFILE, 7);
CHECK_VALUE(TEMPLARITY_FALLBACK_STATE_UNSUPPORTED_NORMALIZER, 8);
CHECK_VALUE(TEMPLARITY_FALLBACK_STATE_UNSUPPORTED_PROCESSOR, 9);
CHECK_VALUE(TEMPLARITY_FALLBACK_STATE_UNSUPPORTED_CAPABILITIES, 10);
CHECK_VALUE(TEMPLARITY_FALLBACK_STATE_READY, 11);
CHECK_VALUE(TEMPLARITY_FALLBACK_STATE_WORKER_LOST, 12);

CHECK_VALUE(TEMPLARITY_CAPABILITY_STRING_CONTENT, UINT64_C(1) << 0);
CHECK_VALUE(TEMPLARITY_CAPABILITY_NULL_CONTENT, UINT64_C(1) << 1);
CHECK_VALUE(TEMPLARITY_CAPABILITY_STRUCTURED_CONTENT, UINT64_C(1) << 2);
CHECK_VALUE(TEMPLARITY_CAPABILITY_SYSTEM, UINT64_C(1) << 3);
CHECK_VALUE(TEMPLARITY_CAPABILITY_DEVELOPER, UINT64_C(1) << 4);
CHECK_VALUE(TEMPLARITY_CAPABILITY_GENERATION_PROMPT, UINT64_C(1) << 5);
CHECK_VALUE(TEMPLARITY_CAPABILITY_CONTINUE_FINAL_MESSAGE, UINT64_C(1) << 6);
CHECK_VALUE(TEMPLARITY_CAPABILITY_THINKING_INPUT, UINT64_C(1) << 7);
CHECK_VALUE(TEMPLARITY_CAPABILITY_THINKING_OPTION, UINT64_C(1) << 8);
CHECK_VALUE(TEMPLARITY_CAPABILITY_REASONING_EFFORT, UINT64_C(1) << 9);
CHECK_VALUE(TEMPLARITY_CAPABILITY_MODEL_IDENTITY, UINT64_C(1) << 10);
CHECK_VALUE(TEMPLARITY_CAPABILITY_TOOL_DEFINITIONS, UINT64_C(1) << 11);
CHECK_VALUE(TEMPLARITY_CAPABILITY_TOOL_CALLS, UINT64_C(1) << 12);
CHECK_VALUE(TEMPLARITY_CAPABILITY_TOOL_RESULTS, UINT64_C(1) << 13);
CHECK_VALUE(TEMPLARITY_CAPABILITY_DOCUMENTS, UINT64_C(1) << 14);
CHECK_VALUE(TEMPLARITY_CAPABILITY_IMAGE_PLACEHOLDER, UINT64_C(1) << 15);
CHECK_VALUE(TEMPLARITY_CAPABILITY_VIDEO_PLACEHOLDER, UINT64_C(1) << 16);
CHECK_VALUE(TEMPLARITY_CAPABILITY_AUDIO_PLACEHOLDER, UINT64_C(1) << 17);
CHECK_VALUE(TEMPLARITY_CAPABILITY_ENVIRONMENT_DATE, UINT64_C(1) << 18);
CHECK_VALUE(TEMPLARITY_CAPABILITY_ORDERED_OBJECT_OBSERVATION, UINT64_C(1) << 19);
CHECK_VALUE(TEMPLARITY_CAPABILITY_RESPONSE_CONTRACT, UINT64_C(1) << 20);
CHECK_VALUE(TEMPLARITY_CAPABILITY_BUILT_IN_TOOLS, UINT64_C(1) << 21);

CHECK_ALIAS_WIDTH(templarity_presence);
CHECK_ALIAS_WIDTH(templarity_information_state);
CHECK_ALIAS_WIDTH(templarity_status_code);
CHECK_ALIAS_WIDTH(templarity_detail_code);
CHECK_ALIAS_WIDTH(templarity_fallback_policy);
CHECK_ALIAS_WIDTH(templarity_backend);
CHECK_ALIAS_WIDTH(templarity_worker_discovery);
CHECK_ALIAS_WIDTH(templarity_registry_source);
CHECK_ALIAS_WIDTH(templarity_renderer_state);
CHECK_ALIAS_WIDTH(templarity_fallback_state);

CHECK_LAYOUT(templarity_string_view, 16, 8);
CHECK_OFFSET(templarity_string_view, data, 0);
CHECK_OFFSET(templarity_string_view, size, 8);
CHECK_LAYOUT(templarity_optional_string, 24, 8);
CHECK_OFFSET(templarity_optional_string, presence, 0);
CHECK_OFFSET(templarity_optional_string, reserved_zero, 4);
CHECK_OFFSET(templarity_optional_string, value, 8);
CHECK_LAYOUT(templarity_information_string, 24, 8);
CHECK_OFFSET(templarity_information_string, state, 0);
CHECK_OFFSET(templarity_information_string, reserved_zero, 4);
CHECK_OFFSET(templarity_information_string, value, 8);
CHECK_LAYOUT(templarity_limits_v1, 448, 8);
CHECK_OFFSET(templarity_limits_v1, struct_size, 0);
CHECK_OFFSET(templarity_limits_v1, abi_version, 8);
CHECK_OFFSET(templarity_limits_v1, reserved_zero, 12);
CHECK_OFFSET(templarity_limits_v1, request_json, 16);
CHECK_OFFSET(templarity_limits_v1, json_nesting, 24);
CHECK_OFFSET(templarity_limits_v1, json_nodes, 32);
CHECK_OFFSET(templarity_limits_v1, templates, 40);
CHECK_OFFSET(templarity_limits_v1, template_name, 48);
CHECK_OFFSET(templarity_limits_v1, template_source, 56);
CHECK_OFFSET(templarity_limits_v1, template_sources_total, 64);
CHECK_OFFSET(templarity_limits_v1, messages, 72);
CHECK_OFFSET(templarity_limits_v1, role, 80);
CHECK_OFFSET(templarity_limits_v1, content_blocks_per_message, 88);
CHECK_OFFSET(templarity_limits_v1, content_blocks_total, 96);
CHECK_OFFSET(templarity_limits_v1, text_or_reasoning_value, 104);
CHECK_OFFSET(templarity_limits_v1, text_values_total, 112);
CHECK_OFFSET(templarity_limits_v1, reasoning_values_total, 120);
CHECK_OFFSET(templarity_limits_v1, tool_definitions, 128);
CHECK_OFFSET(templarity_limits_v1, tool_calls, 136);
CHECK_OFFSET(templarity_limits_v1, tool_results, 144);
CHECK_OFFSET(templarity_limits_v1, tool_or_function_name, 152);
CHECK_OFFSET(templarity_limits_v1, tool_call_id, 160);
CHECK_OFFSET(templarity_limits_v1, tool_definitions_and_arguments, 168);
CHECK_OFFSET(templarity_limits_v1, documents, 176);
CHECK_OFFSET(templarity_limits_v1, documents_raw_slice, 184);
CHECK_OFFSET(templarity_limits_v1, ordered_object_members, 192);
CHECK_OFFSET(templarity_limits_v1, ordered_object_key, 200);
CHECK_OFFSET(templarity_limits_v1, media_blocks, 208);
CHECK_OFFSET(templarity_limits_v1, media_id, 216);
CHECK_OFFSET(templarity_limits_v1, media_metadata, 224);
CHECK_OFFSET(templarity_limits_v1, special_tokens, 232);
CHECK_OFFSET(templarity_limits_v1, special_token_name, 240);
CHECK_OFFSET(templarity_limits_v1, special_token_value, 248);
CHECK_OFFSET(templarity_limits_v1, special_token_values_total, 256);
CHECK_OFFSET(templarity_limits_v1, built_in_tools, 264);
CHECK_OFFSET(templarity_limits_v1, option_non_identity_string, 272);
CHECK_OFFSET(templarity_limits_v1, profile_or_authenticated_identity, 280);
CHECK_OFFSET(templarity_limits_v1, rendered_utf8, 288);
CHECK_OFFSET(templarity_limits_v1, media_annotations, 296);
CHECK_OFFSET(templarity_limits_v1, emitted_media_literal, 304);
CHECK_OFFSET(templarity_limits_v1, media_required_metadata_names, 312);
CHECK_OFFSET(templarity_limits_v1, media_required_metadata_name, 320);
CHECK_OFFSET(templarity_limits_v1, fixed_media_expansion_count, 328);
CHECK_OFFSET(templarity_limits_v1, media_count_validation_rule, 336);
CHECK_OFFSET(templarity_limits_v1, tokenizer_mode, 344);
CHECK_OFFSET(templarity_limits_v1, logical_capability_set, 352);
CHECK_OFFSET(templarity_limits_v1, canonicalizer_version, 360);
CHECK_OFFSET(templarity_limits_v1, result_metadata, 368);
CHECK_OFFSET(templarity_limits_v1, concurrent_renders, 376);
CHECK_OFFSET(templarity_limits_v1, queued_worker_requests, 384);
CHECK_OFFSET(templarity_limits_v1, worker_startup_timeout_ms, 392);
CHECK_OFFSET(templarity_limits_v1, worker_handshake_timeout_ms, 400);
CHECK_OFFSET(templarity_limits_v1, worker_render_timeout_ms, 408);
CHECK_OFFSET(templarity_limits_v1, worker_shutdown_timeout_ms, 416);
CHECK_OFFSET(templarity_limits_v1, worker_frame_payload_bytes, 424);
CHECK_OFFSET(templarity_limits_v1, diagnostic_bytes, 432);
CHECK_OFFSET(templarity_limits_v1, retained_availability_observations, 440);
CHECK_LAYOUT(templarity_renderer_config, 528, 8);
CHECK_OFFSET(templarity_renderer_config, struct_size, 0);
CHECK_OFFSET(templarity_renderer_config, abi_version, 8);
CHECK_OFFSET(templarity_renderer_config, reserved_zero, 12);
CHECK_OFFSET(templarity_renderer_config, worker_discovery, 16);
CHECK_OFFSET(templarity_renderer_config, registry_source, 20);
CHECK_OFFSET(templarity_renderer_config, reserved_zero_2, 24);
CHECK_OFFSET(templarity_renderer_config, external_registry_path, 32);
CHECK_OFFSET(templarity_renderer_config, external_registry_sha256, 48);
CHECK_OFFSET(templarity_renderer_config, worker_executable, 64);
CHECK_OFFSET(templarity_renderer_config, limits, 80);
CHECK_LAYOUT(templarity_render_request, 56, 8);
CHECK_OFFSET(templarity_render_request, struct_size, 0);
CHECK_OFFSET(templarity_render_request, abi_version, 8);
CHECK_OFFSET(templarity_render_request, reserved_zero, 12);
CHECK_OFFSET(templarity_render_request, request_json, 16);
CHECK_OFFSET(templarity_render_request, compatibility_profile, 32);
CHECK_OFFSET(templarity_render_request, fallback_policy, 48);
CHECK_OFFSET(templarity_render_request, reserved_zero_2, 52);
CHECK_LAYOUT(templarity_requirements_info, 80, 8);
CHECK_OFFSET(templarity_requirements_info, struct_size, 0);
CHECK_OFFSET(templarity_requirements_info, abi_version, 8);
CHECK_OFFSET(templarity_requirements_info, reserved_zero, 12);
CHECK_OFFSET(templarity_requirements_info, compatibility_profile, 16);
CHECK_OFFSET(templarity_requirements_info, render_input_normalizer_identity, 32);
CHECK_OFFSET(templarity_requirements_info, processor_identity, 48);
CHECK_OFFSET(templarity_requirements_info, required_capability_bits, 72);
CHECK_LAYOUT(templarity_render_result_info, 288, 8);
CHECK_OFFSET(templarity_render_result_info, struct_size, 0);
CHECK_OFFSET(templarity_render_result_info, abi_version, 8);
CHECK_OFFSET(templarity_render_result_info, reserved_zero, 12);
CHECK_OFFSET(templarity_render_result_info, backend, 16);
CHECK_OFFSET(templarity_render_result_info, reserved_zero_2, 20);
CHECK_OFFSET(templarity_render_result_info, required_capability_bits, 24);
CHECK_OFFSET(templarity_render_result_info, exercised_capability_bits, 32);
CHECK_OFFSET(templarity_render_result_info, rendered_utf8, 40);
CHECK_OFFSET(templarity_render_result_info, selected_template_name, 56);
CHECK_OFFSET(templarity_render_result_info, raw_hash, 80);
CHECK_OFFSET(templarity_render_result_info, canonical_hash, 96);
CHECK_OFFSET(templarity_render_result_info, canonicalizer_version, 120);
CHECK_OFFSET(templarity_render_result_info, compatibility_profile, 144);
CHECK_OFFSET(templarity_render_result_info, render_input_normalizer_identity, 160);
CHECK_OFFSET(templarity_render_result_info, registry_semantic_identity, 176);
CHECK_OFFSET(templarity_render_result_info, registry_entry_identity, 200);
CHECK_OFFSET(templarity_render_result_info, native_formatter_identity, 224);
CHECK_OFFSET(templarity_render_result_info, response_contract_identity, 248);
CHECK_OFFSET(templarity_render_result_info, tokenization_contract_json, 272);
CHECK_LAYOUT(templarity_fallback_info, 144, 8);
CHECK_OFFSET(templarity_fallback_info, struct_size, 0);
CHECK_OFFSET(templarity_fallback_info, abi_version, 8);
CHECK_OFFSET(templarity_fallback_info, reserved_zero, 12);
CHECK_OFFSET(templarity_fallback_info, state, 16);
CHECK_OFFSET(templarity_fallback_info, reserved_zero_2, 20);
CHECK_OFFSET(templarity_fallback_info, observation_generation, 24);
CHECK_OFFSET(templarity_fallback_info, worker_session_identity, 32);
CHECK_OFFSET(templarity_fallback_info, worker_protocol_identity, 56);
CHECK_OFFSET(templarity_fallback_info, worker_implementation_identity, 80);
CHECK_OFFSET(templarity_fallback_info, reference_environment_identity, 104);
CHECK_OFFSET(templarity_fallback_info, diagnostic, 128);
CHECK_LAYOUT(templarity_error_info, 80, 8);
CHECK_OFFSET(templarity_error_info, struct_size, 0);
CHECK_OFFSET(templarity_error_info, abi_version, 8);
CHECK_OFFSET(templarity_error_info, reserved_zero, 12);
CHECK_OFFSET(templarity_error_info, status, 16);
CHECK_OFFSET(templarity_error_info, detail, 20);
CHECK_OFFSET(templarity_error_info, fallback_state, 24);
CHECK_OFFSET(templarity_error_info, has_fallback_requirements, 28);
CHECK_OFFSET(templarity_error_info, fallback_requirements, 32);
CHECK_OFFSET(templarity_error_info, registry_semantic_identity, 40);
CHECK_OFFSET(templarity_error_info, diagnostic, 64);

int main(void) { return 0; }
