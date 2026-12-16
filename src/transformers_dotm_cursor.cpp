// Native game cursor overlay for menus.
// Draws the Cursor_GFXD arrow extracted from TransGame.xxx over the title's
// menus and feeds the host mouse into the GFx movie as real mouse events
// (move/hover/left click), with RMB and wheel mapped to menu navigation.

#include "transformers_dotm_cursor.h"
#include "cursor_sprite_rgba.inc"

#include <imgui.h>
#include <imgui_internal.h>

#include <rex/hid/input_system.h>
#include <rex/input_keys.h>
#include <rex/kernel/heap.h>
#include <rex/memory/mapped_ptr.h>
#include <rex/module.h>
#include <rex/ppc/context.h>
#include <rex/ppc/hook.h>
#include <rex/types.h>
#include <rex/ui/ui_event.h>
#include <rex/ui/ui_system.h>

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdarg>
#include <cstdio>
#include <cstring>
#include <ctime>
#include <deque>
#include <memory>
#include <mutex>
#include <string>
#include <unordered_map>

#if defined(_WIN32)
#include <windows.h>
#endif

REX_IMPORT(sub_83336988, GfxHandleEvent, rex::u32(rex::u32, rex::u32));
REX_IMPORT(sub_83336838, GfxHitTest, rex::u32(rex::u32, rex::u32, rex::u32, rex::u32, rex::u32));
REX_IMPORT(sub_8333AAF8, GfxSetFocus, void(rex::u32, rex::u32, rex::u32));

namespace {

using rex::u16;
using rex::u32;
using rex::u64;
using rex::u8;

constexpr u32 kMovieObjectOffset = 48;
constexpr u32 kMovieVisibilityOffset = 68;
constexpr u32 kMovieFocusOffset = 80;
constexpr u32 kMovieInputOffset = 84;
constexpr u32 kWrapperInnerOffset = 52;

constexpr u32 kInnerInputStateOffset = 292;
constexpr u32 kInnerMouseCountOffset = 2484;
constexpr u32 kInnerRootOffset = 48;
constexpr u32 kInnerTransformXScaleOffset = 120;
constexpr u32 kInnerTransformYScaleOffset = 124;
constexpr u32 kInnerTransformXOffset = 128;
constexpr u32 kInnerTransformYOffset = 132;
constexpr u32 kInnerViewportPixelsOffset = 72;  // s32 x, y, width, height
constexpr u32 kInnerVisibleRectOffset = 144;    // f32 derived visible rect
constexpr u32 kInnerFocusSlotsOffset = 9384;    // 15 slots * 52 bytes
constexpr u32 kInnerFocusSlotStride = 52;
constexpr u32 kInnerFocusPointerOffset = 20;    // RefCounted* focused character
constexpr u32 kInnerControllerFocusIndexOffset = 10220;  // byte per controller
constexpr u32 kInnerFocusSlotCount = 15;

constexpr float kFooterStageYMin = 618.0f;
constexpr float kFooterStageYMax = 660.0f;
constexpr float kFooterStageSplitX = 920.0f;
constexpr float kFooterLeftCenterX = 868.0f;
constexpr float kFooterRightCenterX = 972.0f;
constexpr float kFooterCenterY = 638.0f;
constexpr float kFooterSampleX = 780.0f;

// PauseMenu draws its footer lower and further right than the FrontEnd menu.
constexpr float kPauseFooterStageYMin = 640.0f;
constexpr float kPauseFooterStageYMax = 692.0f;
constexpr float kPauseFooterStageSplitX = 963.0f;
constexpr float kPauseFooterLeftCenterX = 903.0f;
constexpr float kPauseFooterRightCenterX = 1015.0f;
constexpr float kPauseFooterCenterY = 663.0f;
constexpr float kPauseFooterSampleX = 760.0f;

// GFx DisplayObject parent pointer; used to map text/child hits to OptionStepper rows.
constexpr u32 kDisplayObjectParentOffset = 0x20;
constexpr int kMaxParentClimb = 16;

constexpr u16 kPadDPadUp = 0x0001;
constexpr u16 kPadDPadDown = 0x0002;
constexpr u16 kPadA = 0x1000;
constexpr u16 kPadB = 0x2000;

std::atomic<float> g_host_display_width{1920.0f};
std::atomic<float> g_host_display_height{1080.0f};

const char* CursorLogPath() {
  static char path[MAX_PATH] = {};
  if (path[0]) {
    return path;
  }
#if defined(_WIN32)
  char temp[MAX_PATH] = {};
  const DWORD length = GetTempPathA(MAX_PATH, temp);
  if (length == 0 || length >= MAX_PATH) {
    return nullptr;
  }
  std::snprintf(path, sizeof(path), "%sdotm_menu.log", temp);
#else
  std::snprintf(path, sizeof(path), "/tmp/dotm_menu.log");
#endif
  return path;
}

std::mutex g_file_mutex;

void CursorLog(const char* format, ...) {
  char buffer[512];
  va_list args;
  va_start(args, format);
  auto now = std::chrono::system_clock::now().time_since_epoch();
  auto ms = std::chrono::duration_cast<std::chrono::milliseconds>(now) % 1000;
  std::time_t seconds = std::chrono::system_clock::to_time_t(std::chrono::system_clock::now());
  std::tm local{};
  localtime_s(&local, &seconds);
  int prefix = std::snprintf(buffer, sizeof(buffer), "%02d:%02d:%02d.%03d [cursor] ",
                             local.tm_hour, local.tm_min, local.tm_sec,
                             static_cast<int>(ms.count()));
  std::vsnprintf(buffer + prefix, sizeof(buffer) - prefix, format, args);
  va_end(args);
  std::lock_guard lock(g_file_mutex);
  const char* path = CursorLogPath();
  if (!path) {
    return;
  }
  std::FILE* file = std::fopen(path, "ab");
  if (!file) {
    return;
  }
  std::fwrite(buffer, 1, std::strlen(buffer), file);
  std::fputc('\n', file);
  std::fclose(file);
}

rex::u8* Guest(rex::u8* base, rex::u32 address) {
  return rex::memory::GuestPtr(base, address);
}

u16 ReadBe16(const void* ptr) {
  u16 value = 0;
  std::memcpy(&value, ptr, sizeof(value));
  return __builtin_bswap16(value);
}

void WriteBe16(void* ptr, u16 value) {
  value = __builtin_bswap16(value);
  std::memcpy(ptr, &value, sizeof(value));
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

float ReadGuestFloat(rex::u8* base, u32 address) {
  const u32 bits = ReadBe32(Guest(base, address));
  float value = 0.0f;
  std::memcpy(&value, &bits, sizeof(value));
  return value;
}

void WriteGuestFloat(void* ptr, float value) {
  u32 bits = 0;
  std::memcpy(&bits, &value, sizeof(bits));
  WriteBe32(ptr, bits);
}

std::string ReadMovieName(rex::u8* base, u32 wrapper) {
  if (!base || !wrapper) {
    return {};
  }
  rex::u8* w = Guest(base, wrapper);
  const u32 data = ReadBe32(w + 0);
  const u32 num = ReadBe32(w + 4);
  if (data < 0x10000 || data >= 0xFFF00000 || num == 0 || num > 128) {
    return {};
  }
  rex::u8* p = Guest(base, data);
  std::string out;
  out.reserve(num);
  for (u32 i = 0; i < num; ++i) {
    const u16 c = ReadBe16(p + i * 2);
    if (c == 0) {
      break;
    }
    if (c < 0x20 || c > 0x7E) {
      out.clear();
      break;
    }
    out.push_back(static_cast<char>(c));
  }
  if (!out.empty()) {
    return out;
  }
  // Fall back to narrow characters if the name is not UTF-16BE.
  std::string narrow;
  for (u32 i = 0; i < num; ++i) {
    const u8 c = p[i];
    if (c == 0) {
      break;
    }
    if (c < 0x20 || c > 0x7E) {
      return {};
    }
    narrow.push_back(static_cast<char>(c));
  }
  return narrow;
}

std::string ToLowerAscii(std::string text) {
  for (char& c : text) {
    if (c >= 'A' && c <= 'Z') {
      c = static_cast<char>(c - 'A' + 'a');
    }
  }
  return text;
}

bool IsMenuMovieName(const std::string& name) {
  if (name.empty()) {
    return false;
  }
  const std::string lower = ToLowerAscii(name);
  static const char* const kRejected[] = {
      "cursor", "hud", "load", "startup", "intro", "logo", "splash",
      "cinematic", "video", "bink", "ingame", "gameplay", "credits"};
  for (const char* token : kRejected) {
    if (lower.find(token) != std::string::npos) {
      return false;
    }
  }
  static const char* const kAccepted[] = {"ui_", "frontend", "lobby", "menu", "pause"};
  for (const char* token : kAccepted) {
    if (lower.find(token) != std::string::npos) {
      return true;
    }
  }
  return false;
}

struct MovieEntry {
  u32 movie = 0;
  u32 inner = 0;
  std::string name;
  bool visible = false;
  bool focus = false;
  bool input = false;
  bool is_menu = false;
  u64 serial = 0;
};

struct PadAction {
  u16 bits = 0;
  std::chrono::milliseconds hold{70};
  std::chrono::milliseconds gap{55};
};

enum class HostInputType : u32 {
  kMove = 1,
  kButtonDown = 2,
  kButtonUp = 3,
  kWheel = 4,
};

struct HostInputEvent {
  HostInputType type = HostInputType::kMove;
  float x = 0.0f;
  float y = 0.0f;
  u32 button = 0;
  float wheel = 0.0f;
};

enum class FrameStepKind : u8 {
  kMouseMove,
  kButtonDown,
  kButtonUp,
  kKeyDown,
  kKeyUp,
};

struct FrameStep {
  FrameStepKind kind = FrameStepKind::kMouseMove;
  u32 inner = 0;
  float x = 0.0f;
  float y = 0.0f;
  u32 key_code = 0;
};

std::mutex g_mutex;
std::unordered_map<u32, MovieEntry> g_movies;
std::atomic<bool> g_menu_active{false};
u32 g_active_inner = 0;
u64 g_next_serial = 0;
std::deque<HostInputEvent> g_host_events;
std::deque<FrameStep> g_frame_queue;
std::deque<PadAction> g_pad_queue;
u16 g_active_pad_bits = 0;
std::chrono::steady_clock::time_point g_hold_until{};
std::chrono::steady_clock::time_point g_gap_until{};

rex::kernel::ISystemHeap* g_guest_heap = nullptr;
u32 g_event_scratch = 0;

// Game-thread only: last hovered interactive menu point and footer click state.
bool g_last_hover_valid = false;
u32 g_last_hover_inner = 0;
float g_last_hover_x = 0.0f;
float g_last_hover_y = 0.0f;
int g_footer_down_kind = 0;  // 1 accept, 2 back
int g_footer_down_side = 0;  // 1 left, 2 right
u32 g_pause_row_container = 0;  // mc_subMenu parent shared by OptionStepper rows

void RefreshMenuStateLocked() {
  const MovieEntry* best = nullptr;
  for (const auto& [self, entry] : g_movies) {
    (void)self;
    if (!entry.is_menu || !entry.visible || !(entry.input || entry.focus) || !entry.inner) {
      continue;
    }
    if (!best || entry.serial > best->serial) {
      best = &entry;
    }
  }
  const bool active = best != nullptr;
  const u32 new_inner = active ? best->inner : 0;
  const bool changed = active != g_menu_active.load(std::memory_order_relaxed) ||
                       new_inner != g_active_inner;
  g_menu_active.store(active, std::memory_order_relaxed);
  g_active_inner = new_inner;
  if (active) {
    if (changed) {
      CursorLog("menu active=1 inner=%08X name='%s'", new_inner, best->name.c_str());
    }
  } else {
    if (changed) {
      CursorLog("menu active=0");
    }
    g_host_events.clear();
    g_frame_queue.clear();
    g_pad_queue.clear();
    g_active_pad_bits = 0;
  }
  if (changed) {
    g_frame_queue.clear();
  }
}

void ReadMovieFlags(rex::u8* base, u32 movie, MovieEntry& entry) {
  rex::u8* object = Guest(base, movie);
  entry.visible = ReadBe32(object + kMovieVisibilityOffset) != 0;
  entry.focus = ReadBe32(object + kMovieFocusOffset) != 0;
  entry.input = ReadBe32(object + kMovieInputOffset) != 0;
}

void UpdateMovieFromMemory(rex::u8* base, u32 self, bool log_change) {
  if (!base || !self) {
    return;
  }
  rex::u8* self_ptr = Guest(base, self);
  const u32 movie = ReadBe32(self_ptr + kMovieObjectOffset);
  if (!movie) {
    return;
  }

  MovieEntry updated;
  updated.movie = movie;
  ReadMovieFlags(base, movie, updated);
  rex::u8* wrapper = Guest(base, movie);
  updated.inner = ReadBe32(wrapper + kWrapperInnerOffset);
  updated.name = ReadMovieName(base, movie);
  updated.is_menu = IsMenuMovieName(updated.name);

  {
    std::lock_guard lock(g_mutex);
    auto& stored = g_movies[self];
    const bool had_entry = stored.movie != 0;
    const bool changed = !had_entry || stored.movie != updated.movie ||
                         stored.inner != updated.inner || stored.name != updated.name ||
                         stored.is_menu != updated.is_menu ||
                         stored.visible != updated.visible || stored.focus != updated.focus ||
                         stored.input != updated.input;
    const bool was_active = had_entry && stored.is_menu && stored.visible &&
                            (stored.input || stored.focus) && stored.inner != 0;
    const bool now_active = updated.is_menu && updated.visible &&
                            (updated.input || updated.focus) && updated.inner != 0;
    const bool same_movie = had_entry && stored.movie == updated.movie &&
                            stored.inner == updated.inner && stored.name == updated.name;
    if (same_movie && !(!was_active && now_active)) {
      updated.serial = stored.serial;
    } else {
      updated.serial = ++g_next_serial;
    }
    stored = updated;
    if (log_change && changed) {
      CursorLog("movie %08X self=%08X name='%s' inner=%08X vis=%d in=%d focus=%d menu=%d",
                movie, self, updated.name.c_str(), updated.inner, updated.visible ? 1 : 0,
                updated.input ? 1 : 0, updated.focus ? 1 : 0, updated.is_menu ? 1 : 0);
    }
    RefreshMenuStateLocked();
  }

  if (updated.is_menu && updated.inner) {
    rex::u8* inner_ptr = Guest(base, updated.inner);
    if (ReadBe32(inner_ptr + kInnerMouseCountOffset) == 0) {
      WriteBe32(inner_ptr + kInnerMouseCountOffset, 1);
      CursorLog("mouseCount=1 inner=%08X name='%s'", updated.inner, updated.name.c_str());
    }
  }
}

void RemoveMovie(u32 self) {
  if (!self) {
    return;
  }
  std::lock_guard lock(g_mutex);
  const auto it = g_movies.find(self);
  if (it != g_movies.end()) {
    CursorLog("movie %08X closed (name='%s' vis=%d in=%d focus=%d)", it->second.movie,
              it->second.name.c_str(), it->second.visible ? 1 : 0, it->second.input ? 1 : 0,
              it->second.focus ? 1 : 0);
    g_movies.erase(it);
    RefreshMenuStateLocked();
  }
}

void LogMovieState(const char* tag, rex::u8* base, u32 self) {
  if (!base || !self) {
    CursorLog("%s self=%08X base=%d", tag, self, base ? 1 : 0);
    return;
  }
  const u32 movie = ReadBe32(Guest(base, self + kMovieObjectOffset));
  if (!movie) {
    CursorLog("%s self=%08X movie=0", tag, self);
    return;
  }
  rex::u8* object = Guest(base, movie);
  const u32 inner = ReadBe32(object + kWrapperInnerOffset);
  const std::string name = ReadMovieName(base, movie);
  CursorLog("%s self=%08X movie=%08X inner=%08X name='%s' started=%u vis=%u focus=%u in=%u", tag,
            self, movie, inner, name.c_str(), ReadBe32(object + 64),
            ReadBe32(object + kMovieVisibilityOffset), ReadBe32(object + kMovieFocusOffset),
            ReadBe32(object + kMovieInputOffset));
}

void RequestPadAction(u16 bits, int hold_ms = 70, int gap_ms = 55) {
  if (!bits) {
    return;
  }
  std::lock_guard lock(g_mutex);
  if (!g_menu_active.load(std::memory_order_relaxed)) {
    return;
  }
  if (g_pad_queue.size() >= 6) {
    return;
  }
  PadAction action;
  action.bits = bits;
  action.hold = std::chrono::milliseconds(hold_ms);
  action.gap = std::chrono::milliseconds(gap_ms);
  g_pad_queue.push_back(action);
}

void QueueKeyTapLocked(u32 inner, u32 key_code) {
  if (!inner || g_frame_queue.size() + 2 > 32) {
    return;
  }
  FrameStep down;
  down.kind = FrameStepKind::kKeyDown;
  down.inner = inner;
  down.key_code = key_code;
  FrameStep up;
  up.kind = FrameStepKind::kKeyUp;
  up.inner = inner;
  up.key_code = key_code;
  g_frame_queue.push_back(down);
  g_frame_queue.push_back(up);
}

void QueueKeyTap(u32 inner, u32 key_code) {
  std::lock_guard lock(g_mutex);
  if (!g_menu_active.load(std::memory_order_relaxed)) {
    return;
  }
  QueueKeyTapLocked(inner, key_code);
}

void QueueHoverClick(u32 inner, float host_x, float host_y) {
  std::lock_guard lock(g_mutex);
  if (!g_menu_active.load(std::memory_order_relaxed) || !inner ||
      g_frame_queue.size() + 3 > 32) {
    return;
  }
  FrameStep move;
  move.kind = FrameStepKind::kMouseMove;
  move.inner = inner;
  move.x = host_x;
  move.y = host_y;
  FrameStep down;
  down.kind = FrameStepKind::kButtonDown;
  down.inner = inner;
  down.x = host_x;
  down.y = host_y;
  FrameStep up;
  up.kind = FrameStepKind::kButtonUp;
  up.inner = inner;
  up.x = host_x;
  up.y = host_y;
  g_frame_queue.push_back(move);
  g_frame_queue.push_back(down);
  g_frame_queue.push_back(up);
}

void RequestBackEscape() {
  std::lock_guard lock(g_mutex);
  if (!g_menu_active.load(std::memory_order_relaxed) || !g_active_inner) {
    return;
  }
  const u32 inner = g_active_inner;
  const size_t before = g_frame_queue.size();
  QueueKeyTapLocked(inner, 27);
  if (g_frame_queue.size() != before) {
    static std::atomic<int> logs{0};
    if (logs.fetch_add(1, std::memory_order_relaxed) < 12) {
      CursorLog("back request -> esc key inner=%08X", inner);
    }
  }
}

void PushHostInput(const HostInputEvent& event) {
  std::lock_guard lock(g_mutex);
  if (!g_menu_active.load(std::memory_order_relaxed)) {
    return;
  }
  if (event.type == HostInputType::kMove && !g_host_events.empty() &&
      g_host_events.back().type == HostInputType::kMove) {
    g_host_events.back().x = event.x;
    g_host_events.back().y = event.y;
    return;
  }
  if (g_host_events.size() >= 96) {
    if (event.type == HostInputType::kMove) {
      return;
    }
    for (auto it = g_host_events.begin(); it != g_host_events.end(); ++it) {
      if (it->type == HostInputType::kMove) {
        g_host_events.erase(it);
        break;
      }
    }
    if (g_host_events.size() >= 96) {
      return;
    }
  }
  g_host_events.push_back(event);
}

u16 PollInjectedPadBits(std::chrono::steady_clock::time_point now) {
  std::lock_guard lock(g_mutex);
  if (!g_menu_active.load(std::memory_order_relaxed)) {
    g_pad_queue.clear();
    g_active_pad_bits = 0;
    return 0;
  }
  if (g_active_pad_bits != 0) {
    if (now < g_hold_until) {
      return g_active_pad_bits;
    }
    g_active_pad_bits = 0;
    g_gap_until = now + std::chrono::milliseconds(55);
  }
  if (!g_pad_queue.empty() && now >= g_gap_until) {
    const PadAction action = g_pad_queue.front();
    g_pad_queue.pop_front();
    g_active_pad_bits = action.bits;
    g_hold_until = now + action.hold;
    g_gap_until = now + action.hold + action.gap;
    return g_active_pad_bits;
  }
  return 0;
}

bool EnsureEventScratch() {
  if (g_event_scratch) {
    return true;
  }
  if (!g_guest_heap) {
    static std::atomic<int> logs{0};
    if (logs.fetch_add(1, std::memory_order_relaxed) < 4) {
      CursorLog("event scratch unavailable: no guest heap");
    }
    return false;
  }
  const u32 address = g_guest_heap->SystemHeapAlloc(0x100, 0x20);
  if (!address) {
    static std::atomic<int> logs{0};
    if (logs.fetch_add(1, std::memory_order_relaxed) < 4) {
      CursorLog("event scratch allocation failed");
    }
    return false;
  }
  g_event_scratch = address;
  CursorLog("event scratch=%08X", address);
  return true;
}

u32 HitTestAtStage(PPCContext& ctx, rex::u8* base, u32 inner_addr, float stage_x,
                   float stage_y) {
  if (!EnsureEventScratch()) {
    return 0;
  }
  rex::u8* point = Guest(base, g_event_scratch + 0x40);
  WriteGuestFloat(point + 0, stage_x * 20.0f);
  WriteGuestFloat(point + 4, stage_y * 20.0f);
  return GfxHitTest(ctx, base, inner_addr, g_event_scratch + 0x40, 0, 0, 0);
}

u32 GetFocusPointer(rex::u8* base, rex::u8* inner) {
  if (!base || !inner) {
    return 0;
  }
  const u32 index = inner[kInnerControllerFocusIndexOffset];
  if (index >= kInnerFocusSlotCount) {
    return 0;
  }
  // The slot stores a refcounted wrapper whose +4 field is the character pointer.
  const u32 block = ReadBe32(inner + kInnerFocusSlotsOffset +
                             index * kInnerFocusSlotStride + kInnerFocusPointerOffset);
  if (block < 0x10000 || block >= 0x80000000 || (block & 3) != 0) {
    return 0;
  }
  const u32 target = ReadBe32(Guest(base, block) + 4);
  if (target < 0x10000 || target >= 0x80000000 || (target & 3) != 0) {
    return 0;
  }
  return target;
}

void FocusGfxOnTarget(PPCContext& ctx, rex::u8* base, rex::u8* inner, u32 inner_addr,
                      u32 target) {
  if (!target) {
    return;
  }
  const u32 current = GetFocusPointer(base, inner);
  if (current == target) {
    return;
  }
  GfxSetFocus(ctx, base, inner_addr, target, 0);
  static std::atomic<int> focus_logs{0};
  if (focus_logs.fetch_add(1, std::memory_order_relaxed) < 64) {
    CursorLog("hover focus inner=%08X old=%08X target=%08X now=%08X", inner_addr, current,
              target, GetFocusPointer(base, inner));
  }
}

bool MapHostToStage(rex::u8* base, u32 inner_addr, float host_x, float host_y, float& stage_x,
                    float& stage_y) {
  const int viewport_x = static_cast<int>(ReadBe32(Guest(base, inner_addr + kInnerViewportPixelsOffset)));
  const int viewport_y = static_cast<int>(ReadBe32(Guest(base, inner_addr + kInnerViewportPixelsOffset + 4)));
  const int viewport_w = static_cast<int>(ReadBe32(Guest(base, inner_addr + kInnerViewportPixelsOffset + 8)));
  const int viewport_h = static_cast<int>(ReadBe32(Guest(base, inner_addr + kInnerViewportPixelsOffset + 12)));
  const float host_w = g_host_display_width.load(std::memory_order_relaxed);
  const float host_h = g_host_display_height.load(std::memory_order_relaxed);
  if (host_w <= 1.0f || host_h <= 1.0f) {
    return false;
  }
  float view_x = host_x;
  float view_y = host_y;
  if (viewport_w > 64 && viewport_h > 64 && viewport_w < 8192 && viewport_h < 8192) {
    view_x = static_cast<float>(viewport_x) + host_x * (viewport_w / host_w);
    view_y = static_cast<float>(viewport_y) + host_y * (viewport_h / host_h);
  }
  const float scale_x = ReadGuestFloat(base, inner_addr + kInnerTransformXScaleOffset);
  const float scale_y = ReadGuestFloat(base, inner_addr + kInnerTransformYScaleOffset);
  stage_x = view_x * scale_x + ReadGuestFloat(base, inner_addr + kInnerTransformXOffset);
  stage_y = view_y * scale_y + ReadGuestFloat(base, inner_addr + kInnerTransformYOffset);
  return true;
}

void EnsureFocusForInjectedPad(PPCContext& ctx, rex::u8* base, u32 inner_addr) {
  if (!inner_addr) {
    return;
  }
  rex::u8* inner = Guest(base, inner_addr);
  if (!inner || ReadBe32(inner + kInnerRootOffset) == 0 ||
      GetFocusPointer(base, inner) != 0) {
    return;
  }
  if (!g_last_hover_valid || g_last_hover_inner != inner_addr) {
    return;
  }
  float stage_x = 0.0f;
  float stage_y = 0.0f;
  if (!MapHostToStage(base, inner_addr, g_last_hover_x, g_last_hover_y, stage_x, stage_y)) {
    return;
  }
  const u32 target = HitTestAtStage(ctx, base, inner_addr, stage_x, stage_y);
  if (!target) {
    return;
  }
  GfxSetFocus(ctx, base, inner_addr, target, 0);
  static std::atomic<int> logs{0};
  if (logs.fetch_add(1, std::memory_order_relaxed) < 16) {
    CursorLog("pad focus inner=%08X target=%08X", inner_addr, target);
  }
}

void LogTransformOnce(rex::u8* base, u32 inner) {
  static u32 logged_inner = 0;
  if (logged_inner == inner) {
    return;
  }
  logged_inner = inner;
  CursorLog("transform inner=%08X x=%.4f y=%.4f ox=%.4f oy=%.4f "
            "vp=%d,%d,%dx%d rect=%.1f,%.1f,%.1f,%.1f in48=%08X mouseCount=%u",
            inner, ReadGuestFloat(base, inner + kInnerTransformXScaleOffset),
            ReadGuestFloat(base, inner + kInnerTransformYScaleOffset),
            ReadGuestFloat(base, inner + kInnerTransformXOffset),
            ReadGuestFloat(base, inner + kInnerTransformYOffset),
            static_cast<int>(ReadBe32(Guest(base, inner + kInnerViewportPixelsOffset))),
            static_cast<int>(ReadBe32(Guest(base, inner + kInnerViewportPixelsOffset + 4))),
            static_cast<int>(ReadBe32(Guest(base, inner + kInnerViewportPixelsOffset + 8))),
            static_cast<int>(ReadBe32(Guest(base, inner + kInnerViewportPixelsOffset + 12))),
            ReadGuestFloat(base, inner + kInnerVisibleRectOffset),
            ReadGuestFloat(base, inner + kInnerVisibleRectOffset + 4),
            ReadGuestFloat(base, inner + kInnerVisibleRectOffset + 8),
            ReadGuestFloat(base, inner + kInnerVisibleRectOffset + 12),
            ReadBe32(Guest(base, inner + kInnerRootOffset)),
            ReadBe32(Guest(base, inner + kInnerMouseCountOffset)));
}

void FlushHostInput(PPCContext& ctx, rex::u8* base, u32 self) {
  if (!base || !self) {
    return;
  }
  std::deque<HostInputEvent> events;
  bool has_frame_step = false;
  FrameStep frame_step;
  bool is_prompt_movie = false;
  bool is_pause_movie = false;
  {
    std::lock_guard lock(g_mutex);
    if (!g_menu_active.load(std::memory_order_relaxed) || g_active_inner != self) {
      return;
    }
    events.swap(g_host_events);
    while (!g_frame_queue.empty() && g_frame_queue.front().inner != self) {
      g_frame_queue.pop_front();
    }
    if (!g_frame_queue.empty()) {
      frame_step = g_frame_queue.front();
      g_frame_queue.pop_front();
      has_frame_step = true;
    }
    if (events.empty() && !has_frame_step) {
      return;
    }
    for (const auto& [self_addr, entry] : g_movies) {
      (void)self_addr;
      if (entry.inner == self && entry.is_menu && !entry.name.empty()) {
        const std::string lower = ToLowerAscii(entry.name);
        is_prompt_movie = lower.find("messageprompt") != std::string::npos;
        is_pause_movie = lower.find("pause") != std::string::npos;
        break;
      }
    }
  }

  rex::u8* inner = Guest(base, self);
  if (g_last_hover_inner != self) {
    g_last_hover_valid = false;
    g_last_hover_inner = self;
    g_footer_down_kind = 0;
    g_footer_down_side = 0;
    g_pause_row_container = 0;
  }
  if (ReadBe32(inner + kInnerMouseCountOffset) == 0) {
    WriteBe32(inner + kInnerMouseCountOffset, 1);
    CursorLog("mouseCount=1 inner=%08X (flush)", self);
  }
  LogTransformOnce(base, self);

  if (ReadBe32(inner + kInnerRootOffset) == 0) {
    static std::atomic<int> drop_logs{0};
    if (drop_logs.fetch_add(1, std::memory_order_relaxed) < 8) {
      CursorLog("drop %u events: inner+48=0 inner=%08X", static_cast<u32>(events.size()), self);
    }
    return;
  }
  if (!EnsureEventScratch()) {
    return;
  }

  const int viewport_x = static_cast<int>(ReadBe32(inner + kInnerViewportPixelsOffset));
  const int viewport_y = static_cast<int>(ReadBe32(inner + kInnerViewportPixelsOffset + 4));
  const int viewport_w = static_cast<int>(ReadBe32(inner + kInnerViewportPixelsOffset + 8));
  const int viewport_h = static_cast<int>(ReadBe32(inner + kInnerViewportPixelsOffset + 12));
  const float host_w = g_host_display_width.load(std::memory_order_relaxed);
  const float host_h = g_host_display_height.load(std::memory_order_relaxed);
  const bool map_to_viewport = viewport_w > 64 && viewport_h > 64 && viewport_w < 8192 &&
                               viewport_h < 8192 && host_w > 1.0f && host_h > 1.0f;

  static std::atomic<int> event_logs{0};
  auto send_event = [&](HostInputType type, float host_x, float host_y, u32 button) {
    float event_x = host_x;
    float event_y = host_y;
    if (map_to_viewport) {
      event_x = static_cast<float>(viewport_x) + host_x * (viewport_w / host_w);
      event_y = static_cast<float>(viewport_y) + host_y * (viewport_h / host_h);
    }
    rex::u8* guest_event = Guest(base, g_event_scratch);
    std::memset(guest_event, 0, 24);
    WriteBe32(guest_event + 0, static_cast<u32>(type));
    WriteGuestFloat(guest_event + 4, event_x);
    WriteGuestFloat(guest_event + 8, event_y);
    WriteGuestFloat(guest_event + 12, 0.0f);
    WriteBe32(guest_event + 16, type == HostInputType::kMove ? 0u : button);
    WriteBe32(guest_event + 20, 0u);
    const u32 result = GfxHandleEvent(ctx, base, self, g_event_scratch);
    if (event_logs.fetch_add(1, std::memory_order_relaxed) < 48) {
      CursorLog("event type=%u x=%.1f y=%.1f btn=%u inner=%08X ret=%u",
                static_cast<u32>(type), event_x, event_y, button, self, result);
    }
  };

  static std::atomic<int> key_logs{0};
  auto send_key_event = [&](u32 gfx_type, u32 key_code) {
    rex::u8* guest_event = Guest(base, g_event_scratch);
    std::memset(guest_event, 0, 24);
    WriteBe32(guest_event + 0, gfx_type);
    WriteBe32(guest_event + 4, key_code);
    guest_event[8] = static_cast<u8>(key_code);
    const u32 result = GfxHandleEvent(ctx, base, self, g_event_scratch);
    if (key_logs.fetch_add(1, std::memory_order_relaxed) < 32) {
      CursorLog("key event type=%u code=%u inner=%08X ret=%u", gfx_type, key_code, self,
                result);
    }
  };

  struct FooterGeom {
    float ymin;
    float ymax;
    float split;
    float left_cx;
    float right_cx;
    float cy;
    float sample_x;
    float margin;
    bool pause;
  };
  const FooterGeom footer_geom =
      is_pause_movie
          ? FooterGeom{kPauseFooterStageYMin, kPauseFooterStageYMax, kPauseFooterStageSplitX,
                       kPauseFooterLeftCenterX, kPauseFooterRightCenterX, kPauseFooterCenterY,
                       kPauseFooterSampleX, 70.0f, true}
          : FooterGeom{kFooterStageYMin, kFooterStageYMax, kFooterStageSplitX,
                       kFooterLeftCenterX, kFooterRightCenterX, kFooterCenterY, kFooterSampleX,
                       54.0f, false};

  auto footer_in_bounds = [&](float stage_x, float stage_y) -> bool {
    return stage_y >= footer_geom.ymin && stage_y <= footer_geom.ymax &&
           stage_x >= footer_geom.left_cx - footer_geom.margin &&
           stage_x <= footer_geom.right_cx + footer_geom.margin;
  };

  auto footer_probe = [&](float cx, float cy, u32 background) -> u32 {
    if (!is_pause_movie) {
      return HitTestAtStage(ctx, base, self, cx, cy);
    }
    static const float offsets[] = {0.0f, -12.0f, 12.0f, -24.0f, 24.0f};
    for (float dx : offsets) {
      const u32 hit = HitTestAtStage(ctx, base, self, cx + dx, cy);
      if (hit != 0 && hit != background) {
        return hit;
      }
    }
    return 0;
  };

  auto classify_footer = [&](float stage_x, float stage_y) -> int {
    if (!footer_in_bounds(stage_x, stage_y)) {
      return 0;
    }
    const u32 background =
        HitTestAtStage(ctx, base, self, footer_geom.sample_x, footer_geom.cy);
    const u32 right =
        footer_probe(footer_geom.right_cx, footer_geom.cy, background);
    const u32 left =
        footer_probe(footer_geom.left_cx, footer_geom.cy, background);
    const bool has_right = right != 0 && right != background;
    const bool has_left =
        footer_geom.pause ? (left != 0 && left != background)
                          : (left != 0 && left != background && left != right);
    int kind = 0;
    if (footer_geom.pause) {
      if (stage_x < footer_geom.split) {
        kind = has_left ? 1 : 0;
      } else {
        kind = has_right ? 2 : 0;
      }
    } else if (stage_x < footer_geom.split) {
      if (has_left) {
        kind = 1;
      }
    } else if (has_right) {
      kind = has_left ? 2 : 1;
    }
    static std::atomic<int> footer_logs{0};
    if (kind && footer_logs.fetch_add(1, std::memory_order_relaxed) < 32) {
      CursorLog("footer classify pause=%d stage=(%.1f,%.1f) bg=%08X left=%08X right=%08X kind=%s",
                footer_geom.pause ? 1 : 0, stage_x, stage_y, background, left, right,
                kind == 2 ? "back" : "accept");
    }
    return kind;
  };

  auto parent_of = [&](u32 obj) -> u32 {
    if (obj < 0x10000 || obj >= 0x80000000 || (obj & 3) != 0) {
      return 0;
    }
    const u32 parent = ReadBe32(Guest(base, obj) + kDisplayObjectParentOffset);
    if (parent < 0x10000 || parent >= 0x80000000 || (parent & 3) != 0 || parent == obj) {
      return 0;
    }
    return parent;
  };

  auto is_ancestor_of = [&](u32 leaf, u32 candidate) -> bool {
    u32 current = leaf;
    for (int i = 0; i < kMaxParentClimb && current; ++i) {
      if (current == candidate) {
        return true;
      }
      current = parent_of(current);
    }
    return false;
  };

  auto climb_to_container = [&](u32 target, u32 container) -> u32 {
    if (!container) {
      return 0;
    }
    u32 current = target;
    for (int i = 0; i < kMaxParentClimb && current; ++i) {
      const u32 parent = parent_of(current);
      if (!parent) {
        return 0;
      }
      if (parent == container) {
        return current;
      }
      current = parent;
    }
    return 0;
  };

  auto resolve_pause_focus = [&](u32 target, float stage_y) -> u32 {
    (void)stage_y;
    if (!is_pause_movie || !target) {
      return target;
    }
    const u32 cached = climb_to_container(target, g_pause_row_container);
    if (cached) {
      return cached;
    }
    // Arrow buttons resolve through AS focusTarget to their OptionStepper row.
    GfxSetFocus(ctx, base, self, target, 0);
    const u32 now = GetFocusPointer(base, inner);
    if (now && now != target) {
      const u32 container = parent_of(now);
      if (container) {
        g_pause_row_container = container;
      }
      static std::atomic<int> direct_logs{0};
      if (direct_logs.fetch_add(1, std::memory_order_relaxed) < 32) {
        CursorLog("pause focus direct target=%08X now=%08X container=%08X", target, now,
                  container);
      }
      return now;
    }
    return target;
  };

  for (const HostInputEvent& event : events) {
    float stage_x = 0.0f;
    float stage_y = 0.0f;
    MapHostToStage(base, self, event.x, event.y, stage_x, stage_y);

    if (event.type == HostInputType::kMove) {
      const bool in_footer = footer_in_bounds(stage_x, stage_y);
      const u32 hovered = in_footer ? 0 : HitTestAtStage(ctx, base, self, stage_x, stage_y);
      if (hovered) {
        g_last_hover_valid = true;
        g_last_hover_inner = self;
        g_last_hover_x = event.x;
        g_last_hover_y = event.y;
        if (!is_prompt_movie) {
          const u32 focus_target = resolve_pause_focus(hovered, stage_y);
          FocusGfxOnTarget(ctx, base, inner, self, focus_target);
        } else {
          static std::atomic<int> prompt_logs{0};
          if (prompt_logs.fetch_add(1, std::memory_order_relaxed) < 12) {
            CursorLog("prompt hover target=%08X (keep native rollover focus)", hovered);
          }
        }
      }
      send_event(HostInputType::kMove, event.x, event.y, 0);
      continue;
    }

    if (event.type == HostInputType::kButtonDown) {
      const int kind = classify_footer(stage_x, stage_y);
      if (kind) {
        g_footer_down_kind = kind;
        g_footer_down_side = stage_x < footer_geom.split ? 1 : 2;
        CursorLog("footer down kind=%s side=%d stage=(%.1f,%.1f)",
                  kind == 2 ? "back" : "accept", g_footer_down_side, stage_x, stage_y);
        continue;
      }
      send_event(HostInputType::kButtonDown, event.x, event.y, event.button);
      continue;
    }

    if (event.type == HostInputType::kButtonUp) {
      if (g_footer_down_kind != 0) {
        const int kind = g_footer_down_kind;
        const int side = g_footer_down_side;
        g_footer_down_kind = 0;
        g_footer_down_side = 0;
        const int up_side = stage_x < footer_geom.split ? 1 : 2;
        const bool in_band = stage_y >= footer_geom.ymin && stage_y <= footer_geom.ymax;
        if (in_band && up_side == side) {
          if (kind == 2) {
            QueueKeyTap(self, 27);
            CursorLog("footer back -> esc key");
          } else {
            bool queued = false;
            if (g_last_hover_valid && g_last_hover_inner == self) {
              float hover_sx = 0.0f;
              float hover_sy = 0.0f;
              if (MapHostToStage(base, self, g_last_hover_x, g_last_hover_y, hover_sx,
                                 hover_sy)) {
                const u32 target = HitTestAtStage(ctx, base, self, hover_sx, hover_sy);
                if (target) {
                  QueueHoverClick(self, g_last_hover_x, g_last_hover_y);
                  queued = true;
                  CursorLog("footer accept click queued target=%08X", target);
                }
              }
            }
            if (!queued) {
              QueueKeyTap(self, 13);
              CursorLog("footer accept -> enter key");
            }
          }
        }
        continue;
      }
      send_event(HostInputType::kButtonUp, event.x, event.y, event.button);
      g_last_hover_valid = false;
      continue;
    }

    send_event(event.type, event.x, event.y, event.button);
  }

  if (has_frame_step) {
    switch (frame_step.kind) {
      case FrameStepKind::kMouseMove:
        send_event(HostInputType::kMove, frame_step.x, frame_step.y, 0);
        break;
      case FrameStepKind::kButtonDown:
        send_event(HostInputType::kButtonDown, frame_step.x, frame_step.y, 0);
        break;
      case FrameStepKind::kButtonUp:
        send_event(HostInputType::kButtonUp, frame_step.x, frame_step.y, 0);
        break;
      case FrameStepKind::kKeyDown:
        send_key_event(5, frame_step.key_code);
        break;
      case FrameStepKind::kKeyUp:
        send_key_event(6, frame_step.key_code);
        break;
    }
  }
}

// UI-thread only state.
rex::ui::IUISystem* g_ui = nullptr;
rex::hid::IInputSystem* g_input = nullptr;
float g_display_width = 1920.0f;
float g_display_height = 1080.0f;

float g_cursor_x = 960.0f;
float g_cursor_y = 540.0f;
bool g_cursor_placed = false;
float g_wheel_remainder = 0.0f;
bool g_window_focused = true;

class NativeCursorDialog : public rex::ui::DialogBase {
 public:
  ~NativeCursorDialog() override {
    if (texture_) {
      if (ImGui::GetCurrentContext()) {
        ImGui::UnregisterUserTexture(texture_.get());
      }
      texture_.reset();
    }
  }

  bool Draw(ImGuiIO& io) override {
    if (io.DisplaySize.x > 0.0f && io.DisplaySize.y > 0.0f) {
      g_display_width = io.DisplaySize.x;
      g_display_height = io.DisplaySize.y;
      g_host_display_width.store(io.DisplaySize.x, std::memory_order_relaxed);
      g_host_display_height.store(io.DisplaySize.y, std::memory_order_relaxed);
    }
    if (!g_cursor_placed) {
      g_cursor_x = g_display_width * 0.5f;
      g_cursor_y = g_display_height * 0.5f;
      g_cursor_placed = true;
    }
    if (!g_menu_active.load(std::memory_order_relaxed) || !g_window_focused) {
      return true;
    }

    const float scale = std::clamp(io.DisplaySize.y / 1080.0f, 0.5f, 3.0f);
    const float x = std::clamp(g_cursor_x, 0.0f, io.DisplaySize.x);
    const float y = std::clamp(g_cursor_y, 0.0f, io.DisplaySize.y);

    if (!texture_) {
      texture_ = std::make_unique<ImTextureData>();
      texture_->Create(ImTextureFormat_RGBA32, static_cast<int>(kCursorSpriteWidth),
                       static_cast<int>(kCursorSpriteHeight));
      std::memcpy(texture_->GetPixels(), kCursorSpriteRgba, sizeof(kCursorSpriteRgba));
      texture_->UseColors = true;
      ImGui::RegisterUserTexture(texture_.get());
    }

    const ImVec2 p_min(x - 2.0f * scale, y - 1.0f * scale);
    const ImVec2 p_max(p_min.x + kCursorSpriteWidth * scale, p_min.y + kCursorSpriteHeight * scale);
    ImGui::GetForegroundDrawList()->AddImage(texture_->GetTexRef(), p_min, p_max);
    return true;
  }

 private:
  std::unique_ptr<ImTextureData> texture_;
};

void HandleWheel(float scroll_y) {
  if (!g_menu_active.load(std::memory_order_relaxed) || !g_window_focused) {
    return;
  }
  g_wheel_remainder += scroll_y;
  int steps = 0;
  while (g_wheel_remainder >= 1.0f && steps < 2) {
    RequestPadAction(kPadDPadUp, 50, 50);
    g_wheel_remainder -= 1.0f;
    ++steps;
  }
  while (g_wheel_remainder <= -1.0f && steps < 2) {
    RequestPadAction(kPadDPadDown, 50, 50);
    g_wheel_remainder += 1.0f;
    ++steps;
  }
  if (g_wheel_remainder > 2.0f) {
    g_wheel_remainder = 2.0f;
  } else if (g_wheel_remainder < -2.0f) {
    g_wheel_remainder = -2.0f;
  }
}

class CursorEventListener : public rex::ui::IUIEventListener {
 public:
  void OnUIEvent(const rex::ui::UIEvent& event) override {
    if (event.GetType() == rex::ui::UIEvent::Type::kResize) {
      if (const auto* setup = event.As<rex::ui::UISetupEvent>()) {
        (void)setup;
      }
    }
  }

  void OnInputEvent(rex::InputEvent& event) override {
    using Type = rex::InputEvent::Type;
    switch (event.type) {
      case Type::kResize:
        if (event.width > 0 && event.height > 0) {
          g_display_width = static_cast<float>(event.width);
          g_display_height = static_cast<float>(event.height);
          g_host_display_width.store(g_display_width, std::memory_order_relaxed);
          g_host_display_height.store(g_display_height, std::memory_order_relaxed);
        }
        break;
      case Type::kFocusGained:
        g_window_focused = true;
        break;
      case Type::kFocusLost:
        g_window_focused = false;
        g_wheel_remainder = 0.0f;
        break;
      case Type::kMotion: {
        const bool active = g_menu_active.load(std::memory_order_relaxed);
        const bool locked =
            g_input && g_input->GetPointerModeToApply() == rex::PointerMode::kLocked;
        if (locked) {
          if (active && g_window_focused) {
            g_cursor_x = std::clamp(g_cursor_x + event.dx, 0.0f, g_display_width);
            g_cursor_y = std::clamp(g_cursor_y + event.dy, 0.0f, g_display_height);
            g_cursor_placed = true;
            PushHostInput({HostInputType::kMove, g_cursor_x, g_cursor_y, 0, 0.0f});
          }
        } else {
          g_cursor_x = std::clamp(event.x, 0.0f, g_display_width);
          g_cursor_y = std::clamp(event.y, 0.0f, g_display_height);
          g_cursor_placed = true;
          if (active && g_window_focused) {
            PushHostInput({HostInputType::kMove, g_cursor_x, g_cursor_y, 0, 0.0f});
          }
        }
        break;
      }
      case Type::kButtonDown:
        if (!g_menu_active.load(std::memory_order_relaxed) || !g_window_focused) {
          break;
        }
        if (event.button == rex::MouseButton::kLeft) {
          PushHostInput({HostInputType::kMove, g_cursor_x, g_cursor_y, 0, 0.0f});
          PushHostInput({HostInputType::kButtonDown, g_cursor_x, g_cursor_y, 0, 0.0f});
          static std::atomic<int> down_logs{0};
          if (down_logs.fetch_add(1, std::memory_order_relaxed) < 16) {
            CursorLog("mouse down x=%.1f y=%.1f", g_cursor_x, g_cursor_y);
          }
        } else if (event.button == rex::MouseButton::kRight) {
          RequestBackEscape();
          static std::atomic<int> back_logs{0};
          if (back_logs.fetch_add(1, std::memory_order_relaxed) < 12) {
            CursorLog("mouse back -> esc key");
          }
        }
        break;
      case Type::kButtonUp:
        if (!g_menu_active.load(std::memory_order_relaxed) || !g_window_focused) {
          break;
        }
        if (event.button == rex::MouseButton::kLeft) {
          PushHostInput({HostInputType::kMove, g_cursor_x, g_cursor_y, 0, 0.0f});
          PushHostInput({HostInputType::kButtonUp, g_cursor_x, g_cursor_y, 0, 0.0f});
        }
        break;
      case Type::kWheel:
        HandleWheel(event.scroll_y);
        break;
      default:
        break;
    }
  }
};

}  // namespace

REX_DETOUR(sub_83344BD0, void, (PPCContext& ctx, rex::u32 self)) {
  rex::u8* base = rex::ppc::GetBoundThread().base;
  FlushHostInput(ctx, base, self);
  original(ctx, self);
}

REX_DETOUR(sub_82F05B68, void, (PPCContext& ctx, rex::u32 self, rex::u32 exec_ctx,
                                rex::u32 r5)) {
  static std::atomic<int> hits{0};
  if (hits.fetch_add(1, std::memory_order_relaxed) < 8) {
    CursorLog("hit 82F05B68 self=%08X", self);
  }
  original(ctx, self, exec_ctx, r5);
  rex::u8* base = rex::ppc::GetBoundThread().base;
  UpdateMovieFromMemory(base, self, true);
}

REX_DETOUR(sub_82F05AB0, void, (PPCContext& ctx, rex::u32 self, rex::u32 exec_ctx,
                                rex::u32 r5)) {
  static std::atomic<int> hits{0};
  if (hits.fetch_add(1, std::memory_order_relaxed) < 8) {
    CursorLog("hit 82F05AB0 self=%08X", self);
  }
  original(ctx, self, exec_ctx, r5);
  rex::u8* base = rex::ppc::GetBoundThread().base;
  UpdateMovieFromMemory(base, self, true);
}

REX_DETOUR(sub_82F05C20, void, (PPCContext& ctx, rex::u32 self, rex::u32 exec_ctx,
                                rex::u32 r5)) {
  static std::atomic<int> hits{0};
  if (hits.fetch_add(1, std::memory_order_relaxed) < 8) {
    CursorLog("hit 82F05C20 self=%08X", self);
  }
  original(ctx, self, exec_ctx, r5);
  rex::u8* base = rex::ppc::GetBoundThread().base;
  UpdateMovieFromMemory(base, self, true);
}

REX_DETOUR(sub_82F05958, void, (PPCContext& ctx, rex::u32 self, rex::u32 exec_ctx,
                                rex::u32 r5)) {
  original(ctx, self, exec_ctx, r5);
  rex::u8* base = rex::ppc::GetBoundThread().base;
  UpdateMovieFromMemory(base, self, false);
}

REX_DETOUR(sub_82F32CD8, void, (PPCContext& ctx, rex::u32 self, rex::u32 exec_ctx,
                                rex::u32 r5)) {
  static std::atomic<int> hits{0};
  if (hits.fetch_add(1, std::memory_order_relaxed) < 8) {
    CursorLog("hit 82F32CD8 self=%08X", self);
  }
  original(ctx, self, exec_ctx, r5);
  rex::u8* base = rex::ppc::GetBoundThread().base;
  if (base && self) {
    const u32 movie = ReadBe32(Guest(base, self + kMovieObjectOffset));
    if (movie) {
      std::lock_guard lock(g_mutex);
      g_movies.erase(self);
      CursorLog("movie %08X started self=%08X", movie, self);
    }
  }
  UpdateMovieFromMemory(base, self, true);
}

REX_DETOUR(sub_82F32040, void, (PPCContext& ctx, rex::u32 self, rex::u32 exec_ctx,
                                rex::u32 r5)) {
  static std::atomic<int> hits{0};
  if (hits.fetch_add(1, std::memory_order_relaxed) < 8) {
    CursorLog("hit 82F32040 self=%08X", self);
  }
  original(ctx, self, exec_ctx, r5);
  RemoveMovie(self);
}

REX_DETOUR(sub_82F323C8, rex::u32, (PPCContext& ctx, rex::u32 self, rex::u32 name_struct,
                                    rex::u32 flag)) {
  static std::atomic<int> hits{0};
  const rex::u32 result = original(ctx, self, name_struct, flag);
  rex::u8* base = rex::ppc::GetBoundThread().base;
  if (hits.fetch_add(1, std::memory_order_relaxed) < 32) {
    CursorLog("hit 82F323C8 self=%08X result=%u", self, result);
    LogMovieState("open", base, self);
  }
  UpdateMovieFromMemory(base, self, true);
  return result;
}

REX_DETOUR(sub_82F1B990, void, (PPCContext& ctx, rex::u32 manager, rex::u32 movie,
                                rex::u32 r5, rex::u32 r6, rex::u32 r7)) {
  original(ctx, manager, movie, r5, r6, r7);
  static std::atomic<int> hits{0};
  if (hits.fetch_add(1, std::memory_order_relaxed) < 32) {
    rex::u8* base = rex::ppc::GetBoundThread().base;
    rex::u32 self = 0;
    if (base && movie) {
      self = ReadBe32(Guest(base, movie) + 92);
    }
    CursorLog("hit 82F1B990 manager=%08X movie=%08X r5=%u r6=%u r7=%u self=%08X", manager,
              movie, r5, r6, r7, self);
    LogMovieState("init", base, self);
  }
  rex::u8* base = rex::ppc::GetBoundThread().base;
  if (base && movie) {
    const rex::u32 self = ReadBe32(Guest(base, movie) + 92);
    UpdateMovieFromMemory(base, self, true);
  }
}

REX_DETOUR(sub_82F1B208, void, (PPCContext& ctx, rex::u32 manager, rex::u32 self)) {
  static std::atomic<int> hits{0};
  const bool log = hits.fetch_add(1, std::memory_order_relaxed) < 24;
  original(ctx, manager, self);
  rex::u8* base = rex::ppc::GetBoundThread().base;
  if (log) {
    CursorLog("hit 82F1B208 manager=%08X self=%08X", manager, self);
    LogMovieState("register", base, self);
  }
  UpdateMovieFromMemory(base, self, true);
}

REX_DETOUR(sub_82F32718, rex::u32, (PPCContext& ctx, rex::u32 self, rex::u32 arg)) {
  const rex::u32 result = original(ctx, self, arg);
  static std::atomic<int> hits{0};
  if (hits.fetch_add(1, std::memory_order_relaxed) < 32) {
    rex::u8* base = rex::ppc::GetBoundThread().base;
    CursorLog("hit 82F32718 self=%08X arg=%08X result=%u", self, arg, result);
    LogMovieState("start", base, self);
  }
  UpdateMovieFromMemory(rex::ppc::GetBoundThread().base, self, true);
  return result;
}

REX_DETOUR(sub_82F1B778, void, (PPCContext& ctx, rex::u32 manager, rex::u32 movie,
                                rex::u32 arg)) {
  rex::u8* base = rex::ppc::GetBoundThread().base;
  rex::u32 self = 0;
  if (base && movie) {
    self = ReadBe32(Guest(base, movie) + 92);
  }
  static std::atomic<int> hits{0};
  if (hits.fetch_add(1, std::memory_order_relaxed) < 32) {
    CursorLog("hit 82F1B778 manager=%08X movie=%08X arg=%u self=%08X", manager, movie, arg,
              self);
  }
  original(ctx, manager, movie, arg);
  if (self) {
    RemoveMovie(self);
  }
}

REX_DETOUR(sub_82F31D58, void, (PPCContext& ctx, rex::u32 self, rex::u32 arg)) {
  static std::atomic<int> hits{0};
  if (hits.fetch_add(1, std::memory_order_relaxed) < 32) {
    CursorLog("hit 82F31D58 self=%08X arg=%u", self, arg);
  }
  original(ctx, self, arg);
  RemoveMovie(self);
}

REX_DETOUR(sub_8277ECE0, rex::u32, (PPCContext& ctx, rex::u32 user, rex::u32 state_ptr)) {
  const rex::u32 caller = ctx.lr;
  const rex::u32 result = original(ctx, user, state_ptr);
  static std::atomic<int> calls{0};
  if (calls.fetch_add(1, std::memory_order_relaxed) < 24) {
    CursorLog("hit 8277ECE0 lr=%08X user=%u state=%08X result=%u", caller, user, state_ptr,
              result);
  }
  rex::u8* base = rex::ppc::GetBoundThread().base;
  if (result != 0 || !base || !state_ptr || !g_menu_active.load(std::memory_order_relaxed)) {
    return result;
  }
  if (user != 0) {
    return result;
  }
  rex::u8* state = Guest(base, state_ptr);
  const u16 injected = PollInjectedPadBits(std::chrono::steady_clock::now());
  static std::atomic<int> inject_logs{0};
  if (injected && inject_logs.fetch_add(1, std::memory_order_relaxed) < 16) {
    CursorLog("inject buttons=%04X lr=%08X", injected, caller);
  }
  if (injected) {
    EnsureFocusForInjectedPad(ctx, base, g_active_inner);
    g_last_hover_valid = false;
  }
  u16 buttons = ReadBe16(state + 4);
  buttons = static_cast<u16>(buttons | injected);
  WriteBe16(state + 4, buttons);
  // Keep the hidden GFx pointer still while the host cursor drives the menu.
  WriteBe16(state + 12, 0);
  WriteBe16(state + 14, 0);
  WriteBe32(state + 0, ReadBe32(state + 0) + 1);
  return result;
}

namespace dotm {

void InitializeNativeCursor(rex::ui::IUISystem& ui, rex::kernel::ISystemHeap& guest_heap) {
  if (g_ui) {
    return;
  }
  g_ui = &ui;
  g_input = REX_INTERFACE(rex::hid::IInputSystem);
  g_guest_heap = &guest_heap;

  static CursorEventListener listener;
  auto* listener_guard = new auto(ui.AddEventListener(listener));
  (void)listener_guard;
  ui.AddDialog(std::make_unique<NativeCursorDialog>());
  CursorLog("overlay initialized heap=%p", static_cast<void*>(g_guest_heap));
}

}  // namespace dotm
