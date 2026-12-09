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


# 2. thread stacks have a no-access guard page (so a stack overflow is caught). When two stacks sit next to each other the
#    guest memory manager reports them as ONE writable range, and the host-side check then refused the range because the
#    guard page inside it is not writable (error 13, "FEX guest callback pthread start failed at stage 1"). Minecraft
#    starts several threads, so it died on the first one placed next to another. A no-access page inside the range is fine:
#    the guest faults if it touches it, which is what a guard page is for.
patch(
    "src/core/fex/fex_guest_engine.cpp",
    "    if (range.Writable && (permissions[1] != 'w' || permissions[2] == 'x')) {\n",
    "    const bool armplayGuardPage = permissions[0] == '-' && permissions[1] == '-' && permissions[2] == '-';\n"
    "    if (range.Writable && !armplayGuardPage && (permissions[1] != 'w' || permissions[2] == 'x')) {\n",
    "armplayGuardPage",
)


# 3. BufferCache::BindVertexBuffers called vkCmdBindVertexBuffers / vkCmdBindVertexBuffers2 through the Vulkan-Hpp dispatcher.
#    Through the Vortek relay one of those slots is empty, so the call jumped to address 0 (found with the crash registers on
#    the phone: lr inside BindVertexBuffers, pc=0, Minecraft). The source already has resolvers that ask vkGetDeviceProcAddr
#    directly (vk_dispatch_reload.h) but nothing calls them. Use them here, and never call a function that was not found.
patch(
    "src/video_core/buffer_cache/buffer_cache.cpp",
    '#include "video_core/buffer_cache/vertex_buffer_bind_path.h"\n',
    '#include "video_core/buffer_cache/vertex_buffer_bind_path.h"\n#include "video_core/buffer_cache/vk_dispatch_reload.h"\n',
    '#include "video_core/buffer_cache/vk_dispatch_reload.h"',
)
patch(
    "src/video_core/buffer_cache/buffer_cache.cpp",
    "    if (bind_path == VertexBufferBindPath::Core) {\n"
    "        cmdbuf.bindVertexBuffers(0, num_buffers, host_buffers.data(), host_offsets.data());\n"
    "    } else {\n"
    "        cmdbuf.bindVertexBuffers2(0, num_buffers, host_buffers.data(), host_offsets.data(),\n"
    "                                  host_sizes.data(), host_strides.data());\n"
    "    }\n",
    "    // ArmPlay: ask the driver for the two functions directly (the Vulkan-Hpp slots are empty through the Vortek relay)\n"
    "    static PFN_vkCmdBindVertexBuffers armplay_bind1 = nullptr;\n"
    "    static PFN_vkCmdBindVertexBuffers2 armplay_bind2 = nullptr;\n"
    "    static bool armplay_resolved = false;\n"
    "    if (!armplay_resolved) {\n"
    "        armplay_resolved = true;\n"
    "        const VkDevice raw_dev = static_cast<VkDevice>(instance.GetDevice());\n"
    "        const auto gdpa = VULKAN_HPP_DEFAULT_DISPATCHER.vkGetDeviceProcAddr;\n"
    "        const char* src = \"none\";\n"
    "        armplay_bind1 = BachataResolveBindVB(raw_dev, gdpa);\n"
    "        armplay_bind2 = BachataResolveBindVB2(raw_dev, gdpa, &src);\n"
    "        LOG_INFO(Render_Vulkan, \"ArmPlay: vertex buffer binding: bind1={} bind2={} ({})\",\n"
    "                 fmt::ptr(reinterpret_cast<void*>(armplay_bind1)),\n"
    "                 fmt::ptr(reinterpret_cast<void*>(armplay_bind2)), src);\n"
    "    }\n"
    "    const VkCommandBuffer raw_cmd = static_cast<VkCommandBuffer>(cmdbuf);\n"
    "    const VkBuffer* raw_buffers = reinterpret_cast<const VkBuffer*>(host_buffers.data());\n"
    "    const VkDeviceSize* raw_offsets = reinterpret_cast<const VkDeviceSize*>(host_offsets.data());\n"
    "    if (bind_path == VertexBufferBindPath::Core && armplay_bind1) {\n"
    "        armplay_bind1(raw_cmd, 0, static_cast<u32>(num_buffers), raw_buffers, raw_offsets);\n"
    "    } else if (armplay_bind2) {\n"
    "        armplay_bind2(raw_cmd, 0, static_cast<u32>(num_buffers), raw_buffers, raw_offsets,\n"
    "                      reinterpret_cast<const VkDeviceSize*>(host_sizes.data()),\n"
    "                      reinterpret_cast<const VkDeviceSize*>(host_strides.data()));\n"
    "    } else if (armplay_bind1) {\n"
    "        armplay_bind1(raw_cmd, 0, static_cast<u32>(num_buffers), raw_buffers, raw_offsets);\n"
    "    }\n",
    "ArmPlay: ask the driver for the two functions directly",
)


# 4. VK_EXT_vertex_input_dynamic_state: Vortek reports the extension but has no vkCmdSetVertexInputEXT, so the first draw called
#    address 0 (second phone run: pc=0, return address in BindVertexBuffers, the call before the vertex buffers are bound,
#    Minecraft). Don't ask for the extension: the emulator then uses its normal fixed vertex input and bindVertexBuffers2.
patch(
    "src/video_core/renderer_vulkan/vk_instance.cpp",
    "    vertex_input_dynamic_state = add_extension(VK_EXT_VERTEX_INPUT_DYNAMIC_STATE_EXTENSION_NAME);\n",
    "    vertex_input_dynamic_state = false;  // ArmPlay: Vortek has no vkCmdSetVertexInputEXT\n",
    "ArmPlay: Vortek has no vkCmdSetVertexInputEXT",
)


# 5. empty Vulkan-Hpp command slots (see armplay/fill_slots.inc): fill them from the driver, or a do-nothing stub
_inc = pathlib.Path(__file__).with_name("fill_slots.inc").read_text(encoding="utf-8")
patch(
    "src/video_core/renderer_vulkan/vk_instance.cpp",
    "    VULKAN_HPP_DEFAULT_DISPATCHER.init(*device);\n",
    "    VULKAN_HPP_DEFAULT_DISPATCHER.init(*device);\n" + _inc,
    "Vulkan command slots filled from the driver",
)


# 6. crash reporter: it runs on EVERY signal, including the many harmless ones the emulator handles itself (memory-write
#    tracking), so a long session filled the log with tens of thousands of register dumps and the real ending was lost.
#    Report only the first 30, and print a backtrace (function names) for the first 3 so a real crash names the code.
patch(
    "src/common/crash_reporter.cpp",
    "#include <cstdint>\n#include <cstdlib>\n#include <cstring>\n",
    "#include <cstdint>\n#include <cstdlib>\n#include <cstring>\n#ifndef _WIN32\n#include <atomic>\n#include <execinfo.h>\n#endif\n",
    "#include <execinfo.h>",
)
patch(
    "src/common/crash_reporter.cpp",
    "    if (!gCrashReporterEnabled || raw_context == nullptr) return;\n\n    int fd = STDOUT_FILENO;\n",
    "    if (!gCrashReporterEnabled || raw_context == nullptr) return;\n\n    int fd = STDOUT_FILENO;\n"
    "#ifndef _WIN32\n"
    "    // ArmPlay: cap the output, and name the code for the first few reports\n"
    "    static std::atomic<int> armplay_reports{0};\n"
    "    const int armplay_n = armplay_reports.fetch_add(1);\n"
    "    if (armplay_n >= 30) return;\n"
    "    if (armplay_n < 3) {\n"
    "        void* frames[40];\n"
    "        const int nframes = backtrace(frames, 40);\n"
    "        safe_write_str(fd, \"\\n[Bachata.Crash] backtrace:\\n\");\n"
    "        backtrace_symbols_fd(frames, nframes, fd);\n"
    "    }\n"
    "#endif\n",
    "ArmPlay: cap the output, and name the code",
)
