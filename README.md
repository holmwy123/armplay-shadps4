# armplay-shadps4

ArmPlay's PS4 core (experimental). GitHub Actions builds the ARM64 build of [shadPS4](https://github.com/shadps4-emu/shadPS4)
from [zenithblue-oss/shadps4-arm64](https://github.com/zenithblue-oss/shadps4-arm64) (Bachata S4's core: FEX runs the games'
x86-64 code) together with the Linux files it runs in, and publishes them as the `armplay-latest` release. ArmPlay downloads
them the first time a PS4 game starts.

No firmware, keys or games are included: players use files from their own PS4.

License: GPL-2.0-or-later (shadPS4); see the upstream repository for the licenses of the bundled runtime parts.
