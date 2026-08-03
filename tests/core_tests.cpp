#include "bounded_output.h"
#include "checked_arithmetic.h"
#include "formatter.h"
#include "status.h"
#include "utf8.h"

#include <cstddef>
#include <cstdint>
#include <iostream>
#include <limits>
#include <string>

namespace {

int failures = 0;

void check(bool condition, const char *message) {
  if (!condition) {
    std::cerr << "FAIL: " << message << '\n';
    ++failures;
  }
}

templarity::core::Status validate(const std::string &bytes, templarity::core::NullPolicy policy,
                                  templarity::core::ValidatedUtf8View &output) {
  return templarity::core::validate_utf8(bytes.data(), bytes.size(), policy, output);
}

class EchoFormatter final : public templarity::core::Formatter {
public:
  templarity::core::Status format(const templarity::core::ValidatedRenderInput &input,
                                  templarity::core::BoundedOutput &output) const noexcept override {
    if (input.message_count != 3 || input.special_token_count != 3 ||
        input.messages[0].content.presence() != templarity::core::Presence::kAbsent ||
        input.messages[1].content.presence() != templarity::core::Presence::kNull ||
        input.messages[2].content.presence() != templarity::core::Presence::kValue ||
        input.special_tokens[0].value.presence() != templarity::core::Presence::kAbsent ||
        input.special_tokens[1].value.presence() != templarity::core::Presence::kNull ||
        input.special_tokens[2].value.presence() != templarity::core::Presence::kValue) {
      return {TEMPLARITY_STATUS_INTERNAL_FAILURE, TEMPLARITY_DETAIL_INTERNAL_INVARIANT};
    }
    return output.append(input.messages[2].content.value());
  }
};

void arithmetic_tests() {
  std::size_t result = 99;
  std::uint64_t product = 0;
  check(templarity::core::checked_add<std::size_t>(4, 5, result) && result == 9,
        "checked add accepts exact arithmetic");
  check(templarity::core::checked_add<std::size_t>(std::numeric_limits<std::size_t>::max() - 1, 1,
                                                   result) &&
            result == std::numeric_limits<std::size_t>::max(),
        "checked add accepts maximum exact fit");
  check(!templarity::core::checked_add<std::size_t>(std::numeric_limits<std::size_t>::max(), 1,
                                                    result),
        "checked add rejects overflow");
  check(templarity::core::checked_multiply<std::uint64_t>(7, 6, product) && product == 42,
        "checked multiply accepts exact arithmetic");
  check(templarity::core::checked_multiply<std::uint64_t>(std::numeric_limits<std::uint64_t>::max(),
                                                          1, product) &&
            product == std::numeric_limits<std::uint64_t>::max(),
        "checked multiply accepts maximum exact fit");
  check(!templarity::core::checked_multiply<std::uint64_t>(
            std::numeric_limits<std::uint64_t>::max(), 2, product),
        "checked multiply rejects overflow");
}

void utf8_tests() {
  templarity::core::ValidatedUtf8View output;
  check(validate("plain", templarity::core::NullPolicy::kReject, output).ok(),
        "ASCII is valid UTF-8");
  check(validate("\xC2\xA2\xE2\x82\xAC\xF0\x90\x8D\x88", templarity::core::NullPolicy::kReject,
                 output)
            .ok(),
        "valid multi-byte scalar values are accepted");
  for (const std::string invalid :
       {std::string("\xC2", 1), std::string("\xC0\x80", 2), std::string("\xED\xA0\x80", 3),
        std::string("\xF4\x90\x80\x80", 4), std::string("\x80", 1),
        std::string("\xE2\x28\xA1", 3)}) {
    check(validate(invalid, templarity::core::NullPolicy::kReject, output).code ==
              TEMPLARITY_STATUS_INVALID_UTF8,
          "malformed UTF-8 is rejected");
  }
  const std::string embedded_nul("a\0b", 3);
  check(validate(embedded_nul, templarity::core::NullPolicy::kAllow, output).ok() &&
            output.bytes().size() == 3,
        "embedded NUL remains a byte when allowed");
  check(validate(embedded_nul, templarity::core::NullPolicy::kReject, output).code ==
            TEMPLARITY_STATUS_INVALID_UTF8,
        "embedded NUL is rejected at a field boundary that prohibits it");
  check(templarity::core::validate_utf8(nullptr, 1, templarity::core::NullPolicy::kAllow, output)
                .detail == TEMPLARITY_DETAIL_INVALID_STRING_VIEW,
        "invalid null string view has stable detail");
}

void output_tests() {
  templarity::core::ValidatedUtf8View three;
  templarity::core::ValidatedUtf8View one;
  const std::string three_bytes = "abc";
  const std::string one_byte = "d";
  check(validate(three_bytes, templarity::core::NullPolicy::kAllow, three).ok(),
        "test input valid");
  check(validate(one_byte, templarity::core::NullPolicy::kAllow, one).ok(), "test input valid");
  templarity::core::BoundedOutput output(3);
  check(output.append(three).ok() && output.bytes() == "abc", "bounded output exact fit succeeds");
  check(output.append(one).detail == TEMPLARITY_DETAIL_LIMIT_RENDERED_UTF8,
        "bounded output one-over has stable limit detail");
  check(output.bytes() == "abc", "failed append publishes no partial bytes");

  templarity::core::ValidatedUtf8View role;
  templarity::core::ValidatedUtf8View content;
  templarity::core::ValidatedUtf8View token_name;
  templarity::core::ValidatedUtf8View empty_token;
  check(
      templarity::core::validate_utf8("user", 4, templarity::core::NullPolicy::kReject, role).ok(),
      "synthetic role validates once at ingress");
  const std::string synthetic("tool-like:\0data", 15);
  check(templarity::core::validate_utf8(synthetic.data(), synthetic.size(),
                                        templarity::core::NullPolicy::kAllow, content)
            .ok(),
        "synthetic content validates once at ingress");
  check(
      templarity::core::validate_utf8("token", 5, templarity::core::NullPolicy::kReject, token_name)
          .ok(),
      "synthetic token name validates once at ingress");
  check(templarity::core::validate_utf8("", 0, templarity::core::NullPolicy::kAllow, empty_token)
            .ok(),
        "empty special-token value remains a validated value");
  using Optional = templarity::core::ValidatedOptionalUtf8;
  const templarity::core::ValidatedTextMessage messages[] = {
      {role, Optional::absent()}, {role, Optional::null()}, {role, Optional::value(content)}};
  const templarity::core::ValidatedSpecialToken special_tokens[] = {
      {token_name, Optional::absent()},
      {token_name, Optional::null()},
      {token_name, Optional::value(empty_token)}};
  const templarity::core::ValidatedRenderInput input{messages, 3, special_tokens, 3, false, false};
  templarity::core::BoundedOutput formatter_output(32);
  check(EchoFormatter().format(input, formatter_output).ok(),
        "formatter consumes already typed synthetic message facts");
  check(formatter_output.bytes() == messages[2].content.value().bytes(),
        "formatter preserves presence and synthetic untrusted bytes without hidden ingress");
}

} // namespace

int main() {
  arithmetic_tests();
  utf8_tests();
  output_tests();
  if (failures != 0) {
    return 1;
  }
  std::cout << "PASS: core tests\n";
  return 0;
}
