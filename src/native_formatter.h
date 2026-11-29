#ifndef TEMPLARITY_SRC_NATIVE_FORMATTER_H_INCLUDED
#define TEMPLARITY_SRC_NATIVE_FORMATTER_H_INCLUDED

#include "json.h"

#include <templarity/templarity_v0_2.h>

#include <atomic>
#include <chrono>
#include <optional>

namespace templarity::native {

struct Error {
  templarity_v0_2_logical_category category;
  templarity_v0_2_logical_detail detail;
};

struct Output {
  std::string rendered;
  std::vector<templarity_v0_2_generation_span> spans;
  std::optional<Error> error;
};

using Clock = std::chrono::steady_clock;
inline constexpr std::size_t kRenderedMaximum = 8U * 1024U * 1024U;

struct Stop {
  const std::atomic<bool> &cancelled;
  Clock::time_point deadline;

  void check() const {
    if (cancelled.load(std::memory_order_acquire))
      throw Error{TEMPLARITY_V0_2_CATEGORY_CANCELLED, TEMPLARITY_V0_2_DETAIL_HOST_CANCELLATION};
    if (Clock::now() >= deadline)
      throw Error{TEMPLARITY_V0_2_CATEGORY_DEADLINE_EXPIRED,
                  TEMPLARITY_V0_2_DETAIL_EXPIRED_DURING_OPERATION};
  }
};

// Only validated UTF-8 views and formatter-owned literals reach this buffer.
class RenderBuffer {
public:
  void append(std::string_view bytes) {
    if (bytes.size() > kRenderedMaximum - text_.size())
      throw Error{TEMPLARITY_V0_2_CATEGORY_RESOURCE_LIMIT, TEMPLARITY_V0_2_DETAIL_RENDERED_UTF8};
    text_.append(bytes);
  }
  std::size_t size() const noexcept { return text_.size(); }
  const std::string &text() const noexcept { return text_; }
  void truncate(std::size_t size) { text_.resize(size); }
  std::string finish() && { return std::move(text_); }

private:
  std::string text_;
};

struct Input {
  const core::json::Value &context;
  bool generation_prompt;
  bool continuation;
  std::string_view continuation_field;
  bool track_generation;
};

enum class Gemma4 { kStandard, kEdge, kUnsloth };
enum class Formatter {
  kGemma4Standard,
  kGemma4Edge,
  kGemma4Unsloth,
  kSmolLM3Original,
  kSmolLM3Adaptation,
  kQwen25,
  kMistralLegacy,
  kQwen3Hybrid,
  kQwen3Instruct
};

bool candidate_size(std::size_t bytes) noexcept;
std::optional<Formatter> identify(std::size_t bytes, const templarity_v0_2_sha256 &digest) noexcept;
bool eligible(Formatter formatter, const Input &input, const Stop &stop);
Output render(Formatter formatter, const Input &input, const Stop &stop);

// Size is only a fast negative check. The exact selected-source digest authorizes dispatch.
bool gemma4_eligible(const Input &input, const Stop &stop);
Output render_gemma4(Gemma4 variant, const Input &input, const Stop &stop);
bool chatml_eligible(Formatter formatter, const Input &input, const Stop &stop);
Output render_chatml(Formatter formatter, const Input &input, const Stop &stop);
bool mistral_eligible(const Input &input, const Stop &stop);
Output render_mistral(const Input &input, const Stop &stop);

} // namespace templarity::native

#endif
