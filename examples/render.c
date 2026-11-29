#include <templarity/templarity_v0_2.h>

#include <stdio.h>
#include <string.h>

static templarity_v0_2_byte_view view(const char *text) {
    return (templarity_v0_2_byte_view){(const uint8_t *)text, strlen(text)};
}

int main(int argc, char **argv) {
    if (argc != 2) {
        fprintf(stderr, "Usage: %s /absolute/path/to/managed-fallback-root\n", argv[0]);
        return 2;
    }

    templarity_v0_2_renderer_config config = {0};
    config.struct_size = sizeof(config);
    config.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
    config.managed_fallback_root.state = TEMPLARITY_V0_2_VIEW_PRESENT;
    config.managed_fallback_root.value = view(argv[1]);
    templarity_v0_2_renderer *renderer = NULL;
    templarity_v0_2_invocation_status status =
        templarity_v0_2_renderer_create(&config, &renderer);
    if (status != TEMPLARITY_V0_2_INVOKE_OK) {
        fprintf(stderr, "Renderer creation failed: %d\n", (int)status);
        return 1;
    }

    templarity_v0_2_render_request request = {0};
    request.struct_size = sizeof(request);
    request.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
    request.operation_id = view("example");
    request.template_kind = TEMPLARITY_V0_2_TEMPLATE_SINGLE;
    request.template_source = view("Hello {{ name }}!");
    request.context_json = view("{\"name\":\"Templarity\"}");
    request.fallback_policy = TEMPLARITY_V0_2_ALLOW_PYTHON;
    request.tokenizer_identity = view("tokenizer:example");
    request.operation_timeout_ms = 5000;

    templarity_v0_2_result *result = NULL;
    templarity_v0_2_logical_failure *failure = NULL;
    status = templarity_v0_2_renderer_render(renderer, &request, &result, &failure);
    int exit_code = 1;
    if (status == TEMPLARITY_V0_2_INVOKE_OK) {
        templarity_v0_2_result_info info = {0};
        info.struct_size = sizeof(info);
        info.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
        status = templarity_v0_2_result_get_info(result, &info);
        if (status == TEMPLARITY_V0_2_INVOKE_OK &&
            info.backend == TEMPLARITY_V0_2_BACKEND_PYTHON_FALLBACK &&
            fwrite(info.rendered_utf8.data, 1, info.rendered_utf8.size, stdout) ==
                info.rendered_utf8.size && putchar('\n') != EOF) {
            exit_code = 0;
        } else {
            fprintf(stderr, "Could not read or write the render: %d\n", (int)status);
        }
        templarity_v0_2_result_release(result);
    } else if (status == TEMPLARITY_V0_2_INVOKE_LOGICAL_FAILURE) {
        templarity_v0_2_logical_failure_info info = {0};
        info.struct_size = sizeof(info);
        info.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
        status = templarity_v0_2_logical_failure_get_info(failure, &info);
        if (status == TEMPLARITY_V0_2_INVOKE_OK) {
            fprintf(stderr, "Render rejected: category=0x%x detail=0x%x\n",
                    (unsigned int)info.category, (unsigned int)info.detail);
        } else {
            fprintf(stderr, "Could not read the logical failure: %d\n", (int)status);
        }
        templarity_v0_2_logical_failure_release(failure);
    } else {
        fprintf(stderr, "Invocation failed: %d\n", (int)status);
    }

    status = templarity_v0_2_renderer_close(renderer);
    const templarity_v0_2_invocation_status released =
        templarity_v0_2_renderer_release(renderer);
    if (status != TEMPLARITY_V0_2_INVOKE_OK || released != TEMPLARITY_V0_2_INVOKE_OK) {
        fprintf(stderr, "Renderer cleanup failed: %d/%d\n", (int)status, (int)released);
        return 1;
    }
    return exit_code;
}
