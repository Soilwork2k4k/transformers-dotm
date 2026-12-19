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
#include <rex/ppc/call.h>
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
#include <cstdlib>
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
constexpr u16 kPadStart = 0x0010;
constexpr u16 kPadA = 0x1000;
constexpr u16 kPadB = 0x2000;

// PressStart text field sits at stage x 0..1121, y 360..404 with centered glyphs.
constexpr float kPressStartCenterX = 560.0f;
constexpr float kPressStartHalfWidth = 220.0f;
constexpr float kPressStartYMin = 360.0f;
constexpr float kPressStartYMax = 404.0f;
constexpr float kMainMenuProbeX = 250.0f;
constexpr float kMainMenuProbeY = 365.0f;

constexpr auto kCursorIdleHide = std::chrono::seconds(5);
constexpr auto kBackRetryInterval = std::chrono::milliseconds(140);
constexpr int kBackMaxAttempts = 12;

std::atomic<float> g_host_display_width{1920.0f};
std::atomic<float> g_host_display_height{1080.0f};

#if defined(_WIN32)
constexpr std::size_t kDotmPathMax = MAX_PATH;
#else
constexpr std::size_t kDotmPathMax = 4096;
#endif

const char* CursorLogPath() {
  static char path[kDotmPathMax] = {};
  if (path[0]) {
    return path;
  }
#if defined(_WIN32)
  char temp[kDotmPathMax] = {};
  const DWORD length = GetTempPathA(kDotmPathMax, temp);
  if (length == 0 || length >= kDotmPathMax) {
    return nullptr;
  }
  std::snprintf(path, sizeof(path), "%sdotm_menu.log", temp);
#else
  std::snprintf(path, sizeof(path), "/tmp/dotm_menu.log");
#endif
  return path;
}

void LocalTime(std::tm& local, std::time_t seconds) {
#if defined(_WIN32)
  localtime_s(&local, &seconds);
#else
  localtime_r(&seconds, &local);
#endif
}

std::mutex g_file_mutex;

bool CursorLogEnabled() {
#if defined(_WIN32)
  static const bool enabled = []() {
    char value[8] = {};
    const DWORD length = GetEnvironmentVariableA("DOTM_CURSOR_LOG", value, sizeof(value));
    return length > 0 && value[0] == '1';
  }();
  return enabled;
#else
  static const bool enabled = []() {
    const char* value = std::getenv("DOTM_CURSOR_LOG");
    return value && value[0] == '1' && value[1] == '\0';
  }();
  return enabled;
#endif
}

void CursorLog(const char* format, ...) {
  if (!CursorLogEnabled()) {
    return;
  }
  char buffer[512];
  va_list args;
  va_start(args, format);
  auto now = std::chrono::system_clock::now().time_since_epoch();
  auto ms = std::chrono::duration_cast<std::chrono::milliseconds>(now) % 1000;
  std::time_t seconds = std::chrono::system_clock::to_time_t(std::chrono::system_clock::now());
  std::tm local{};
  LocalTime(local, seconds);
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
  bool is_prompt = false;
  bool is_pause = false;
  bool is_frontend = false;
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
std::atomic<u32> g_menu_epoch{0};
u32 g_active_inner = 0;
u64 g_next_serial = 0;
std::deque<HostInputEvent> g_host_events;
std::deque<FrameStep> g_frame_queue;
std::deque<PadAction> g_pad_queue;
u16 g_active_pad_bits = 0;
std::chrono::steady_clock::time_point g_hold_until{};
std::chrono::steady_clock::time_point g_gap_until{};
bool g_back_request = false;

rex::kernel::ISystemHeap* g_guest_heap = nullptr;
u32 g_event_scratch = 0;

// Game-thread only: last hovered interactive menu point and footer click state.
bool g_last_hover_valid = false;
u32 g_last_hover_inner = 0;
float g_last_hover_x = 0.0f;
float g_last_hover_y = 0.0f;
int g_footer_down_kind = 0;  // 1 accept, 2 back
int g_footer_down_side = 0;  // 1 left, 2 right
bool g_press_start_armed = false;
u32 g_expected_focus_inner = 0;
u32 g_expected_focus = 0;
u32 g_synth_click_inner = 0;
u32 g_synth_click_target = 0;
u32 g_click_swallow_inner = 0;
bool g_back_pending = false;
u32 g_back_inner = 0;
u32 g_back_focus = 0;
int g_back_attempts = 0;
std::chrono::steady_clock::time_point g_back_next{};

std::atomic<u32> g_focus_cache_flush{1};
std::unordered_map<u32, bool> g_focusable_cache;
u32 g_focusable_cache_epoch = 0;
u32 g_focusable_cache_flush_seen = 0;
std::chrono::steady_clock::time_point g_focusable_cache_time{};
u32 g_active_focus_inner = 0;
u32 g_active_focus_src = 0;
u32 g_active_focus_norm = 0;
u32 g_active_container = 0;
u32 g_active_focus_epoch = 0;
u32 g_active_focus_flush = 0;

void ClearFocusableCache() {
  g_focusable_cache.clear();
  g_focusable_cache_epoch = g_menu_epoch.load(std::memory_order_relaxed);
  g_focusable_cache_flush_seen = g_focus_cache_flush.load(std::memory_order_relaxed);
  g_focusable_cache_time = std::chrono::steady_clock::now();
  g_active_focus_inner = 0;
  g_active_focus_src = 0;
  g_active_focus_norm = 0;
  g_active_container = 0;
  g_active_focus_epoch = 0;
  g_active_focus_flush = 0;
}

void SyncFocusableCache() {
  const auto now = std::chrono::steady_clock::now();
  const u32 epoch = g_menu_epoch.load(std::memory_order_relaxed);
  const u32 flush = g_focus_cache_flush.load(std::memory_order_relaxed);
  if (epoch != g_focusable_cache_epoch || flush != g_focusable_cache_flush_seen ||
      now - g_focusable_cache_time >= std::chrono::milliseconds(200)) {
    ClearFocusableCache();
  }
}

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
    g_back_request = false;
  }
  if (changed) {
    g_frame_queue.clear();
    g_back_request = false;
    g_menu_epoch.fetch_add(1, std::memory_order_relaxed);
  }
}

void ReadMovieFlags(rex::u8* base, u32 movie, MovieEntry& entry) {
  rex::u8* object = Guest(base, movie);
  entry.visible = ReadBe32(object + kMovieVisibilityOffset) != 0;
  entry.focus = ReadBe32(object + kMovieFocusOffset) != 0;
  entry.input = ReadBe32(object + kMovieInputOffset) != 0;
}

struct CachedMovieName {
  u32 data = 0;
  u32 num = 0;
  std::string name;
  bool is_menu = false;
};

std::unordered_map<u32, CachedMovieName>& MovieNameCache() {
  static thread_local std::unordered_map<u32, CachedMovieName> cache;
  return cache;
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

  rex::u8* wrapper = Guest(base, movie);
  const u32 name_data = ReadBe32(wrapper + 0);
  const u32 name_num = ReadBe32(wrapper + 4);
  auto& name_cache = MovieNameCache();
  auto name_it = name_cache.find(movie);
  if (name_it != name_cache.end() &&
      (name_it->second.data != name_data || name_it->second.num != name_num)) {
    name_cache.erase(name_it);
    name_it = name_cache.end();
  }
  if (name_it == name_cache.end()) {
    CachedMovieName info;
    info.data = name_data;
    info.num = name_num;
    info.name = ReadMovieName(base, movie);
    info.is_menu = IsMenuMovieName(info.name);
    if (!info.name.empty()) {
      name_it = name_cache.emplace(movie, std::move(info)).first;
    }
  } else if (!name_it->second.is_menu) {
    return;
  }

  MovieEntry updated;
  updated.movie = movie;
  ReadMovieFlags(base, movie, updated);
  updated.inner = ReadBe32(wrapper + kWrapperInnerOffset);
  if (name_it != name_cache.end()) {
    updated.name = name_it->second.name;
    updated.is_menu = name_it->second.is_menu;
  } else {
    updated.name = ReadMovieName(base, movie);
    updated.is_menu = IsMenuMovieName(updated.name);
  }
  if (updated.is_menu && !updated.name.empty()) {
    const std::string lower = ToLowerAscii(updated.name);
    updated.is_prompt = lower.find("messageprompt") != std::string::npos;
    updated.is_pause = lower.find("pause") != std::string::npos;
    updated.is_frontend = lower.find("frontend") != std::string::npos;
  }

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
  g_focus_cache_flush.fetch_add(1, std::memory_order_relaxed);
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
  g_back_request = true;
  static std::atomic<int> logs{0};
  if (logs.fetch_add(1, std::memory_order_relaxed) < 12) {
    CursorLog("back request queued inner=%08X", g_active_inner);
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

void ReadAffineLocal(rex::u8* base, u32 obj, float out[6]) {
  for (int i = 0; i < 6; ++i) {
    out[i] = ReadGuestFloat(base, obj + 68 + static_cast<u32>(i) * 4);
  }
}

void MultiplyAffineRight(float m[6], const float l[6]) {
  const float m0 = m[0], m1 = m[1], m2 = m[2];
  const float m3 = m[3], m4 = m[4], m5 = m[5];
  const float l0 = l[0], l1 = l[1], l2 = l[2];
  const float l3 = l[3], l4 = l[4], l5 = l[5];
  m[0] = std::fmaf(l3, m1, l0 * m0);
  m[1] = std::fmaf(m1, l4, m0 * l1);
  m[2] = std::fmaf(m1, l5, m0 * l2) + m2;
  m[3] = std::fmaf(l3, m4, l0 * m3);
  m[4] = std::fmaf(m4, l4, m3 * l1);
  m[5] = std::fmaf(m4, l5, m3 * l2) + m5;
}

bool ComputeWorldAffine(rex::u8* base, u32 obj, float out[6], int depth = 0) {
  if (obj < 0x10000 || obj >= 0x80000000 || (obj & 3) != 0 || depth > 32) {
    return false;
  }
  const u32 parent = ReadBe32(Guest(base, obj) + kDisplayObjectParentOffset);
  if (parent != 0 && parent >= 0x10000 && parent < 0x80000000 && (parent & 3) == 0 &&
      parent != obj) {
    if (!ComputeWorldAffine(base, parent, out, depth + 1)) {
      return false;
    }
    float local[6];
    ReadAffineLocal(base, obj, local);
    MultiplyAffineRight(out, local);
    return true;
  }
  ReadAffineLocal(base, obj, out);
  return true;
}

void InvertAffine(const float m[6], float inv[6]) {
  const float det = std::fmaf(m[0], m[4], -(m[1] * m[3]));
  if (det == 0.0f) {
    inv[0] = 1.0f;
    inv[1] = 0.0f;
    inv[2] = -m[2];
    inv[3] = 0.0f;
    inv[4] = 1.0f;
    inv[5] = -m[5];
    return;
  }
  const float id = 1.0f / det;
  inv[0] = m[4] * id;
  inv[1] = -(m[1] * id);
  inv[3] = -(m[3] * id);
  inv[4] = m[0] * id;
  inv[2] = -std::fmaf(m[2], inv[0], m[5] * inv[1]);
  inv[5] = -std::fmaf(m[5], inv[4], m[2] * inv[3]);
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

u32 GetDisplayParent(rex::u8* base, u32 obj) {
  if (obj < 0x10000 || obj >= 0x80000000 || (obj & 3) != 0) {
    return 0;
  }
  const u32 parent = ReadBe32(Guest(base, obj) + kDisplayObjectParentOffset);
  if (parent < 0x10000 || parent >= 0x80000000 || (parent & 3) != 0 || parent == obj) {
    return 0;
  }
  return parent;
}

bool IsAncestorOrSelf(rex::u8* base, u32 ancestor, u32 obj) {
  if (!ancestor || !obj) {
    return false;
  }
  u32 current = obj;
  for (int i = 0; i <= kMaxParentClimb && current; ++i) {
    if (current == ancestor) {
      return true;
    }
    current = GetDisplayParent(base, current);
  }
  return false;
}

bool IsGuestFocusable(PPCContext& ctx, rex::u8* base, u32 obj) {
  if (obj < 0x10000 || obj >= 0x80000000 || (obj & 3) != 0) {
    return false;
  }
  const u32 vtable = ReadBe32(Guest(base, obj));
  if (vtable < 0x80000000 || vtable >= 0xC0000000 || (vtable & 3) != 0) {
    return false;
  }
  const u32 slot = ReadBe32(Guest(base, vtable + 220));
  if (slot < 0x80000000 || slot >= 0xC0000000 || (slot & 3) != 0) {
    return false;
  }
  PPCFunc* fn = rex::ppc::ResolveFunction(slot);
  if (!fn) {
    return false;
  }
  return rex::ppc::Call<u8>(ctx, base, *fn, obj) != 0;
}

bool IsGuestFocusableCached(PPCContext& ctx, rex::u8* base, u32 obj) {
  const auto it = g_focusable_cache.find(obj);
  if (it != g_focusable_cache.end()) {
    return it->second;
  }
  const bool focusable = IsGuestFocusable(ctx, base, obj);
  if (g_focusable_cache.size() >= 256) {
    g_focusable_cache.clear();
  }
  g_focusable_cache.emplace(obj, focusable);
  return focusable;
}

u32 ResolveFocusableTarget(PPCContext& ctx, rex::u8* base, u32 hovered,
                          u32* out_first_focusable = nullptr) {
  SyncFocusableCache();
  u32 current = hovered;
  u32 first = 0;
  u32 highest = 0;
  for (int i = 0; i <= kMaxParentClimb && current; ++i) {
    if (IsGuestFocusableCached(ctx, base, current)) {
      if (!first) {
        first = current;
      }
      highest = current;
    }
    current = GetDisplayParent(base, current);
  }
  if (out_first_focusable) {
    *out_first_focusable = first;
  }
  return highest;
}

u32 GetActiveFocusContainer(PPCContext& ctx, rex::u8* base, u32 inner_addr,
                            u32 focus_before, u32* out_focus_norm = nullptr) {
  if (!focus_before) {
    if (out_focus_norm) {
      *out_focus_norm = 0;
    }
    return 0;
  }
  SyncFocusableCache();
  const u32 epoch = g_menu_epoch.load(std::memory_order_relaxed);
  const u32 flush = g_focus_cache_flush.load(std::memory_order_relaxed);
  if (inner_addr == g_active_focus_inner && focus_before == g_active_focus_src &&
      epoch == g_active_focus_epoch && flush == g_active_focus_flush &&
      g_active_focus_norm && g_active_container &&
      IsAncestorOrSelf(base, g_active_container, focus_before)) {
    if (out_focus_norm) {
      *out_focus_norm = g_active_focus_norm;
    }
    return g_active_container;
  }
  const u32 focus_norm = ResolveFocusableTarget(ctx, base, focus_before);
  const u32 container = focus_norm ? GetDisplayParent(base, focus_norm) : 0;
  g_active_focus_inner = inner_addr;
  g_active_focus_src = focus_before;
  g_active_focus_norm = focus_norm;
  g_active_container = container;
  g_active_focus_epoch = epoch;
  g_active_focus_flush = flush;
  if (out_focus_norm) {
    *out_focus_norm = focus_norm;
  }
  return container;
}

u32 HitTestContainerAtStage(PPCContext& ctx, rex::u8* base, u32 inner_addr,
                            u32 container, float stage_x, float stage_y) {
  if (!container || !EnsureEventScratch()) {
    return 0;
  }
  const u32 parent = GetDisplayParent(base, container);
  if (!parent) {
    return 0;
  }
  const u32 local_addr = g_event_scratch + 0x78;
  const u32 filter_addr = g_event_scratch + 0x80;
  float world[6];
  if (!ComputeWorldAffine(base, parent, world)) {
    return 0;
  }
  float inv[6];
  InvertAffine(world, inv);
  const float px = stage_x * 20.0f;
  const float py = stage_y * 20.0f;
  const float lx = std::fmaf(px, inv[0], py * inv[1]) + inv[2];
  const float ly = std::fmaf(py, inv[4], px * inv[3]) + inv[5];
  rex::u8* local = Guest(base, local_addr);
  WriteGuestFloat(local + 0, lx);
  WriteGuestFloat(local + 4, ly);
  rex::u8* filter = Guest(base, filter_addr);
  std::memset(filter, 0, 16);
  WriteBe32(filter + 0, inner_addr);
  const u32 vtable = ReadBe32(Guest(base, container));
  if (vtable < 0x80000000 || vtable >= 0xC0000000 || (vtable & 3) != 0) {
    return 0;
  }
  const u32 slot = ReadBe32(Guest(base, vtable + 72));
  if (slot < 0x80000000 || slot >= 0xC0000000 || (slot & 3) != 0) {
    return 0;
  }
  PPCFunc* fn = rex::ppc::ResolveFunction(slot);
  if (!fn) {
    return 0;
  }
  return rex::ppc::Call<u32>(ctx, base, *fn, container, local_addr, filter_addr);
}

u32 HitTestActiveContainerAtStage(PPCContext& ctx, rex::u8* base, u32 inner_addr,
                                  u32 container, float stage_x, float stage_y,
                                  u32* out_raw = nullptr) {
  const u32 raw = HitTestAtStage(ctx, base, inner_addr, stage_x, stage_y);
  if (out_raw) {
    *out_raw = raw;
  }
  return HitTestContainerAtStage(ctx, base, inner_addr, container, stage_x, stage_y);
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
  if (CursorLogEnabled()) {
    static std::atomic<int> focus_logs{0};
    if (focus_logs.fetch_add(1, std::memory_order_relaxed) < 2048) {
      CursorLog("hover focus inner=%08X old=%08X target=%08X now=%08X", inner_addr, current,
                target, GetFocusPointer(base, inner));
    }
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
  const u32 hovered = HitTestAtStage(ctx, base, inner_addr, stage_x, stage_y);
  if (!hovered) {
    return;
  }
  const u32 target = ResolveFocusableTarget(ctx, base, hovered);
  if (!target) {
    return;
  }
  GfxSetFocus(ctx, base, inner_addr, target, 0);
  const u32 now = GetFocusPointer(base, inner);
  static std::atomic<int> logs{0};
  if (logs.fetch_add(1, std::memory_order_relaxed) < 16) {
    CursorLog("pad focus inner=%08X hovered=%08X target=%08X now=%08X", inner_addr, hovered,
              target, now);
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
  if (!base || !self || !g_menu_active.load(std::memory_order_relaxed)) {
    return;
  }
  std::deque<HostInputEvent> events;
  bool has_frame_step = false;
  FrameStep frame_step;
  bool is_prompt_movie = false;
  bool is_pause_movie = false;
  bool is_frontend_movie = false;
  bool new_back_request = false;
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
    new_back_request = g_back_request;
    g_back_request = false;
    if (events.empty() && !has_frame_step && !g_back_pending && !new_back_request) {
      return;
    }
    for (const auto& [self_addr, entry] : g_movies) {
      (void)self_addr;
      if (entry.inner == self && entry.is_menu && !entry.name.empty()) {
        is_prompt_movie = entry.is_prompt;
        is_pause_movie = entry.is_pause;
        is_frontend_movie = entry.is_frontend;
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
    g_press_start_armed = false;
    g_back_pending = false;
    g_synth_click_inner = 0;
    g_synth_click_target = 0;
    g_click_swallow_inner = 0;
    ClearFocusableCache();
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

  const auto frame_now = std::chrono::steady_clock::now();
  if (new_back_request) {
    g_back_pending = true;
    g_back_inner = self;
    g_back_focus = GetFocusPointer(base, inner);
    g_back_attempts = 0;
    g_back_next = frame_now;
    CursorLog("back pending start inner=%08X focus=%08X", self, g_back_focus);
  }
  if (g_back_pending) {
    if (g_back_inner != self) {
      g_back_pending = false;
    } else {
      const u32 focus_now = GetFocusPointer(base, inner);
      if (focus_now != g_back_focus) {
        CursorLog("back pending done inner=%08X focus %08X -> %08X", self, g_back_focus,
                  focus_now);
        g_back_pending = false;
      } else if (g_back_attempts >= kBackMaxAttempts) {
        CursorLog("back pending gave up inner=%08X focus=%08X", self, g_back_focus);
        g_back_pending = false;
      } else if (frame_now >= g_back_next) {
        std::lock_guard lock(g_mutex);
        if (g_menu_active.load(std::memory_order_relaxed) && g_active_inner == self) {
          QueueKeyTapLocked(self, 27);
        }
        ++g_back_attempts;
        g_back_next = frame_now + kBackRetryInterval;
        static std::atomic<int> back_logs{0};
        if (back_logs.fetch_add(1, std::memory_order_relaxed) < 64) {
          CursorLog("back esc attempt=%d inner=%08X focus=%08X", g_back_attempts, self,
                    g_back_focus);
        }
      }
    }
  }

  const int viewport_x = static_cast<int>(ReadBe32(inner + kInnerViewportPixelsOffset));
  const int viewport_y = static_cast<int>(ReadBe32(inner + kInnerViewportPixelsOffset + 4));
  const int viewport_w = static_cast<int>(ReadBe32(inner + kInnerViewportPixelsOffset + 8));
  const int viewport_h = static_cast<int>(ReadBe32(inner + kInnerViewportPixelsOffset + 12));
  const float host_w = g_host_display_width.load(std::memory_order_relaxed);
  const float host_h = g_host_display_height.load(std::memory_order_relaxed);
  const bool map_to_viewport = viewport_w > 64 && viewport_h > 64 && viewport_w < 8192 &&
                               viewport_h < 8192 && host_w > 1.0f && host_h > 1.0f;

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
    if (CursorLogEnabled()) {
      static std::atomic<int> event_logs{0};
      if (event_logs.fetch_add(1, std::memory_order_relaxed) < 48) {
        CursorLog("event type=%u x=%.1f y=%.1f btn=%u inner=%08X ret=%u",
                  static_cast<u32>(type), event_x, event_y, button, self, result);
      }
    }
  };

  auto send_key_event = [&](u32 gfx_type, u32 key_code) {
    rex::u8* guest_event = Guest(base, g_event_scratch);
    std::memset(guest_event, 0, 24);
    WriteBe32(guest_event + 0, gfx_type);
    WriteBe32(guest_event + 4, key_code);
    guest_event[8] = static_cast<u8>(key_code);
    const u32 result = GfxHandleEvent(ctx, base, self, g_event_scratch);
    if (CursorLogEnabled()) {
      static std::atomic<int> key_logs{0};
      if (key_logs.fetch_add(1, std::memory_order_relaxed) < 32) {
        CursorLog("key event type=%u code=%u inner=%08X ret=%u", gfx_type, key_code, self,
                  result);
      }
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

  auto resolve_logical_focus = [&](u32 hovered, u32 known_target) -> u32 {
    if (!hovered) {
      return 0;
    }
    const u32 focus_now = GetFocusPointer(base, inner);
    if (focus_now && IsAncestorOrSelf(base, focus_now, hovered)) {
      return focus_now;
    }
    const u32 target = known_target ? known_target : ResolveFocusableTarget(ctx, base, hovered);
    if (!target) {
      static std::atomic<int> outside_logs{0};
      if (outside_logs.fetch_add(1, std::memory_order_relaxed) < 32) {
        CursorLog("hover no focusable ancestor focus=%08X hovered=%08X", focus_now, hovered);
      }
      return 0;
    }
    if (focus_now) {
      return target;
    }
    // Nothing focused yet: seed focus once and let AS resolve focusTarget rows.
    GfxSetFocus(ctx, base, self, target, 0);
    const u32 now = GetFocusPointer(base, inner);
    static std::atomic<int> seed_logs{0};
    if (seed_logs.fetch_add(1, std::memory_order_relaxed) < 24) {
      CursorLog("seed focus hovered=%08X target=%08X now=%08X", hovered, target, now);
    }
    return now;
  };

  auto start_footer_back = [&]() {
    g_back_pending = true;
    g_back_inner = self;
    g_back_focus = GetFocusPointer(base, inner);
    g_back_attempts = 0;
    g_back_next = frame_now;
    CursorLog("footer back pending start inner=%08X focus=%08X", self, g_back_focus);
  };

  auto press_start_click = [&](float stage_x, float stage_y) -> bool {
    if (!is_frontend_movie || is_prompt_movie || is_pause_movie) {
      return false;
    }
    if (std::fabs(stage_x - kPressStartCenterX) > kPressStartHalfWidth ||
        stage_y < kPressStartYMin || stage_y > kPressStartYMax) {
      return false;
    }
    if (GetFocusPointer(base, inner) != 0) {
      return false;
    }
    if (HitTestAtStage(ctx, base, self, stage_x, stage_y) != 0) {
      return false;
    }
    if (HitTestAtStage(ctx, base, self, kMainMenuProbeX, kMainMenuProbeY) != 0) {
      return false;
    }
    return true;
  };

  if (events.size() > 1) {
    std::deque<HostInputEvent> coalesced;
    for (size_t i = 0; i < events.size(); ++i) {
      if (events[i].type == HostInputType::kMove) {
        size_t j = i;
        while (j + 1 < events.size() && events[j + 1].type == HostInputType::kMove) {
          ++j;
        }
        coalesced.push_back(events[j]);
        i = j;
      } else {
        coalesced.push_back(events[i]);
      }
    }
    events.swap(coalesced);
  }

  for (const HostInputEvent& event : events) {
    float stage_x = 0.0f;
    float stage_y = 0.0f;
    MapHostToStage(base, self, event.x, event.y, stage_x, stage_y);

    if (event.type == HostInputType::kMove) {
      const bool in_footer = footer_in_bounds(stage_x, stage_y);
      const u32 focus_before = GetFocusPointer(base, inner);
      u32 hovered = 0;
      u32 hovered_target = 0;
      if (!in_footer) {
        if (is_prompt_movie) {
          hovered = HitTestAtStage(ctx, base, self, stage_x, stage_y);
        } else if (focus_before) {
          const u32 active_container =
              GetActiveFocusContainer(ctx, base, self, focus_before);
          if (active_container) {
            const u32 container_hit =
                HitTestContainerAtStage(ctx, base, self, active_container, stage_x, stage_y);
            if (container_hit) {
              hovered_target = ResolveFocusableTarget(ctx, base, container_hit);
            }
            if (hovered_target) {
              hovered = container_hit;
            } else {
              const u32 raw0 = HitTestAtStage(ctx, base, self, stage_x, stage_y);
              if (raw0 && IsAncestorOrSelf(base, active_container, raw0)) {
                hovered_target = ResolveFocusableTarget(ctx, base, raw0);
                if (hovered_target) {
                  hovered = raw0;
                }
              }
            }
          } else {
            hovered = HitTestAtStage(ctx, base, self, stage_x, stage_y);
          }
        } else {
          hovered = HitTestAtStage(ctx, base, self, stage_x, stage_y);
        }
      }
      u32 logical = 0;
      if (hovered) {
        g_last_hover_valid = true;
        g_last_hover_inner = self;
        g_last_hover_x = event.x;
        g_last_hover_y = event.y;
        if (!is_prompt_movie) {
          logical = hovered == focus_before ? focus_before
                                            : resolve_logical_focus(hovered, hovered_target);
          if (logical) {
            FocusGfxOnTarget(ctx, base, inner, self, logical);
          }
        }
      } else if (g_last_hover_inner == self) {
        g_last_hover_valid = false;
      }
      send_event(HostInputType::kMove, event.x, event.y, 0);
      if (hovered && !is_prompt_movie) {
        const u32 focus_after_event = GetFocusPointer(base, inner);
        if (logical) {
          g_expected_focus_inner = self;
          g_expected_focus = focus_after_event ? focus_after_event : logical;
        } else {
          g_expected_focus_inner = 0;
          g_expected_focus = 0;
        }
      } else {
        g_expected_focus_inner = 0;
        g_expected_focus = 0;
      }
      continue;
    }

    if (event.type == HostInputType::kButtonDown) {
      ClearFocusableCache();
      g_expected_focus_inner = 0;
      g_expected_focus = 0;
      g_synth_click_inner = 0;
      g_synth_click_target = 0;
      g_click_swallow_inner = 0;
      if (g_back_pending) {
        g_back_pending = false;
        CursorLog("back pending cancelled by click");
      }
      const int kind = classify_footer(stage_x, stage_y);
      if (kind) {
        g_footer_down_kind = kind;
        g_footer_down_side = stage_x < footer_geom.split ? 1 : 2;
        CursorLog("footer down kind=%s side=%d stage=(%.1f,%.1f)",
                  kind == 2 ? "back" : "accept", g_footer_down_side, stage_x, stage_y);
        continue;
      }
      if (press_start_click(stage_x, stage_y)) {
        g_press_start_armed = true;
        CursorLog("press start click down stage=(%.1f,%.1f)", stage_x, stage_y);
        continue;
      }
      g_press_start_armed = false;
      if (!is_prompt_movie) {
        const u32 focus_before = GetFocusPointer(base, inner);
        if (focus_before) {
          const u32 active_container =
              GetActiveFocusContainer(ctx, base, self, focus_before);
          if (active_container) {
            u32 raw0 = 0;
            const u32 container_hit = HitTestActiveContainerAtStage(
                ctx, base, self, active_container, stage_x, stage_y, &raw0);
            const u32 target =
                container_hit ? ResolveFocusableTarget(ctx, base, container_hit) : 0;
            const bool raw_in_active =
                raw0 && IsAncestorOrSelf(base, active_container, raw0);
            const u32 raw_target = raw_in_active ? ResolveFocusableTarget(ctx, base, raw0) : 0;
            bool native_ok = true;
            if (target) {
              if (!(raw_in_active && raw_target == target)) {
                native_ok = false;
              }
            } else if (raw0 && !raw_in_active) {
              native_ok = false;
            }
            if (!native_ok) {
              g_click_swallow_inner = self;
              if (target) {
                g_synth_click_inner = self;
                g_synth_click_target = target;
              }
              static std::atomic<int> down_logs{0};
              if (down_logs.fetch_add(1, std::memory_order_relaxed) < 64) {
                CursorLog("click host target=%08X raw0=%08X raw_active=%d inner=%08X", target,
                          raw0, raw_in_active ? 1 : 0, self);
              }
              continue;
            }
          }
        }
      }
      send_event(HostInputType::kButtonDown, event.x, event.y, event.button);
      continue;
    }

    if (event.type == HostInputType::kButtonUp) {
      ClearFocusableCache();
      g_expected_focus_inner = 0;
      g_expected_focus = 0;
      if (g_synth_click_inner == self) {
        const u32 stored = g_synth_click_target;
        g_synth_click_inner = 0;
        g_synth_click_target = 0;
        g_click_swallow_inner = 0;
        if (stored && !is_prompt_movie) {
          const u32 focus_now = GetFocusPointer(base, inner);
          u32 up_target = 0;
          if (focus_now) {
            const u32 active_container =
                GetActiveFocusContainer(ctx, base, self, focus_now);
            if (active_container) {
              const u32 container_hit =
                  HitTestContainerAtStage(ctx, base, self, active_container, stage_x, stage_y);
              up_target = container_hit ? ResolveFocusableTarget(ctx, base, container_hit) : 0;
            }
          }
          if (up_target == stored) {
            FocusGfxOnTarget(ctx, base, inner, self, stored);
            QueueKeyTap(self, 13);
            CursorLog("click synth accept target=%08X inner=%08X", stored, self);
          }
        }
        g_last_hover_valid = false;
        continue;
      }
      if (g_click_swallow_inner == self) {
        g_click_swallow_inner = 0;
        g_last_hover_valid = false;
        continue;
      }
      if (g_footer_down_kind != 0) {
        const int kind = g_footer_down_kind;
        const int side = g_footer_down_side;
        g_footer_down_kind = 0;
        g_footer_down_side = 0;
        const int up_side = stage_x < footer_geom.split ? 1 : 2;
        const bool in_band = stage_y >= footer_geom.ymin && stage_y <= footer_geom.ymax;
        if (in_band && up_side == side) {
          if (kind == 2) {
            start_footer_back();
          } else {
            bool queued = false;
            if (g_last_hover_valid && g_last_hover_inner == self) {
              float hover_sx = 0.0f;
              float hover_sy = 0.0f;
              if (MapHostToStage(base, self, g_last_hover_x, g_last_hover_y, hover_sx,
                                 hover_sy)) {
                const u32 target = HitTestAtStage(ctx, base, self, hover_sx, hover_sy);
                const u32 focus_now = GetFocusPointer(base, inner);
                if (target && focus_now) {
                  const u32 logical = ResolveFocusableTarget(ctx, base, target);
                  if (logical && logical == focus_now) {
                    QueueHoverClick(self, g_last_hover_x, g_last_hover_y);
                    queued = true;
                    CursorLog("footer accept click queued target=%08X focus=%08X", target,
                              focus_now);
                  }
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
      if (g_press_start_armed) {
        g_press_start_armed = false;
        if (press_start_click(stage_x, stage_y)) {
          QueueKeyTap(self, 114);
          CursorLog("press start click -> start key");
          continue;
        }
      }
      send_event(HostInputType::kButtonUp, event.x, event.y, event.button);
      g_last_hover_valid = false;
      continue;
    }

    ClearFocusableCache();
    g_expected_focus_inner = 0;
    g_expected_focus = 0;
    send_event(event.type, event.x, event.y, event.button);
  }

  if (has_frame_step) {
    if (frame_step.kind != FrameStepKind::kMouseMove) {
      ClearFocusableCache();
    }
    auto send_frame_event = [&](HostInputType type, float host_x, float host_y, u32 button) {
      send_event(type, host_x, host_y, button);
    };
    if (frame_step.kind != FrameStepKind::kMouseMove) {
      g_expected_focus_inner = 0;
      g_expected_focus = 0;
    }
    switch (frame_step.kind) {
      case FrameStepKind::kMouseMove:
        send_frame_event(HostInputType::kMove, frame_step.x, frame_step.y, 0);
        break;
      case FrameStepKind::kButtonDown:
        send_frame_event(HostInputType::kButtonDown, frame_step.x, frame_step.y, 0);
        break;
      case FrameStepKind::kButtonUp:
        send_frame_event(HostInputType::kButtonUp, frame_step.x, frame_step.y, 0);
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
std::chrono::steady_clock::time_point g_last_activity{};
bool g_menu_was_active = false;
u32 g_seen_menu_epoch = 0;

void NoteCursorActivity() {
  g_last_activity = std::chrono::steady_clock::now();
}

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
      g_menu_was_active = false;
      return true;
    }
    const u32 epoch = g_menu_epoch.load(std::memory_order_relaxed);
    const auto now = std::chrono::steady_clock::now();
    if (!g_menu_was_active || epoch != g_seen_menu_epoch) {
      g_menu_was_active = true;
      g_seen_menu_epoch = epoch;
      g_last_activity = now;
    }
    if (now - g_last_activity >= kCursorIdleHide) {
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
  NoteCursorActivity();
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
        NoteCursorActivity();
        break;
      case Type::kFocusLost:
        g_window_focused = false;
        g_wheel_remainder = 0.0f;
        break;
      case Type::kMotion: {
        const bool active = g_menu_active.load(std::memory_order_relaxed);
        const bool locked =
            g_input && g_input->GetPointerModeToApply() == rex::PointerMode::kLocked;
        if (active && g_window_focused) {
          NoteCursorActivity();
        }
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
        NoteCursorActivity();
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
        NoteCursorActivity();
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
  if (base && g_expected_focus_inner == self && g_expected_focus) {
    rex::u8* inner = Guest(base, self);
    const u32 expected = g_expected_focus;
    g_expected_focus_inner = 0;
    g_expected_focus = 0;
    const u32 now = GetFocusPointer(base, inner);
    if (now != expected && inner && ReadBe32(inner + kInnerRootOffset) != 0) {
      GfxSetFocus(ctx, base, self, expected, 0);
      static std::atomic<int> override_logs{0};
      if (override_logs.fetch_add(1, std::memory_order_relaxed) < 64) {
        CursorLog("native focus override inner=%08X expected=%08X saw=%08X reapply=%08X", self,
                  expected, now, GetFocusPointer(base, inner));
      }
    }
  }
}

REX_DETOUR(sub_82F05B68, void, (PPCContext& ctx, rex::u32 self, rex::u32 exec_ctx,
                                rex::u32 r5)) {
  original(ctx, self, exec_ctx, r5);
  rex::u8* base = rex::ppc::GetBoundThread().base;
  UpdateMovieFromMemory(base, self, true);
}

REX_DETOUR(sub_82F05AB0, void, (PPCContext& ctx, rex::u32 self, rex::u32 exec_ctx,
                                rex::u32 r5)) {
  original(ctx, self, exec_ctx, r5);
  rex::u8* base = rex::ppc::GetBoundThread().base;
  UpdateMovieFromMemory(base, self, true);
}

REX_DETOUR(sub_82F05C20, void, (PPCContext& ctx, rex::u32 self, rex::u32 exec_ctx,
                                rex::u32 r5)) {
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
  original(ctx, self, exec_ctx, r5);
  rex::u8* base = rex::ppc::GetBoundThread().base;
  if (base && self) {
    const u32 movie = ReadBe32(Guest(base, self + kMovieObjectOffset));
    if (movie) {
      std::lock_guard lock(g_mutex);
      g_movies.erase(self);
    }
  }
  UpdateMovieFromMemory(base, self, true);
}

REX_DETOUR(sub_82F32040, void, (PPCContext& ctx, rex::u32 self, rex::u32 exec_ctx,
                                rex::u32 r5)) {
  original(ctx, self, exec_ctx, r5);
  RemoveMovie(self);
}

REX_DETOUR(sub_82F323C8, rex::u32, (PPCContext& ctx, rex::u32 self, rex::u32 name_struct,
                                    rex::u32 flag)) {
  const rex::u32 result = original(ctx, self, name_struct, flag);
  rex::u8* base = rex::ppc::GetBoundThread().base;
  UpdateMovieFromMemory(base, self, true);
  return result;
}

REX_DETOUR(sub_82F1B990, void, (PPCContext& ctx, rex::u32 manager, rex::u32 movie,
                                rex::u32 r5, rex::u32 r6, rex::u32 r7)) {
  original(ctx, manager, movie, r5, r6, r7);
  rex::u8* base = rex::ppc::GetBoundThread().base;
  if (base && movie) {
    const rex::u32 self = ReadBe32(Guest(base, movie) + 92);
    UpdateMovieFromMemory(base, self, true);
  }
}

REX_DETOUR(sub_82F1B208, void, (PPCContext& ctx, rex::u32 manager, rex::u32 self)) {
  original(ctx, manager, self);
  rex::u8* base = rex::ppc::GetBoundThread().base;
  UpdateMovieFromMemory(base, self, true);
}

REX_DETOUR(sub_82F32718, rex::u32, (PPCContext& ctx, rex::u32 self, rex::u32 arg)) {
  const rex::u32 result = original(ctx, self, arg);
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
  original(ctx, manager, movie, arg);
  if (self) {
    RemoveMovie(self);
  }
}

REX_DETOUR(sub_82F31D58, void, (PPCContext& ctx, rex::u32 self, rex::u32 arg)) {
  original(ctx, self, arg);
  RemoveMovie(self);
}

REX_DETOUR(sub_8277ECE0, rex::u32, (PPCContext& ctx, rex::u32 user, rex::u32 state_ptr)) {
  const rex::u32 result = original(ctx, user, state_ptr);
  rex::u8* base = rex::ppc::GetBoundThread().base;
  if (result != 0 || !base || !state_ptr || !g_menu_active.load(std::memory_order_relaxed)) {
    return result;
  }
  if (user != 0) {
    return result;
  }
  rex::u8* state = Guest(base, state_ptr);
  const u16 injected = PollInjectedPadBits(std::chrono::steady_clock::now());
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
