#include "native_formatter.h"

namespace templarity::native {
namespace {
struct Entry {
  std::size_t size;
  std::string_view sha256;
  Formatter formatter;
};
constexpr Entry entries[]{
    {18683, "ae53464bf3be25802b3a5b37def7fd89667067d7577049b3b2d74c4d8de4c6d4",
     Formatter::kGemma4Standard},
    {18569, "0a2c8073c878ab1da004bee933a998606537bbb62016310352c7285c3f01c5b5",
     Formatter::kGemma4Edge},
    {18024, "cb42c167ccc2039c46fd8b2c1cafe906ab84ed2acefbcd7df2e95b74af70dcdc",
     Formatter::kGemma4Standard},
    {17910, "472791ebcfde2384b8550de09ee5a6286fceb90b30b42bb4fdebf65c1f4fe3a6",
     Formatter::kGemma4Edge},
    {18924, "845f1ee48e39fc942fe190da9df6a1c5db229e17a96ea08966ad1c9274e73d1b",
     Formatter::kGemma4Unsloth},
    {5598, "3e0e275a527f249670056e0078e474eadbdd007c134b4fdfae5a7b3089702814",
     Formatter::kSmolLM3Original},
    {4752, "607b396c2882291eeae085ad80dff1e9b9cbbb9c15b82e89ee2d40198dfe5873",
     Formatter::kSmolLM3Adaptation},
    {2507, "cd8e9439f0570856fd70470bf8889ebd8b5d1107207f67a5efb46e342330527f", Formatter::kQwen25},
    {2612, "29d0919b085f8819921c21c1e79d5de334509b2c834084abf2148b0f9eaa085e", Formatter::kQwen25},
    {1058, "796853172235ab3aaa4810013ddfe2eab481bda3306dad4f700c00d436eed596",
     Formatter::kMistralLegacy},
    {4168, "a55ee1b1660128b7098723e0abcd92caa0788061051c62d51cbe87d9cf1974d8",
     Formatter::kQwen3Hybrid},
    {2630, "64f85b198065d0fba2a81f37e10ed68161ce2c19a754c7100e67e0ca2ee9c326",
     Formatter::kQwen3Instruct},
};
} // namespace

bool candidate_size(std::size_t bytes) noexcept {
  for (const auto &entry : entries)
    if (entry.size == bytes)
      return true;
  return false;
}

std::optional<Formatter> identify(std::size_t bytes,
                                  const templarity_v0_2_sha256 &digest) noexcept {
  constexpr char hex[] = "0123456789abcdef";
  for (const auto &entry : entries) {
    if (entry.size != bytes)
      continue;
    std::size_t i = 0;
    for (; i < 32; ++i)
      if (entry.sha256[2 * i] != hex[digest.bytes[i] >> 4U] ||
          entry.sha256[2 * i + 1] != hex[digest.bytes[i] & 15U])
        break;
    if (i == 32)
      return entry.formatter;
  }
  return std::nullopt;
}

bool eligible(Formatter formatter, const Input &input, const Stop &stop) {
  if (input.continuation && !input.continuation_field.empty() &&
      input.continuation_field != "content")
    return false;
  switch (formatter) {
  case Formatter::kGemma4Standard:
  case Formatter::kGemma4Edge:
  case Formatter::kGemma4Unsloth:
    return gemma4_eligible(input, stop);
  case Formatter::kSmolLM3Original:
  case Formatter::kSmolLM3Adaptation:
  case Formatter::kQwen25:
  case Formatter::kQwen3Hybrid:
  case Formatter::kQwen3Instruct:
    return chatml_eligible(formatter, input, stop);
  case Formatter::kMistralLegacy:
    return mistral_eligible(input, stop);
  }
  return false;
}

Output render(Formatter formatter, const Input &input, const Stop &stop) {
  switch (formatter) {
  case Formatter::kGemma4Standard:
    return render_gemma4(Gemma4::kStandard, input, stop);
  case Formatter::kGemma4Edge:
    return render_gemma4(Gemma4::kEdge, input, stop);
  case Formatter::kGemma4Unsloth:
    return render_gemma4(Gemma4::kUnsloth, input, stop);
  case Formatter::kSmolLM3Original:
  case Formatter::kSmolLM3Adaptation:
  case Formatter::kQwen25:
  case Formatter::kQwen3Hybrid:
  case Formatter::kQwen3Instruct:
    return render_chatml(formatter, input, stop);
  case Formatter::kMistralLegacy:
    return render_mistral(input, stop);
  }
  return {{},
          {},
          Error{TEMPLARITY_V0_2_CATEGORY_INTERNAL_INVARIANT,
                TEMPLARITY_V0_2_DETAIL_INVARIANT_VIOLATION}};
}
} // namespace templarity::native
