#include "sha256.h"

#include <array>
#include <cstdint>
#include <cstdio>
#include <cstring>

namespace templarity::core {
namespace {

constexpr std::array<std::uint32_t, 64> kConstants = {
    0x428a2f98U, 0x71374491U, 0xb5c0fbcfU, 0xe9b5dba5U, 0x3956c25bU, 0x59f111f1U, 0x923f82a4U,
    0xab1c5ed5U, 0xd807aa98U, 0x12835b01U, 0x243185beU, 0x550c7dc3U, 0x72be5d74U, 0x80deb1feU,
    0x9bdc06a7U, 0xc19bf174U, 0xe49b69c1U, 0xefbe4786U, 0x0fc19dc6U, 0x240ca1ccU, 0x2de92c6fU,
    0x4a7484aaU, 0x5cb0a9dcU, 0x76f988daU, 0x983e5152U, 0xa831c66dU, 0xb00327c8U, 0xbf597fc7U,
    0xc6e00bf3U, 0xd5a79147U, 0x06ca6351U, 0x14292967U, 0x27b70a85U, 0x2e1b2138U, 0x4d2c6dfcU,
    0x53380d13U, 0x650a7354U, 0x766a0abbU, 0x81c2c92eU, 0x92722c85U, 0xa2bfe8a1U, 0xa81a664bU,
    0xc24b8b70U, 0xc76c51a3U, 0xd192e819U, 0xd6990624U, 0xf40e3585U, 0x106aa070U, 0x19a4c116U,
    0x1e376c08U, 0x2748774cU, 0x34b0bcb5U, 0x391c0cb3U, 0x4ed8aa4aU, 0x5b9cca4fU, 0x682e6ff3U,
    0x748f82eeU, 0x78a5636fU, 0x84c87814U, 0x8cc70208U, 0x90befffaU, 0xa4506cebU, 0xbef9a3f7U,
    0xc67178f2U};

constexpr std::uint32_t rotate(std::uint32_t value, unsigned count) noexcept {
  return (value >> count) | (value << (32U - count));
}

void transform(const std::uint8_t *block, std::array<std::uint32_t, 8> &state) noexcept {
  std::array<std::uint32_t, 64> words{};
  for (std::size_t index = 0; index < 16; ++index) {
    words[index] = (static_cast<std::uint32_t>(block[index * 4]) << 24U) |
                   (static_cast<std::uint32_t>(block[index * 4 + 1]) << 16U) |
                   (static_cast<std::uint32_t>(block[index * 4 + 2]) << 8U) |
                   static_cast<std::uint32_t>(block[index * 4 + 3]);
  }
  for (std::size_t index = 16; index < words.size(); ++index) {
    const std::uint32_t s0 =
        rotate(words[index - 15], 7) ^ rotate(words[index - 15], 18) ^ (words[index - 15] >> 3U);
    const std::uint32_t s1 =
        rotate(words[index - 2], 17) ^ rotate(words[index - 2], 19) ^ (words[index - 2] >> 10U);
    words[index] = words[index - 16] + s0 + words[index - 7] + s1;
  }
  auto working = state;
  for (std::size_t index = 0; index < words.size(); ++index) {
    const std::uint32_t s1 =
        rotate(working[4], 6) ^ rotate(working[4], 11) ^ rotate(working[4], 25);
    const std::uint32_t choice = (working[4] & working[5]) ^ (~working[4] & working[6]);
    const std::uint32_t temporary1 = working[7] + s1 + choice + kConstants[index] + words[index];
    const std::uint32_t s0 =
        rotate(working[0], 2) ^ rotate(working[0], 13) ^ rotate(working[0], 22);
    const std::uint32_t majority =
        (working[0] & working[1]) ^ (working[0] & working[2]) ^ (working[1] & working[2]);
    const std::uint32_t temporary2 = s0 + majority;
    working[7] = working[6];
    working[6] = working[5];
    working[5] = working[4];
    working[4] = working[3] + temporary1;
    working[3] = working[2];
    working[2] = working[1];
    working[1] = working[0];
    working[0] = temporary1 + temporary2;
  }
  for (std::size_t index = 0; index < state.size(); ++index) {
    state[index] += working[index];
  }
}

} // namespace

std::string sha256_identity(std::string_view bytes) {
  std::array<std::uint32_t, 8> state = {0x6a09e667U, 0xbb67ae85U, 0x3c6ef372U, 0xa54ff53aU,
                                        0x510e527fU, 0x9b05688cU, 0x1f83d9abU, 0x5be0cd19U};
  std::size_t offset = 0;
  while (bytes.size() - offset >= 64) {
    transform(reinterpret_cast<const std::uint8_t *>(bytes.data() + offset), state);
    offset += 64;
  }
  std::array<std::uint8_t, 128> tail{};
  const std::size_t remaining = bytes.size() - offset;
  std::memcpy(tail.data(), bytes.data() + offset, remaining);
  tail[remaining] = 0x80U;
  const std::size_t padded = remaining < 56 ? 64 : 128;
  const std::uint64_t bit_length = static_cast<std::uint64_t>(bytes.size()) * UINT64_C(8);
  for (unsigned index = 0; index < 8; ++index) {
    tail[padded - 1 - index] = static_cast<std::uint8_t>(bit_length >> (index * 8U));
  }
  transform(tail.data(), state);
  if (padded == 128) {
    transform(tail.data() + 64, state);
  }
  char encoded[72] = "sha256:";
  for (std::size_t index = 0; index < state.size(); ++index) {
    std::snprintf(encoded + 7 + index * 8, 9, "%08x", state[index]);
  }
  return std::string(encoded, 71);
}

} // namespace templarity::core
