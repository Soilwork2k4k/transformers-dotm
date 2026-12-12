// transformers_dotm - ReXGlue Recompiled Project

#pragma once

#include <rex/kernel/title_runtime.h>
#include <rex/result.h>

// Applies the PC patches to the title image after ReXGlue has loaded it, before the
// guest starts. The user's default.xex stays untouched.
rex::Result<void> ApplyRuntimeTitlePatches(rex::kernel::TitleRuntime& title);
