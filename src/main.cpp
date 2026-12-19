// transformers_dotm - ReXGlue Recompiled Project

#include <chrono>
#include <cstdio>
#include <filesystem>
#include <thread>

#include <rex/app/title_app.h>
#include <rex/gpu/graphics_system.h>
#include <rex/kernel/title_paths.h>
#include <rex/module.h>
#include <rex/platform/native_window.h>
#include <rex/ui/ui_system.h>

#ifdef _WIN32
#include <windows.h>
#endif

#include "generated/default/transformers_dotm_init.h"
#include "transformers_dotm_cursor.h"
#include "xex_runtime_patch.h"

namespace {

#ifdef _WIN32
void ApplyProcessPriority() {
  // Keep frame pacing ahead of background work without starving the desktop.
  SetPriorityClass(GetCurrentProcess(), ABOVE_NORMAL_PRIORITY_CLASS);
}

void ApplyWindowIdentity(rex::ui::IUISystem& ui) {  auto native = ui.GetNativeWindow();
  if (!native || native->type != rex::NativeWindow::Type::kWin32 || !native->window) {
    return;
  }
  auto* hwnd = static_cast<HWND>(native->window);
  HINSTANCE module = GetModuleHandleW(nullptr);
  auto big = static_cast<HICON>(LoadImageW(module, MAKEINTRESOURCEW(1), IMAGE_ICON,
                                           GetSystemMetrics(SM_CXICON),
                                           GetSystemMetrics(SM_CYICON), LR_DEFAULTCOLOR));
  auto small = static_cast<HICON>(LoadImageW(module, MAKEINTRESOURCEW(1), IMAGE_ICON,
                                             GetSystemMetrics(SM_CXSMICON),
                                             GetSystemMetrics(SM_CYSMICON), LR_DEFAULTCOLOR));
  if (big) {
    SendMessageW(hwnd, WM_SETICON, ICON_BIG, reinterpret_cast<LPARAM>(big));
  }
  if (small) {
    SendMessageW(hwnd, WM_SETICON, ICON_SMALL, reinterpret_cast<LPARAM>(small));
  }
  // Keep the title set by ui.title; only replace the bare app name fallback.
  wchar_t current[256]{};
  GetWindowTextW(hwnd, current, 256);
  if (std::wstring_view(current) == L"transformers_dotm") {
    SetWindowTextW(hwnd, L"TRANSFORMERS 3");
  }
}
#endif

std::filesystem::path DefaultGameRoot() {
#ifdef _WIN32
  wchar_t buffer[MAX_PATH]{};
  if (GetModuleFileNameW(nullptr, buffer, MAX_PATH) == 0) {
    return {};
  }
  const std::filesystem::path exe_dir = std::filesystem::path(buffer).parent_path();
#else
  std::error_code ec;
  const std::filesystem::path exe_dir =
      std::filesystem::read_symlink("/proc/self/exe", ec).parent_path();
#endif
  std::error_code ec;
  std::filesystem::path candidate = exe_dir;
#ifdef _WIN32
  if (_wcsicmp(exe_dir.filename().c_str(), L"Binaries") == 0) {
#else
  if (exe_dir.filename() == "Binaries") {
#endif
    candidate = exe_dir.parent_path();
  }
  if (std::filesystem::exists(candidate / "default.xex", ec)) {
    return candidate;
  }
  return exe_dir;
}

bool HasTitleFiles(const std::filesystem::path& root) {
  if (root.empty()) {
    return false;
  }
  std::error_code ec;
  return std::filesystem::exists(root / "default.xex", ec);
}

}  // namespace

class TransformersDotmApp : public rex::app::TitleApp {
 public:
  TransformersDotmApp() : TitleApp("transformers_dotm", GetRecompiledModule()) {}

  rex::Result<void> OnTitleLaunch(rex::kernel::TitleRuntime& title) override {
    auto result = TitleApp::OnTitleLaunch(title);
    if (!result) {
      return result;
    }
    return ApplyRuntimeTitlePatches(title);
  }

  // Quitting from the game menu should close the app like a PC game, not ask to restart.
  void OnTitleExit(rex::kernel::TitleExitReason reason) override {
    if (reason == rex::kernel::TitleExitReason::kNormalExit ||
        reason == rex::kernel::TitleExitReason::kHardExit) {
      rex::app::RequestShutdown(0);
      return;
    }
    TitleApp::OnTitleExit(reason);
  }
};

static int DotmMain(TransformersDotmApp& app, const rex::CLIArgList& args) {
#ifdef _WIN32
  ApplyProcessPriority();
#endif
  if (!app.Init(args)) {
    return app.Shutdown();
  }
  // A configured game root wins; otherwise use the folder above Binaries, wherever the exe sits.
  auto& title_paths = app.GetTitleRuntime().GetTitlePaths();
  if (!HasTitleFiles(title_paths.game_root.Get())) {
    (void)title_paths.game_root.Set(DefaultGameRoot());
  }
#ifdef _WIN32
  ApplyWindowIdentity(app.GetUI());
#endif
  if (app.LaunchTitle()) {
    dotm::InitializeNativeCursor(app.GetUI(), app.GetTitleRuntime().GetGuestHeap());
    app.Run();
  }
  return app.Shutdown();
}

REX_TITLE_APP_MAIN(TransformersDotmApp, DotmMain)
