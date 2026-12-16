#pragma once

#include <rex/ui/ui_system.h>

namespace rex::kernel {
class ISystemHeap;
}

namespace dotm {

// Adds the native cursor overlay and the menu input bridge to the running UI.
// Must run after app.Init() on the UI thread.
void InitializeNativeCursor(rex::ui::IUISystem& ui, rex::kernel::ISystemHeap& guest_heap);

}  // namespace dotm
