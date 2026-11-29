#include <templarity/templarity_v0_2.h>

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static templarity_v0_2_byte_view view(const char *text) {
    return (templarity_v0_2_byte_view){(const uint8_t *)text, strlen(text)};
}

int main(int argc, char **argv) {
    const int native = argc == 3 && strcmp(argv[1], "--native") == 0;
    if (argc != 2 && !native) {
        fprintf(stderr, "Usage: %s /absolute/path/to/managed-fallback-root\n"
                        "       %s --native /path/to/qualified-gemma4-chat-template.jinja\n",
                argv[0], argv[0]);
        return 2;
    }

    templarity_v0_2_renderer_config config = {0};
    config.struct_size = sizeof(config);
    config.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
    templarity_v0_2_byte_view source = view("Hello {{ name }}!");
    uint8_t *owned_source = NULL;
    if (native) {
        enum { source_maximum = 524288 };
        FILE *file = fopen(argv[2], "rb");
        if (!file) {
            perror("Could not open the template");
            return 1;
        }
        owned_source = malloc(source_maximum + 1U);
        if (!owned_source) {
            fclose(file);
            return 1;
        }
        const size_t length = fread(owned_source, 1, source_maximum + 1U, file);
        const int read_error = ferror(file);
        fclose(file);
        if (read_error || length > source_maximum) {
            fprintf(stderr, "Template read failed or exceeds the byte limit\n");
            free(owned_source);
            return 1;
        }
        source = (templarity_v0_2_byte_view){owned_source, length};
    } else {
        config.managed_fallback_root.state = TEMPLARITY_V0_2_VIEW_PRESENT;
        config.managed_fallback_root.value = view(argv[1]);
    }
    templarity_v0_2_renderer *renderer = NULL;
    templarity_v0_2_invocation_status status =
        templarity_v0_2_renderer_create(&config, &renderer);
    if (status != TEMPLARITY_V0_2_INVOKE_OK) {
        fprintf(stderr, "Renderer creation failed: %d\n", (int)status);
        free(owned_source);
        return 1;
    }

    templarity_v0_2_render_request request = {0};
    request.struct_size = sizeof(request);
    request.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
    request.operation_id = view("example");
    request.template_kind = TEMPLARITY_V0_2_TEMPLATE_SINGLE;
    request.template_source = source;
    request.context_json = native
        ? view("{\"bos_token\":\"<bos>\",\"messages\":[{\"role\":\"user\",\"content\":\"Hello Templarity!\"}]}")
        : view("{\"name\":\"Templarity\"}");
    request.add_generation_prompt = native ? TEMPLARITY_V0_2_NULLABLE_BOOL_TRUE
                                           : TEMPLARITY_V0_2_NULLABLE_BOOL_ABSENT;
    request.fallback_policy = native ? TEMPLARITY_V0_2_NATIVE_ONLY : TEMPLARITY_V0_2_ALLOW_PYTHON;
    request.tokenizer_identity = view("tokenizer:example");
    request.operation_timeout_ms = 5000;

    templarity_v0_2_result *result = NULL;
    templarity_v0_2_logical_failure *failure = NULL;
    status = templarity_v0_2_renderer_render(renderer, &request, &result, &failure);
    free(owned_source);
    int exit_code = 1;
    if (status == TEMPLARITY_V0_2_INVOKE_OK) {
        templarity_v0_2_result_info info = {0};
        info.struct_size = sizeof(info);
        info.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
        status = templarity_v0_2_result_get_info(result, &info);
        if (status == TEMPLARITY_V0_2_INVOKE_OK &&
            info.backend == (native ? TEMPLARITY_V0_2_BACKEND_NATIVE
                                    : TEMPLARITY_V0_2_BACKEND_PYTHON_FALLBACK) &&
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
