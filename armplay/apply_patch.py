#!/usr/bin/env python3
"""ArmPlay's changes to the emulator source (run by the workflow on the fetched checkout: apply_patch.py <core dir>).

1. Vulkan::SetObjectName used to call vkSetDebugUtilsObjectNameEXT every time. The graphics relay (Vortek) does not provide
   that function, so the emulator got a null function pointer and jumped to address 0 the first time it named a shader or
   a pipeline. The names are only for debugging, so they are now skipped unless the "host markers" setting is on (the same
   setting that already guards every other debug label in the emulator).
"""
import sys, pathlib

core = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "core")


def patch(path, old, new, marker):
    p = core / path
    s = p.read_text(encoding="utf-8")
    if marker in s:
        print(f"already applied: {path}")
        return
    if s.count(old) != 1:
        sys.exit(f"cannot apply: anchor not found exactly once in {path}: {old[:60]!r}")
    p.write_text(s.replace(old, new), encoding="utf-8")
    print(f"patched: {path}")


# 1. object names only with host markers on
patch(
    "src/video_core/renderer_vulkan/vk_platform.h",
    '#include "common/types.h"\n#include "video_core/renderer_vulkan/vk_common.h"\n',
    '#include "common/types.h"\n#include "core/emulator_settings.h"\n#include "video_core/renderer_vulkan/vk_common.h"\n',
    '#include "core/emulator_settings.h"',
)
patch(
    "src/video_core/renderer_vulkan/vk_platform.h",
    "void SetObjectName(vk::Device device, const HandleType& handle, std::string_view debug_name) {\n",
    "void SetObjectName(vk::Device device, const HandleType& handle, std::string_view debug_name) {\n"
    "    // ArmPlay: the Vortek relay has no vkSetDebugUtilsObjectNameEXT (calling it jumps to address 0); names are debug-only\n"
    "    if (!EmulatorSettings.IsVkHostMarkersEnabled()) {\n"
    "        return;\n"
    "    }\n",
    "ArmPlay: the Vortek relay has no vkSetDebugUtilsObjectNameEXT",
)
