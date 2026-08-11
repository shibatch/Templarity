#include <array>
#include <charconv>
#include <chrono>
#include <csignal>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <string>
#include <string_view>
#include <thread>
#include <unistd.h>

namespace {

constexpr std::string_view kProfile = "hf-transformers-b3a36037-cpython314-jinja316-v1";
constexpr std::string_view kNormalizer =
    "urn:templarity:normalizer:hft-b3a36037:none:v1:sha256:"
    "cefe34c1e00b9b58ba155772c30838354ec0aa526c7ceec6f8475e54808d308f";
constexpr std::string_view kEvidence =
    "sha256:0289437fac9b7c01acadd995943ed6d0e44d464e0508336661af893be133af3b";
constexpr std::string_view kReference =
    "urn:templarity:reference-environment:sha256:"
    "676956624f9b84319598a57c76b47deafde42188c8105bf5c38305ec9d13ef49";

volatile std::sig_atomic_t release_gated_render = 0;

void release_render(int) { release_gated_render = 1; }

bool read_all(void *data, std::size_t size) {
  auto *bytes = static_cast<unsigned char *>(data);
  std::size_t offset = 0;
  while (offset != size) {
    const ssize_t count = ::read(STDIN_FILENO, bytes + offset, size - offset);
    if (count <= 0)
      return false;
    offset += static_cast<std::size_t>(count);
  }
  return true;
}

bool write_all(const void *data, std::size_t size) {
  const auto *bytes = static_cast<const unsigned char *>(data);
  std::size_t offset = 0;
  while (offset != size) {
    const ssize_t count = ::write(STDOUT_FILENO, bytes + offset, size - offset);
    if (count <= 0)
      return false;
    offset += static_cast<std::size_t>(count);
  }
  return true;
}

bool read_frame(std::string &payload, bool delay_body = false) {
  std::array<unsigned char, 4> prefix{};
  if (!read_all(prefix.data(), prefix.size()))
    return false;
  const std::uint32_t size = static_cast<std::uint32_t>(prefix[0]) |
                             (static_cast<std::uint32_t>(prefix[1]) << 8U) |
                             (static_cast<std::uint32_t>(prefix[2]) << 16U) |
                             (static_cast<std::uint32_t>(prefix[3]) << 24U);
  if (delay_body)
    std::this_thread::sleep_for(std::chrono::milliseconds(150));
  payload.resize(size);
  return read_all(payload.data(), payload.size());
}

bool write_frame(std::string_view payload) {
  const auto size = static_cast<std::uint32_t>(payload.size());
  const std::array<unsigned char, 4> prefix{
      {static_cast<unsigned char>(size), static_cast<unsigned char>(size >> 8U),
       static_cast<unsigned char>(size >> 16U), static_cast<unsigned char>(size >> 24U)}};
  return write_all(prefix.data(), prefix.size()) && write_all(payload.data(), payload.size());
}

std::string field_string(std::string_view json, std::string_view name) {
  const std::string marker = "\"" + std::string(name) + "\":\"";
  const auto begin = json.find(marker);
  if (begin == std::string_view::npos)
    return {};
  const auto value_begin = begin + marker.size();
  const auto end = json.find('"', value_begin);
  return end == std::string_view::npos ? std::string{}
                                       : std::string(json.substr(value_begin, end - value_begin));
}

std::uint64_t field_unsigned(std::string_view json, std::string_view name) {
  const std::string marker = "\"" + std::string(name) + "\":";
  const auto begin = json.find(marker);
  if (begin == std::string_view::npos)
    return 0;
  const char *first = json.data() + begin + marker.size();
  const char *last = json.data() + json.size();
  std::uint64_t value = 0;
  const auto converted = std::from_chars(first, last, value);
  return converted.ec == std::errc{} ? value : 0;
}

void append_unsigned(std::string &output, std::uint64_t value) {
  std::array<char, 32> buffer{};
  const auto converted = std::to_chars(buffer.data(), buffer.data() + buffer.size(), value);
  output.append(buffer.data(), converted.ptr);
}

std::string basename(std::string value) {
  const auto slash = value.find_last_of("/\\");
  if (slash != std::string::npos)
    value.erase(0, slash + 1);
  return value;
}

std::string process_session() {
  std::string value = "session:00000000000000000000000000000000";
  std::array<char, 16> encoded{};
  const auto result = std::to_chars(encoded.data(), encoded.data() + encoded.size(),
                                    static_cast<std::uint64_t>(::getpid()), 16);
  const auto size = static_cast<std::size_t>(result.ptr - encoded.data());
  value.replace(value.size() - size, size, encoded.data(), size);
  return value;
}

std::string success(std::string_view session, std::uint64_t request_id,
                    std::string_view tokenizer_mode) {
  std::string output =
      "{\"message\":\"render_success\",\"protocol_version\":1,\"session_identity\":\"";
  output += session;
  output += "\",\"request_id\":";
  append_unsigned(output, request_id);
  output +=
      ",\"result\":{\"schema\":\"templarity.render-result.v1\",\"rendered_utf8\":\"Hello\","
      "\"backend\":\"python\",\"selected_template_name\":null,"
      "\"raw_hash\":\"sha256:21b1d9c74a217211f93d54eca585c322017b9008d86619712ec946b10cf156f1\","
      "\"canonical_hash\":null,\"canonicalizer_version\":null,\"compatibility_profile\":\"";
  output += kProfile;
  output += "\",\"render_input_normalizer_identity\":\"";
  output += kNormalizer;
  output += "\",\"registry_semantic_identity\":null,\"registry_entry_identity\":null,"
            "\"native_formatter_identity\":null,\"response_contract_identity\":null,"
            "\"required_capabilities\":[\"StringContent\"],"
            "\"exercised_capabilities\":[\"StringContent\"],"
            "\"tokenization_contract\":{\"schema\":\"templarity.tokenization-contract.v1\","
            "\"tokenizer_identity\":\"urn:templarity:tokenizer:sha256:"
            "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\","
            "\"add_special_tokens\":false,\"template_owns_bos\":false,"
            "\"template_owns_eos\":false,\"generation_prompt_applied\":false,"
            "\"required_special_tokens\":[],\"tokenizer_mode\":";
  output += tokenizer_mode;
  output += ",\"media_annotations\":[]}}}";
  return output;
}

int run(std::string mode) {
  if (mode.find("render-gated") != std::string::npos)
    (void)std::signal(SIGUSR1, release_render);
  const std::string session = process_session();
  std::string hello;
  if (!read_frame(hello) || hello.find('~') != std::string::npos)
    return 2;
  const std::string nonce = field_string(hello, "session_nonce");
  const std::string limits_identity = field_string(hello, "limits_identity");
  const std::uint64_t maximum = field_unsigned(hello, "maximum_frame_payload_bytes");
  if (nonce.size() != 32 || limits_identity.empty() || maximum == 0)
    return 2;
  if (mode.find("handshake-budget") != std::string::npos)
    std::this_thread::sleep_for(std::chrono::milliseconds(150));
  std::string worker_hello =
      "{\"message\":\"worker_hello\",\"magic\":\"TMPL\","
      "\"protocol_identity\":\"templarity-worker-pipe-v1\",\"protocol_version\":1,"
      "\"renderer_session_nonce\":\"" +
      nonce + "\",\"session_identity\":\"" + session +
      "\",\"worker_implementation_identity\":\"urn:templarity:worker:sha256:"
      "1111111111111111111111111111111111111111111111111111111111111111\","
      "\"reference_environment_identity\":\"" +
      std::string(kReference) + "\",\"qualification_evidence_identity\":\"" +
      std::string(kEvidence) + "\",\"accepted_limits_identity\":\"" + limits_identity +
      "\",\"maximum_frame_payload_bytes\":";
  append_unsigned(worker_hello, maximum);
  worker_hello += ",\"supported_combinations\":[{\"compatibility_profile\":\"" +
                  std::string(kProfile) + "\",\"render_input_normalizer_identity\":\"" +
                  std::string(kNormalizer) +
                  "\",\"processor_identity\":null,\"required_capability_bits\":1},"
                  "{\"compatibility_profile\":\"" +
                  std::string(kProfile) + "\",\"render_input_normalizer_identity\":\"" +
                  std::string(kNormalizer) +
                  "\",\"processor_identity\":null,\"required_capability_bits\":41}]}";
  if (!write_frame(worker_hello))
    return 2;
  if (mode.find("handshake-budget") != std::string::npos)
    std::this_thread::sleep_for(std::chrono::milliseconds(150));
  const std::string self_test =
      "{\"message\":\"self_test_result\",\"protocol_version\":1,\"session_identity\":\"" + session +
      "\",\"passed\":true,\"qualification_evidence_identity\":\"" + std::string(kEvidence) +
      "\",\"diagnostic\":\"\"}";
  if (!write_frame(self_test))
    return 2;

  for (;;) {
    std::string message;
    if (!read_frame(message, mode.find("render-budget") != std::string::npos))
      return 2;
    if (message.find('~') != std::string::npos)
      return 2;
    if (message.find("\"message\":\"shutdown_request\"") != std::string::npos) {
      if (mode.find("shutdown-eof") != std::string::npos)
        return 3;
      if (mode.find("shutdown-budget") != std::string::npos)
        std::this_thread::sleep_for(std::chrono::milliseconds(150));
      const std::string ack =
          "{\"message\":\"shutdown_ack\",\"protocol_version\":1,\"session_identity\":\"" + session +
          "\"}";
      if (!write_frame(ack))
        return 2;
      if (mode.find("shutdown-budget") != std::string::npos)
        std::this_thread::sleep_for(std::chrono::milliseconds(150));
      return 0;
    }
    const std::uint64_t request_id = field_unsigned(message, "request_id");
    if (mode.find("render-eof") != std::string::npos)
      return 3;
    if (mode.find("render-invalid") != std::string::npos)
      return write_frame("{}") ? 0 : 2;
    if (mode.find("render-timeout") != std::string::npos)
      std::this_thread::sleep_for(std::chrono::milliseconds(300));
    if (mode.find("render-gated") != std::string::npos) {
      (void)::kill(::getppid(), SIGUSR2);
      while (release_gated_render == 0)
        (void)::pause();
    }
    if (mode.find("stderr-flood") != std::string::npos) {
      const std::array<char, 4096> diagnostic{};
      while (::write(STDERR_FILENO, diagnostic.data(), diagnostic.size()) > 0) {
      }
      return 2;
    }
    if (mode.find("render-budget") != std::string::npos)
      std::this_thread::sleep_for(std::chrono::milliseconds(150));
    std::string tokenizer_mode = "null";
    if (mode.find("mode-nonnull") != std::string::npos)
      tokenizer_mode = "\"x\"";
    if (mode.find("mode-one-over") != std::string::npos)
      tokenizer_mode = "\"" + std::string(257, 'x') + "\"";
    if (!write_frame(success(session, request_id, tokenizer_mode)))
      return 2;
  }
}

} // namespace

int main(int argc, char **argv) {
  if (argc != 2 || std::string_view(argv[1]) != "--templarity-worker-pipe-v1")
    return 2;
  return run(basename(argv[0]));
}
