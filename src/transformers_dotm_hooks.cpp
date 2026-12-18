// transformers_dotm - ReXGlue Recompiled Project

#include <rex/memory/mapped_ptr.h>
#include <rex/ppc/context.h>
#include <rex/ppc/hook.h>

#include <cstring>

#include "generated/default/transformers_dotm_funcs.h"

// The 960x540 render base made UFont::GetScalingFactor produce ~33% larger
// text. Canvas subtitles are the only text that should keep the old 720p
// proportions; HUD and Scaleform menus are unaffected.
namespace {

constexpr float kSubtitleScale = 0.75f;
// sub_829551E8 advances the subtitle layout by a fixed 24 px per line.
constexpr int kSubtitleLineStepOriginal = 24;
constexpr int kSubtitleLineStepScaled = 18;

int g_subtitle_draw_depth = 0;

struct SubtitleDrawScope {
  SubtitleDrawScope() { ++g_subtitle_draw_depth; }
  ~SubtitleDrawScope() { --g_subtitle_draw_depth; }
};

using rex::u32;
using rex::u8;

u8* Guest(u8* base, u32 address) {
  return rex::memory::GuestPtr(base, address);
}

u32 ReadBe32(const void* ptr) {
  u32 value = 0;
  std::memcpy(&value, ptr, sizeof(value));
  return __builtin_bswap32(value);
}

void WriteBe32(void* ptr, u32 value) {
  value = __builtin_bswap32(value);
  std::memcpy(ptr, &value, sizeof(value));
}

float ReadGuestFloat(u8* base, u32 address) {
  const u32 bits = ReadBe32(Guest(base, address));
  float value = 0.0f;
  std::memcpy(&value, &bits, sizeof(value));
  return value;
}

void WriteGuestFloat(u8* base, u32 address, float value) {
  u32 bits = 0;
  std::memcpy(&bits, &value, sizeof(bits));
  WriteBe32(Guest(base, address), bits);
}

}  // namespace

REX_DETOUR(sub_82AAE8D8, void, (PPCContext& ctx)) {
  SubtitleDrawScope scope;
  original(ctx);
}

REX_DETOUR(sub_828E9960, void, (PPCContext& ctx)) {
  SubtitleDrawScope scope;
  original(ctx);
}

// sub_82B22630 wraps subtitle text into lines using the layout scale fields.
REX_DETOUR(sub_82B22630, void, (PPCContext& ctx)) {
  u8* base = rex::ppc::GetBoundThread().base;
  const u32 layout = ctx.r3.u32;
  if (g_subtitle_draw_depth > 0 && base && layout) {
    const float scale_x = ReadGuestFloat(base, layout + 16);
    const float scale_y = ReadGuestFloat(base, layout + 20);
    WriteGuestFloat(base, layout + 16, scale_x * kSubtitleScale);
    WriteGuestFloat(base, layout + 20, scale_y * kSubtitleScale);
  }
  original(ctx);
}

// sub_82B26B88 measures text for centering.
REX_DETOUR(sub_82B26B88, void, (PPCContext& ctx)) {
  u8* base = rex::ppc::GetBoundThread().base;
  const u32 width_ptr = ctx.r4.u32;
  const u32 height_ptr = ctx.r5.u32;
  original(ctx);
  if (g_subtitle_draw_depth > 0 && base && width_ptr && height_ptr) {
    const int width = static_cast<int>(ReadBe32(Guest(base, width_ptr)));
    const int height = static_cast<int>(ReadBe32(Guest(base, height_ptr)));
    WriteBe32(Guest(base, width_ptr), static_cast<u32>(width * kSubtitleScale));
    WriteBe32(Guest(base, height_ptr), static_cast<u32>(height * kSubtitleScale));
  }
}

// sub_82B2B430 draws glyphs with the horizontal/vertical scale multipliers in
// f3/f4.
REX_DETOUR(sub_82B2B430, void, (PPCContext& ctx)) {
  if (g_subtitle_draw_depth > 0) {
    ctx.f3.f64 = static_cast<double>(static_cast<float>(ctx.f3.f64) * kSubtitleScale);
    ctx.f4.f64 = static_cast<double>(static_cast<float>(ctx.f4.f64) * kSubtitleScale);
  }
  original(ctx);
}

// sub_829551E8 opens each subtitle line with a hardcoded 24 px y decrement.
REX_DETOUR(sub_829551E8, void, (PPCContext& ctx)) {
  u8* base = rex::ppc::GetBoundThread().base;
  const u32 layout = ctx.r5.u32;
  if (g_subtitle_draw_depth > 0 && base && layout) {
    const int y = static_cast<int>(ReadBe32(Guest(base, layout + 12)));
    WriteBe32(Guest(base, layout + 12),
              static_cast<u32>(y + (kSubtitleLineStepOriginal - kSubtitleLineStepScaled)));
  }
  original(ctx);
}

// The game builds the Bink sound track list as 0..4 plus (language index + 5).
// The .bik movies only carry voice tracks 5..9 (ENG FRA ITA DEU ESN), so RUS
// (10) and POL (11) select missing tracks and cutscene voices go silent.
// Fall back to the English track for those two.
REX_DETOUR(sub_828DBC38, u32, ()) {
  const u32 index = original();
  return index >= 5 ? 0 : index;
}
