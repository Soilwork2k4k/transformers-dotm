// transformers_dotm - ReXGlue Recompiled Project

#include <rex/ppc/hook.h>

#include "generated/default/transformers_dotm_funcs.h"

// The game builds the Bink sound track list as 0..4 plus (language index + 5).
// The .bik movies only carry voice tracks 5..9 (ENG FRA ITA DEU ESN), so RUS
// (10) and POL (11) select missing tracks and cutscene voices go silent.
// Fall back to the English track for those two.
REX_DETOUR(sub_828DBC38, u32, ()) {
  const u32 index = original();
  return index >= 5 ? 0 : index;
}
