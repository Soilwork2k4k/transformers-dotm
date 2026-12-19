// DOTM PC graphics menu bridge.
// Hooks the Scaleform FExternalInterface invoke function and answers the
// PCSettings.* calls of the UI movies from the host ReXGlue settings.

#include <rex/gpu/graphics_system.h>
#include <rex/memory/mapped_ptr.h>
#include <rex/module.h>
#include <rex/ppc/call.h>
#include <rex/ppc/context.h>
#include <rex/ppc/hook.h>
#include <rex/types.h>
#include <rex/ui/ui_system.h>

#include <algorithm>
#include <chrono>
#include <cstdarg>
#include <cstdio>
#include <cstring>
#include <ctime>
#include <filesystem>
#include <mutex>
#include <string>
#include <string_view>
#include <vector>

#if defined(_WIN32)
#include <windows.h>
#endif

namespace {

#if defined(_WIN32)
constexpr std::size_t kDotmPathMax = MAX_PATH;
#else
constexpr std::size_t kDotmPathMax = 4096;
#endif

constexpr rex::u32 kViewReturnOffset = 0x23C0;

// AS2 GASValue stored at view+0x23C0: type byte at +0, boolean byte at +4,
// number double at +8. The movie wrapper resets the type byte to undefined
// before dispatching the call and copies the value afterwards.
constexpr rex::u8 kGfxTypeBoolean = 2;
constexpr rex::u8 kGfxTypeNumber = 3;

const char* MenuLogPath() {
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

std::tm LocalTime(std::time_t seconds) {
  std::tm local{};
#if defined(_WIN32)
  localtime_s(&local, &seconds);
#else
  localtime_r(&seconds, &local);
#endif
  return local;
}

bool ExecutableDir(char* out, std::size_t size) {
#if defined(_WIN32)
  char exe[kDotmPathMax] = {};
  const DWORD length = GetModuleFileNameA(nullptr, exe, kDotmPathMax);
  if (length == 0 || length >= kDotmPathMax) {
    return false;
  }
  char* slash = std::strrchr(exe, '\\');
  if (!slash) {
    return false;
  }
  slash[1] = '\0';
  if (std::strlen(exe) >= size) {
    return false;
  }
  std::memcpy(out, exe, std::strlen(exe) + 1);
  return true;
#else
  std::error_code ec;
  const auto exe = std::filesystem::read_symlink("/proc/self/exe", ec);
  if (ec || exe.empty()) {
    return false;
  }
  const std::string dir = exe.parent_path().string() + "/";
  if (dir.size() >= size) {
    return false;
  }
  std::memcpy(out, dir.c_str(), dir.size() + 1);
  return true;
#endif
}

std::mutex g_log_mutex;

rex::u8* Guest(rex::u8* base, rex::u32 address) {
  return rex::memory::GuestPtr(base, address);
}

void StoreU64(rex::u8* base, rex::u32 address, rex::u64 value) {
  value = __builtin_bswap64(value);
  std::memcpy(Guest(base, address), &value, sizeof(value));
}

void LogFormat(const char* format, ...) {
  char buffer[512];
  va_list args;
  va_start(args, format);
  auto now = std::chrono::system_clock::now().time_since_epoch();
  auto ms = std::chrono::duration_cast<std::chrono::milliseconds>(now) % 1000;
  std::time_t seconds = std::chrono::system_clock::to_time_t(std::chrono::system_clock::now());
  const std::tm local = LocalTime(seconds);
  int prefix = std::snprintf(buffer, sizeof(buffer), "%02d:%02d:%02d.%03d ", local.tm_hour,
                             local.tm_min, local.tm_sec, static_cast<int>(ms.count()));
  std::vsnprintf(buffer + prefix, sizeof(buffer) - prefix, format, args);
  va_end(args);
  std::lock_guard lock(g_log_mutex);
  const char* path = MenuLogPath();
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

// Texture quality picked in the Graphics menu. The guest already applies the
// value in-session, but its load path is a stub on this build, so the menu
// resets to Low after a restart. The choice is kept next to the executable and
// handed back to the game's own setter the first time the menu asks for it.
// High is the default so fresh installations get the full-resolution textures.
int g_texq_saved = 2;
bool g_texq_saved_valid = true;
bool g_texq_file_loaded = false;
bool g_texq_applied = false;

const char* TextureQualityPath() {
  static char path[kDotmPathMax] = {};
  if (path[0]) {
    return path;
  }
  char dir[kDotmPathMax] = {};
  if (!ExecutableDir(dir, sizeof(dir))) {
    return nullptr;
  }
  const int written = std::snprintf(path, sizeof(path), "%stexture_quality.cfg", dir);
  if (written < 0 || static_cast<std::size_t>(written) >= sizeof(path)) {
    path[0] = '\0';
    return nullptr;
  }
  return path;
}

void LoadSavedTextureQuality() {
  if (g_texq_file_loaded) {
    return;
  }
  g_texq_file_loaded = true;
  const char* path = TextureQualityPath();
  if (!path) {
    return;
  }
  std::FILE* file = std::fopen(path, "rb");
  if (!file) {
    return;
  }
  int value = -1;
  if (std::fscanf(file, "%d", &value) == 1 && value >= 0 && value <= 2) {
    g_texq_saved = value;
    g_texq_saved_valid = true;
    LogFormat("texq: loaded saved value %d", value);
  }
  std::fclose(file);
}

void SaveTextureQuality(int value) {
  g_texq_saved = value;
  g_texq_saved_valid = true;
  const char* path = TextureQualityPath();
  if (!path) {
    return;
  }
  std::FILE* file = std::fopen(path, "wb");
  if (!file) {
    return;
  }
  std::fprintf(file, "%d\n", value);
  std::fclose(file);
  LogFormat("texq: saved value %d", value);
}

// The runtime toml the exe was started with sits next to it. Every graphics
// change made through the in-game menu is written back there, so the player's
// choices survive a restart instead of living only for the session.
std::mutex g_cfg_mutex;

const char* SettingsTomlPath() {
  static char path[kDotmPathMax] = {};
  if (path[0]) {
    return path;
  }
  char dir[kDotmPathMax] = {};
  if (!ExecutableDir(dir, sizeof(dir))) {
    return nullptr;
  }
  const int written = std::snprintf(path, sizeof(path), "%stransformers_dotm.toml", dir);
  if (written < 0 || static_cast<std::size_t>(written) >= sizeof(path)) {
    path[0] = '\0';
    return nullptr;
  }
  return path;
}

std::string ReadWholeFile(const char* path) {
  std::string text;
  std::FILE* file = std::fopen(path, "rb");
  if (!file) {
    return text;
  }
  char chunk[4096];
  size_t read = 0;
  while ((read = std::fread(chunk, 1, sizeof(chunk), file)) > 0) {
    text.append(chunk, read);
  }
  std::fclose(file);
  return text;
}

bool WriteWholeFile(const char* path, const std::string& text) {
  const std::string temp = std::string(path) + ".tmp";
  std::FILE* file = std::fopen(temp.c_str(), "wb");
  if (!file) {
    return false;
  }
  const bool ok = std::fwrite(text.data(), 1, text.size(), file) == text.size();
  std::fclose(file);
  if (!ok) {
    std::remove(temp.c_str());
    return false;
  }
#if defined(_WIN32)
  if (!MoveFileExA(temp.c_str(), path, MOVEFILE_REPLACE_EXISTING)) {
    std::remove(temp.c_str());
    return false;
  }
#else
  std::remove(path);
  if (std::rename(temp.c_str(), path) != 0) {
    std::remove(temp.c_str());
    return false;
  }
#endif
  return true;
}

// Rewrites a single key of the runtime toml, keeping the rest of the file.
void PersistSetting(const char* section, const char* key, const std::string& value) {
  const char* path = SettingsTomlPath();
  if (!path) {
    return;
  }
  std::lock_guard lock(g_cfg_mutex);
  std::string text = ReadWholeFile(path);
  if (text.empty()) {
    return;
  }
  std::vector<std::string> lines;
  size_t start = 0;
  while (start <= text.size()) {
    size_t end = text.find('\n', start);
    if (end == std::string::npos) {
      end = text.size();
    }
    lines.push_back(text.substr(start, end - start));
    start = end + 1;
  }

  while (!lines.empty() && lines.back().empty()) {
    lines.pop_back();
  }
  const std::string header = std::string("[") + section + "]";
  const std::string prefix = std::string(key) + " =";
  int header_line = -1;
  for (size_t i = 0; i < lines.size(); ++i) {
    const size_t first = lines[i].find_first_not_of(" \t\r");
    if (first == std::string::npos) {
      continue;
    }
    const std::string_view line(lines[i].data() + first, lines[i].size() - first);
    if (line.size() >= 2 && line.front() == '[' && line.back() == ']' && line == header) {
      header_line = static_cast<int>(i);
      break;
    }
  }

  const std::string entry = std::string(key) + " = " + value;
  if (header_line < 0) {
    if (!lines.empty() && !lines.back().empty()) {
      lines.push_back(std::string());
    }
    lines.push_back(header);
    lines.push_back(entry);
  } else {
    int key_line = -1;
    int last_key_line = -1;
    for (size_t i = static_cast<size_t>(header_line) + 1; i < lines.size(); ++i) {
      const size_t first = lines[i].find_first_not_of(" \t\r");
      if (first == std::string::npos) {
        continue;
      }
      const std::string_view line(lines[i].data() + first, lines[i].size() - first);
      if (line.front() == '[') {
        break;
      }
      if (line.size() >= prefix.size() && line.substr(0, prefix.size()) == prefix) {
        key_line = static_cast<int>(i);
      }
      last_key_line = static_cast<int>(i);
    }
    if (key_line >= 0) {
      lines[key_line] = entry;
    } else if (last_key_line >= 0) {
      lines.insert(lines.begin() + last_key_line + 1, entry);
    } else {
      lines.insert(lines.begin() + header_line + 1, entry);
    }
  }

  std::string out;
  for (size_t i = 0; i < lines.size(); ++i) {
    out += lines[i];
    out += '\n';
  }
  if (!WriteWholeFile(path, out)) {
    LogFormat("cfg: failed to write %s", path);
  }
}

void PersistInt(const char* section, const char* key, long long value) {
  char text[32];
  std::snprintf(text, sizeof(text), "%lld", value);
  PersistSetting(section, key, text);
}

void PersistBool(const char* section, const char* key, bool value) {
  PersistSetting(section, key, value ? "true" : "false");
}

void PersistFloat(const char* section, const char* key, double value) {
  char text[32];
  std::snprintf(text, sizeof(text), "%.3f", value);
  PersistSetting(section, key, text);
}

void WriteResultBool(rex::u8* base, rex::u32 view, bool value) {
  rex::u8* out = Guest(base, view + kViewReturnOffset);
  std::memset(out, 0, 16);
  out[0] = kGfxTypeBoolean;
  out[4] = value ? 1 : 0;
}

void WriteResultNumber(rex::u8* base, rex::u32 view, double value) {
  rex::u8* out = Guest(base, view + kViewReturnOffset);
  std::memset(out, 0, 16);
  out[0] = kGfxTypeNumber;
  rex::u64 bits = 0;
  std::memcpy(&bits, &value, sizeof(bits));
  StoreU64(base, view + kViewReturnOffset + 8, bits);
}

bool ReadResultNumber(rex::u8* base, rex::u32 view, double& value) {
  rex::u8* in = Guest(base, view + kViewReturnOffset);
  if (in[0] != kGfxTypeNumber) {
    return false;
  }
  rex::u64 bits = 0;
  std::memcpy(&bits, in + 8, sizeof(bits));
  bits = __builtin_bswap64(bits);
  std::memcpy(&value, &bits, sizeof(value));
  return true;
}

rex::ui::UISettings* UISettings() {
  auto* ui = REX_INTERFACE(rex::ui::IUISystem);
  return ui ? &ui->GetSettings() : nullptr;
}

rex::gpu::GraphicsSettings* GraphicsSettings() {
  auto* gpu = REX_INTERFACE(rex::gpu::IGraphicsSystem);
  return gpu ? &gpu->GetSettings() : nullptr;
}

void CurrentVideoMode(int& width, int& height) {
  width = 1280;
  height = 720;
  auto* ui = UISettings();
  if (!ui) {
    return;
  }
  width = ui->video_mode_width.Get();
  height = ui->video_mode_height.Get();
  const std::string& preset = ui->resolution.Get();
  int w = 0;
  int h = 0;
  if (!preset.empty() && std::sscanf(preset.c_str(), "%dx%d", &w, &h) == 2 && w > 0 &&
      h > 0) {
    width = w;
    height = h;
  }
}

bool StartsWith(const char* name, const char* prefix) {
  size_t length = std::strlen(prefix);
  return std::memcmp(name, prefix, length) == 0;
}

// Handles a PCSettings call. Returns false when the call is not ours.
bool HandlePcSettings(rex::u8* base, rex::u32 view, const char* name) {
  if (std::strcmp(name, "PCSettings.GetResolutionWidth") == 0) {
    int width = 0;
    int height = 0;
    CurrentVideoMode(width, height);
    LogFormat("res width: %d", width);
    WriteResultNumber(base, view, width);
    return true;
  }
  if (std::strcmp(name, "PCSettings.GetResolutionHeight") == 0) {
    int width = 0;
    int height = 0;
    CurrentVideoMode(width, height);
    LogFormat("res height: %d", height);
    WriteResultNumber(base, view, height);
    return true;
  }
  if (std::strcmp(name, "PCSettings.IsFullScreen") == 0 ||
      std::strcmp(name, "PCSettings.IsFullscreen") == 0 ||
      std::strcmp(name, "PCSettings.GetFullscreen") == 0 ||
      std::strcmp(name, "PCSettings.GetFullScreen") == 0) {
    auto* ui = UISettings();
    const bool full = ui ? ui->fullscreen.Get() : false;
    LogFormat("fullscreen: %d", full ? 1 : 0);
    WriteResultBool(base, view, full);
    return true;
  }
  if (std::strcmp(name, "PCSettings.GetVSyncState") == 0) {
    auto* gpu = GraphicsSettings();
    const bool vsync = gpu ? gpu->vsync.Get() : false;
    LogFormat("vsync: %d", vsync ? 1 : 0);
    WriteResultBool(base, view, vsync);
    return true;
  }
  if (std::strcmp(name, "PCSettings.GetTextureQualityLevel") == 0) {
    // Probed in the detour: the guest may implement this natively.
    return false;
  }
  if (std::strcmp(name, "PCSettings.GetFrameLimit") == 0) {
    auto* gpu = GraphicsSettings();
    const double limit = gpu ? gpu->frame_limit.Get() : 0.0;
    LogFormat("framelimit: %g", limit);
    WriteResultNumber(base, view, limit);
    return true;
  }
  if (std::strcmp(name, "PCSettings.GetAnisotropic") == 0) {
    auto* gpu = GraphicsSettings();
    const double aniso = gpu ? gpu->anisotropic_override.Get() : -1;
    LogFormat("aniso: %g", aniso);
    WriteResultNumber(base, view, aniso);
    return true;
  }
  if (std::strcmp(name, "PCSettings.GetScale") == 0) {
    auto* gpu = GraphicsSettings();
    const int scale = gpu ? gpu->resolution_scale_x.Get() : 1;
    LogFormat("scale: %d", scale);
    WriteResultNumber(base, view, scale);
    return true;
  }

  if (StartsWith(name, "PCSettings.SetResolution.")) {
    int width = 0;
    int height = 0;
    int fullscreen = 0;
    if (std::sscanf(name + std::strlen("PCSettings.SetResolution."), "%dx%dx%d", &width,
                    &height, &fullscreen) == 3) {
      LogFormat("setres: %dx%d fs=%d", width, height, fullscreen);
      if (auto* ui = UISettings()) {
        if (width >= 640 && width <= 4095 && height >= 480 && height <= 4095) {
          char text[32];
          std::snprintf(text, sizeof(text), "%dx%d", width, height);
          ui->resolution.Set(std::string(text));
          ui->video_mode_width.Set(width);
          ui->video_mode_height.Set(height);
          ui->window_width.Set(0);
          ui->window_height.Set(0);
          PersistSetting("ui", "resolution", std::string("'") + text + "'");
          PersistInt("ui", "video_mode_width", width);
          PersistInt("ui", "video_mode_height", height);
        }
        ui->fullscreen.Set(fullscreen != 0);
        PersistBool("ui", "fullscreen", fullscreen != 0);
      }
    }
    return true;
  }
  if (StartsWith(name, "PCSettings.SetFullscreen.")) {
    int value = 0;
    if (std::sscanf(name + std::strlen("PCSettings.SetFullscreen."), "%d", &value) == 1) {
      if (auto* ui = UISettings()) {
        ui->fullscreen.Set(value != 0);
        PersistBool("ui", "fullscreen", value != 0);
      }
    }
    return true;
  }
  if (StartsWith(name, "PCSettings.SetVSync.")) {
    int value = 0;
    if (std::sscanf(name + std::strlen("PCSettings.SetVSync."), "%d", &value) == 1) {
      if (auto* gpu = GraphicsSettings()) {
        gpu->vsync.Set(value != 0);
        PersistBool("gpu", "vsync", value != 0);
      }
    }
    return true;
  }
  if (StartsWith(name, "PCSettings.SetFrameLimit.")) {
    double value = 0.0;
    if (std::sscanf(name + std::strlen("PCSettings.SetFrameLimit."), "%lf", &value) == 1) {
      if (auto* gpu = GraphicsSettings()) {
        value = std::clamp(value, 0.0, 1000.0);
        gpu->frame_limit.Set(value);
        PersistFloat("gpu", "frame_limit", value);
      }
    }
    return true;
  }
  if (StartsWith(name, "PCSettings.SetAnisotropic.")) {
    int value = -1;
    if (std::sscanf(name + std::strlen("PCSettings.SetAnisotropic."), "%d", &value) == 1) {
      if (auto* gpu = GraphicsSettings()) {
        value = std::clamp(value, -1, 5);
        gpu->anisotropic_override.Set(value);
        PersistInt("gpu", "anisotropic_override", value);
      }
    }
    return true;
  }
  if (StartsWith(name, "PCSettings.SetScale.")) {
    int value = 1;
    if (std::sscanf(name + std::strlen("PCSettings.SetScale."), "%d", &value) == 1) {
      if (auto* gpu = GraphicsSettings()) {
        value = std::clamp(value, 1, 8);
        gpu->resolution_scale_x.Set(value);
        gpu->resolution_scale_y.Set(value);
        PersistInt("gpu", "resolution_scale_x", value);
        PersistInt("gpu", "resolution_scale_y", value);
      }
    }
    return true;
  }
  if (StartsWith(name, "PCSettings.SetTextureQualityLevel.")) {
    // Probed in the detour: the guest may implement this natively.
    return false;
  }
  if (std::strcmp(name, "PCSettings.SetTextureQualityLevel") == 0) {
    // The value travels in the args, not the name; the guest setter keeps it.
    return false;
  }
  if (StartsWith(name, "PCSettings.")) {
    LogFormat("unhandled: %s", name);
  }
  return false;
}

}  // namespace

REX_DETOUR(sub_82F21B38, void, (PPCContext& ctx, rex::u32 handler, rex::u32 view,
                                rex::u32 name_ptr, rex::u32 args, rex::u32 argc)) {
  rex::u8* base = rex::ppc::GetBoundThread().base;
  bool handled = false;
  if (base && view && name_ptr) {
    const char* name = reinterpret_cast<const char*>(Guest(base, name_ptr));
    if (StartsWith(name, "PCSettings.")) {
      LogFormat("call: %s", name);
      const bool get_texq = std::strcmp(name, "PCSettings.GetTextureQualityLevel") == 0;
      const bool set_texq = StartsWith(name, "PCSettings.SetTextureQualityLevel.");
      if (get_texq || set_texq) {
        LoadSavedTextureQuality();
        original(ctx, handler, view, name_ptr, args, argc);
        const int type = Guest(base, view + kViewReturnOffset)[0];
        if (get_texq) {
          double value = 0;
          const bool ok = ReadResultNumber(base, view, value);
          LogFormat("guest texq: type=%d ok=%d value=%g", type, ok ? 1 : 0, value);
          if (g_texq_saved_valid) {
            WriteResultNumber(base, view, g_texq_saved);
          }
        } else {
          LogFormat("guest settexturequality: type=%d", type);
        }
        return;
      }
      handled = HandlePcSettings(base, view, name);
    }
  }
  if (!handled) {
    original(ctx, handler, view, name_ptr, args, argc);
  }
}

REX_IMPORT(sub_82ED37A8, TextureQualitySet, rex::u32(rex::u32, rex::u32));

// Getter of HmPCSettingsActionScriptBinding::GetTextureQualityLevel. Its load
// step is a stub on this build, so the first call caches Low for the session;
// the saved choice is re-applied through the game's own setter instead.
REX_DETOUR(sub_82ED3738, rex::u32, (PPCContext& ctx, rex::u32 self)) {
  LoadSavedTextureQuality();
  const rex::u32 guest_value = original(ctx, self);
  if (g_texq_saved_valid && g_texq_saved != 0 && !g_texq_applied && self) {
    g_texq_applied = true;
    TextureQualitySet(self, static_cast<rex::u32>(g_texq_saved));
    LogFormat("texq: re-applied saved value %d", g_texq_saved);
  }
  return g_texq_saved_valid ? static_cast<rex::u32>(g_texq_saved) : guest_value;
}

// ExternalInterface glue for PCSettings.SetTextureQualityLevel; r4 carries the
// value straight through to the guest setter.
REX_DETOUR(sub_827DE9D0, void, (PPCContext& ctx, rex::u32 self, rex::u32 value)) {
  if (value <= 2) {
    SaveTextureQuality(static_cast<int>(value));
    g_texq_applied = true;
  } else {
    LogFormat("texq: set glue value %u ignored", value);
  }
  original(ctx, self, value);
}
