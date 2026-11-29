#ifndef TEMPLARITY_SRC_NATIVE_TEXT_H_INCLUDED
#define TEMPLARITY_SRC_NATIVE_TEXT_H_INCLUDED

#include "native_formatter.h"

namespace templarity::native {

std::string_view trim(std::string_view text);
std::string_view rtrim(std::string_view text);
std::string float_text(double value);

using core::json::Type;
using core::json::Value;
using Values = std::vector<Value>;

inline bool is(const Value *value, Type kind) { return value && value->type == kind; }
inline const Value *get(const Value *value, std::string_view key) {
  return is(value, Type::kObject) ? value->find(key) : nullptr;
}
inline std::string_view string(const Value *value) {
  return is(value, Type::kString) ? std::string_view(value->string) : std::string_view{};
}
inline const Values &array(const Value *value) {
  static const Values empty;
  return is(value, Type::kArray) ? value->array : empty;
}

class LoopBudget {
public:
  explicit LoopBudget(const Stop &stop) : stop_(stop) {}
  void count(std::size_t n = 1);

private:
  const Stop &stop_;
  std::size_t left_ = 100000;
};

// The native formatters admit only "content" continuation. Overlay the marker
// on the selected string instead of cloning the already decoded context.
class Continuation {
public:
  Continuation(const Input &input, const Values &messages, const Stop &stop);
  std::string_view text(const Value *value) const {
    return value && value == selected_ ? marked_ : string(value);
  }
  void finish(RenderBuffer &output) const;

private:
  const Value *selected_ = nullptr;
  std::string marked_;
};

} // namespace templarity::native
#endif
