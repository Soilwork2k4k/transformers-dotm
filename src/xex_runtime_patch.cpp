// transformers_dotm - ReXGlue Recompiled Project

#include "xex_runtime_patch.h"

#include <algorithm>
#include <array>
#include <cctype>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <optional>
#include <span>
#include <string>

#include <rex/kernel/guest_memory.h>
#include <rex/kernel/title_paths.h>
#include <rex/logging/log_category.h>
#include <rex/result.h>
#include <rex/types.h>

namespace {

constexpr std::array<u8, 16> kPlatformOld = {
    'X', 'B', 'O', 'X', '3', '6', '0', ' ', '8', ',', '0', ',', '0', ',', '0', 0};
constexpr std::array<u8, 16> kPlatformNew = {
    'W', 'I', 'N', ' ', '8', ',', '0', ',', '0', ',', '0', 0, 0, 0, 0, 0};

constexpr std::array<u8, 14> kCoalescedIniName = {
    'c', 'o', 'a', 'l', 'e', 's', 'c', 'e', 'd', '.', 'i', 'n', 'i', 0};
constexpr std::array<u8, 14> kCoalescedIntName = {
    'c', 'o', 'a', 'l', 'e', 's', 'c', 'e', 'd', '.', 'i', 'n', 't', 0};

struct XexImageRange {
  u32 address = 0;
  u32 size = 0;
};

u32 ReadBe32(const u8* data) {
  return (static_cast<u32>(data[0]) << 24) | (static_cast<u32>(data[1]) << 16) |
         (static_cast<u32>(data[2]) << 8) | static_cast<u32>(data[3]);
}

bool ReadImageRange(const std::filesystem::path& xex_path, XexImageRange& out) {
  std::ifstream file(xex_path, std::ios::binary);
  if (!file) {
    return false;
  }
  std::array<u8, 0x400> header{};
  file.read(reinterpret_cast<char*>(header.data()), header.size());
  if (file.gcount() < static_cast<std::streamsize>(header.size())) {
    return false;
  }
  if (std::memcmp(header.data(), "XEX2", 4) != 0) {
    return false;
  }
  const u32 security_offset = ReadBe32(header.data() + 0x10);
  if (security_offset > header.size() - 0x114) {
    return false;
  }
  out.size = ReadBe32(header.data() + security_offset + 0x4);
  out.address = ReadBe32(header.data() + security_offset + 0x110);
  return out.address != 0 && out.size != 0 && out.size <= 0x20000000;
}

std::optional<size_t> FindUnique(std::span<const std::byte> data, std::span<const u8> needle) {
  std::optional<size_t> found;
  const auto* begin = reinterpret_cast<const u8*>(data.data());
  const u8* current = begin;
  const u8* end = begin + data.size();
  while (current + needle.size() <= end) {
    const u8* hit = std::search(current, end, needle.begin(), needle.end());
    if (hit == end) {
      break;
    }
    if (found) {
      return std::nullopt;
    }
    found = static_cast<size_t>(hit - begin);
    current = hit + 1;
  }
  return found;
}

rex::Result<void> WriteGuest(rex::kernel::GuestMemory& memory, u32 address,
                             std::span<const u8> bytes) {
  const std::span<const std::byte> data(reinterpret_cast<const std::byte*>(bytes.data()),
                                        bytes.size());
  auto result = memory.CopyTo(address, data);
  if (result) {
    return result;
  }
  constexpr u32 kPageMask = 0xFFFu;
  const u32 page_start = address & ~kPageMask;
  const u32 page_end = (address + static_cast<u32>(bytes.size()) + kPageMask) & ~kPageMask;
  auto unlocked = memory.Protect(page_start, page_end - page_start,
                                 rex::kernel::GuestProtect::kReadWrite);
  if (!unlocked) {
    return result;
  }
  auto written = memory.CopyTo(address, data);
  (void)memory.Protect(page_start, page_end - page_start, rex::kernel::GuestProtect::kReadOnly);
  return written;
}

bool ParseSha1(const std::string& text, std::array<u8, 20>& out) {
  if (text.size() != 40) {
    return false;
  }
  for (size_t i = 0; i < 20; ++i) {
    auto digit = [](char c) -> int {
      if (c >= '0' && c <= '9') return c - '0';
      if (c >= 'a' && c <= 'f') return c - 'a' + 10;
      if (c >= 'A' && c <= 'F') return c - 'A' + 10;
      return -1;
    };
    const int high = digit(text[i * 2]);
    const int low = digit(text[i * 2 + 1]);
    if (high < 0 || low < 0) {
      return false;
    }
    out[i] = static_cast<u8>((high << 4) | low);
  }
  return true;
}

struct CoalescedHashes {
  std::array<u8, 20> ini{};
  std::array<u8, 20> intl{};
  bool has_ini = false;
  bool has_int = false;
};

CoalescedHashes ReadCoalescedHashes(const std::filesystem::path& game_root) {
  CoalescedHashes hashes;
  std::ifstream file(game_root / "dotm_runtime.ini");
  std::string line;
  while (std::getline(file, line)) {
    const size_t split = line.find('=');
    if (split == std::string::npos) {
      continue;
    }
    std::string key = line.substr(0, split);
    std::string value = line.substr(split + 1);
    auto strip = [](std::string& text) {
      text.erase(std::remove_if(text.begin(), text.end(),
                                [](unsigned char c) { return std::isspace(c) != 0; }),
                 text.end());
    };
    strip(key);
    strip(value);
    if (key == "ini_sha1" && ParseSha1(value, hashes.ini)) {
      hashes.has_ini = true;
    } else if (key == "int_sha1" && ParseSha1(value, hashes.intl)) {
      hashes.has_int = true;
    }
  }
  return hashes;
}

}  // namespace

rex::Result<void> ApplyRuntimeTitlePatches(rex::kernel::TitleRuntime& title) {
  const auto game_root = title.GetTitlePaths().game_root.Get();
  XexImageRange range;
  if (!ReadImageRange(game_root / "default.xex", range)) {
    return rex::Err(rex::ErrorCategory::kValidation,
                    "default.xex is not a supported XEX2 image (expected the base TU0 dump)");
  }

  auto& memory = title.GetGuestMemory();
  auto image = memory.GetReadOnlySpan(range.address, range.size);
  if (!image) {
    return rex::Err(rex::ErrorCategory::kMemory,
                    "cannot read the loaded title image to apply PC patches");
  }

  const auto platform = FindUnique(*image, kPlatformOld);
  if (!platform) {
    const auto already = FindUnique(*image, kPlatformNew);
    if (!already) {
      return rex::Err(rex::ErrorCategory::kValidation,
                      "platform marker is missing from the title image; only base TU0 is supported");
    }
  } else {
    auto written = WriteGuest(memory, range.address + static_cast<u32>(*platform), kPlatformNew);
    if (!written) {
      return written;
    }
    REXLOG_INFO("title image: Scaleform platform set to WIN");
  }

  const auto hashes = ReadCoalescedHashes(game_root);
  if (!hashes.has_ini || !hashes.has_int) {
    REXLOG_WARN("title image: dotm_runtime.ini has no Coalesced hashes; localisation check stays stock");
    return rex::Ok();
  }

  const auto ini_name = FindUnique(*image, kCoalescedIniName);
  const auto int_name = FindUnique(*image, kCoalescedIntName);
  if (!ini_name || !int_name) {
    return rex::Err(rex::ErrorCategory::kValidation,
                    "Coalesced digest table is missing from the title image");
  }

  auto ini = WriteGuest(memory, range.address + static_cast<u32>(*ini_name + kCoalescedIniName.size()),
                        hashes.ini);
  if (!ini) {
    return ini;
  }
  auto intl = WriteGuest(memory, range.address + static_cast<u32>(*int_name + kCoalescedIntName.size()),
                         hashes.intl);
  if (!intl) {
    return intl;
  }
  REXLOG_INFO("title image: Coalesced.ini and Coalesced.int digests updated");
  return rex::Ok();
}
