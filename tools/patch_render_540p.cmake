# Applies the 960x540 engine render-base patch to the generated recompiler source.
# Run with: cmake -DINPUT_FILE=<path/to/transformers_dotm_recomp.6.cpp> -P tools/patch_render_540p.cmake
if (NOT DEFINED INPUT_FILE)
  message(FATAL_ERROR "INPUT_FILE is required")
endif ()
if (NOT EXISTS "${INPUT_FILE}")
  message(FATAL_ERROR "input file not found: ${INPUT_FILE}")
endif ()

file (READ "${INPUT_FILE}" content)
if (content MATCHES "\\[dotm 540p\\]")
  message (STATUS "540p render base patch already applied")
  return ()
endif ()

# Replaces a unique anchor in the generated sub_82F706D8 function.
macro (_dotm_replace_once label old_text new_text)
  string (FIND "${content}" "${old_text}" _first)
  if (_first EQUAL -1)
    message (FATAL_ERROR "540p patch: anchor '${label}' not found in ${INPUT_FILE}")
  endif ()
  math (EXPR _after_first "${_first} + 1")
  string (SUBSTRING "${content}" ${_after_first} -1 _tail)
  string (FIND "${_tail}" "${old_text}" _second)
  if (NOT _second EQUAL -1)
    message (FATAL_ERROR "540p patch: anchor '${label}' is not unique in ${INPUT_FILE}")
  endif ()
  string (REPLACE "${old_text}" "${new_text}" content "${content}")
endmacro ()

# 1. Base height constant used for the vertical scale ratio.
_dotm_replace_once("height float"
[==[
	// lfs f13,24036(r10)
	temp.u32 = REX_LOAD_U32(ctx.r10.u32 + 24036);
	ctx.f13.f64 = f64(temp.f32);]==]
[==[
	// [dotm 540p] lfs f13,24036(r10) -> 540
	temp.u32 = REX_LOAD_U32(ctx.r10.u32 + 24036);
	ctx.f13.f64 = f64(540.0f);]==])

# 2. Rendered frame height stored in the renderer globals.
_dotm_replace_once("global height"
[==[
	// li r11,720
	ctx.r11.s64 = 720;
	// stw r11,-15528(r28)]==]
[==[
	// [dotm 540p] li r11,720 -> 540
	ctx.r11.s64 = 540;
	// stw r11,-15528(r28)]==])

# 3. Default local height for the widescreen path.
_dotm_replace_once("widescreen height"
[==[
loc_82F70798:
	// lis r11,-31861
	ctx.r11.s64 = -2088042496;
	// li r10,720
	ctx.r10.s64 = 720;]==]
[==[
loc_82F70798:
	// lis r11,-31861
	ctx.r11.s64 = -2088042496;
	// [dotm 540p] li r10,720 -> 540
	ctx.r10.s64 = 540;]==])

# 4. Height clamp branch and its fallback value.
_dotm_replace_once("height clamp"
[==[
	// cmpwi cr6,r8,720
	ctx.cr6.Compare<i32>(ctx.r8.s32, 720, ctx.xer);
	// ble cr6,0x82f7083c
	if (!ctx.cr6.gt) goto loc_82F7083C;
loc_82F70838:
	// li r10,720
	ctx.r10.s64 = 720;]==]
[==[
	// [dotm 540p] cmpwi/li 720 -> 540
	ctx.cr6.Compare<i32>(ctx.r8.s32, 540, ctx.xer);
	// ble cr6,0x82f7083c
	if (!ctx.cr6.gt) goto loc_82F7083C;
loc_82F70838:
	ctx.r10.s64 = 540;]==])

# 5. Vertical percent scale constant: 100 / 540 keeps the 100.0 ratio.
_dotm_replace_once("percent scale"
[==[
	// lfs f0,24032(r7)
	temp.u32 = REX_LOAD_U32(ctx.r7.u32 + 24032);
	ctx.f0.f64 = f64(temp.f32);]==]
[==[
	// [dotm 540p] 100/540 keeps the scale ratio at 100
	temp.u32 = REX_LOAD_U32(ctx.r7.u32 + 24032);
	ctx.f0.f64 = f64(100.0f / 540.0f);]==])

# 6. Height fallback for the non-widescreen-sized path.
_dotm_replace_once("fallback height"
[==[
loc_82F708A4:
	// li r10,720
	ctx.r10.s64 = 720;]==]
[==[
loc_82F708A4:
	// [dotm 540p] li r10,720 -> 540
	ctx.r10.s64 = 540;]==])

# 7. Height passed to the present/device setup parameters.
_dotm_replace_once("present height"
[==[
	// li r5,720
	ctx.r5.s64 = 720;
	// stw r27,168(r1)]==]
[==[
	// [dotm 540p] li r5,720 -> 540
	ctx.r5.s64 = 540;
	// stw r27,168(r1)]==])

set(_tmp "${INPUT_FILE}.540p.tmp")
file (WRITE "${_tmp}" "${content}")
configure_file ("${_tmp}" "${INPUT_FILE}" @ONLY NEWLINE_STYLE UNIX)
file (REMOVE "${_tmp}")
message (STATUS "540p render base patch applied")
