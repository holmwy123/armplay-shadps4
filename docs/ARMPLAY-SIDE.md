# What ArmPlay has to do to run this (from reading the source, 2026-12-08)

Nothing here has been run on a phone yet. The build is verified (the emulator compiles, links, and the packages are published);
the app side below is the plan, taken from the emulator's own source.

## Pieces published (release `armplay-latest`)
- `runtime-base.zip` (+ manifest): glibc and its loader, Vulkan loader, Vortek client (`host/lib/libvulkan_vortek.so`,
  ICD json in `host/vulkan/icd.d`), X11 libraries, certificates. Shared with the PC add-on; also mirrored in armplay-runtime.
- `shadps4-addon.zip` (+ manifest): `host/shadps4-arm64-fex`, 99 MB (the emulator with FEX inside).
- `jnilibs.zip`: `libbachata_host_loader.so` (the ld-linux loader; it must sit in the APK's lib folder, since Android only
  runs programs from there) and a few helper libraries. These go in the app, not downloaded.

## How the emulator is started and talks to the app
- Command line (from main.cpp): `-g <game folder or CUSA id>`, `--bachata-socket <path>`, `--bachata-storage-root <dir>`
  (the socket path must be absolute and inside the storage root), `--override-root`, `--patch-session`, `--show-fps`.
- The app listens on a Unix stream socket; the emulator connects as the client. Lines are text, `BACHATA/1 ...`:
  - emulator to app: `HELLO version=1`, `EVENT Starting`, `EVENT Running`, `EVENT Frame` (one per presented frame),
    `EVENT Stopped exit_code=N`, `ERROR code=...` (e.g. `CONTENT_INVALID`).
  - app to emulator, one line per update (max 512 bytes), per slot 0 to 3:
    `BACHATA/1 INPUT slot= seq= buttons=0x.. lx= ly= rx= ry= l2= r2= touch= tx= ty=` (sticks and triggers 0 to 255, touch pad
    0..1919 x 0..1079; optional `gx gy gz ax ay az` in thousandths for motion, all six or none). `buttons` is the PS4 pad bit mask.
- Sound: a second Unix socket whose path is in the environment variable `BACHATA_ALSA_SOCKET`. Requests: code 4 = prepare
  (channels, sample type, rate, buffer size), code 5 = PCM data (stereo; 8-channel is down-mixed).
- Picture: the emulator opens an SDL window on an X11 display and draws Vulkan into it. Vulkan goes through Vortek:
  the emulator's `libvulkan_vortek.so` talks to a Vortek **server inside the app** (JICA98/vortek, branch `bachata-server`,
  LGPL-2.1, source in `runtime/sources/vortek-server` of the emulator source) which calls Android's Vulkan.
  The window itself needs an X server: JICA98/bachata-xserver (LGPL-2.1, Java + native) embedded in the app.
  **So the earlier idea of skipping the X server is wrong: SDL creates an X11 window, so ArmPlay has to embed that X server
  and show its window in its own view** (then screen layouts, Cast and screenshots work off that view).
- The emulator is started through the loader (`libbachata_host_loader.so` → `ld-linux-aarch64.so.1`) with the runtime's `host`
  folder as the library path and `VK_ICD_FILENAMES` pointing at the Vortek ICD; the exact environment Bachata uses is not in the
  open source (its Android app is closed), so it has to be reconstructed and tested on a phone.

## ArmPlay work list
1. Downloader: `runtime-base` once (shared), `shadps4-addon` on the first PS4 game; checks against the manifests.
2. Embed bachata-xserver and the Vortek server (Java/native, LGPL: keep their licence files, credit in Settings > Credits).
3. Process: start/stop the emulator through the loader; socket server for the protocol; audio socket to AudioTrack.
4. Input: map ArmPlay's controllers and the PlayStation touch layout to the PS4 button mask; send INPUT lines at a steady rate.
5. Game screen: embed the X window; pause = stop sending frames / SIGSTOP the process; quit = SIGTERM then kill.
6. Library: PS4 system (extracted game folders with `eboot.bin`, or CUSA id), firmware modules in Game Data/PS4, settings page.

## Honest expectations
Bachata's own releases only get games like Bloodborne to menus or early scenes on phones, so expect that at first.
