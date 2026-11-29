// Optional host-boundary qualification for Vulformer 086524a9, not production code.
#include "templarity_chat_host.hpp"

#include <cassert>
#include <filesystem>
#include <fstream>
#include <iterator>

int main(int argc, char **argv) {
  using namespace vulformer;
  assert(argc == 2);
  const auto source_path = std::filesystem::absolute(argv[1]);
  std::ifstream input(source_path, std::ios::binary);
  assert(input);
  std::string source(std::istreambuf_iterator<char>{input}, {});
  const auto missing_worker = source_path.parent_path() / "not-a-provisioned-worker";
  assert(!std::filesystem::exists(missing_worker));
  const auto digest = templarity_sha256_identity(source);
  TemplarityChatModelFacts facts{std::move(source), "host-check:gemma4",
                                 {{"bos_token", "<bos>"}}, digest};
  const std::vector<TemplarityChatTool> tools{
      {"lookup", "Look up a location.",
       nlohmann::ordered_json{{"type", "object"}, {"properties", {
           {"query", {{"type", "string"}}}
       }}}},
  };
  TemplarityChatHost host(std::move(facts), 32, missing_worker.string(), tools);
  const auto is_native = [](const TemplarityRenderedChat &result) {
    return result.backend == TemplarityChatBackend::Native && result.generation_spans.empty();
  };
  assert(is_native(host.readiness_render()));

  const auto first = host.render({{"user", "Café 世界"}}, false);
  assert(is_native(first) && first.utf8.find("<|turn>user\nCafé 世界<turn|>") != first.utf8.npos);
  const auto continued = host.render({{"user", "First"}, {"assistant", "Answer"},
                                      {"user", "Second"}}, true);
  assert(is_native(continued) && continued.utf8.find("<|think|>") != continued.utf8.npos);
  assert(continued.utf8.find("<|turn>model\nAnswer<turn|>") != continued.utf8.npos);
  const auto tool_result = host.render({
      {"user", "Look it up"},
      TemplarityChatMessage::assistant("", {
          {"lookup-1", "lookup", nlohmann::ordered_json{{"query", "Café"}}},
      }, "Use the lookup tool."),
      TemplarityChatMessage::tool_result("lookup-1", {{"text", "Found it"}}),
  }, true, tools);
  assert(is_native(tool_result));
  assert(tool_result.utf8.find("<|tool_call>call:lookup{") != tool_result.utf8.npos);
  assert(tool_result.utf8.find("<|tool_response>response:lookup{") != tool_result.utf8.npos);
  assert(host.close());
}
