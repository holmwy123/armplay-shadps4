#!/usr/bin/env python3
"""Splits the Bachata runtime.zip into what every ArmPlay runtime program shares (runtime-base.zip: glibc, loader, Vulkan loader,
the Vortek graphics relay, X11 pieces, certificates) and what only PS4 needs (shadps4-addon.zip: the emulator itself, 99 MB).
usage: split.py runtime.zip manifest.json outdir"""
import json, sys, zipfile, hashlib, os

src, manifest_path, out = sys.argv[1:4]
os.makedirs(out, exist_ok=True)
ADDON = {"host/shadps4-arm64-fex", "usr/share/bachata/shadps4-arm64-fex-needed.txt"}
DROP = {"host/fexcore-guest-harness", "host/fexcore-smoke", "bin/probes/vortek_probe_aarch64"}   # test programs, not needed to play

zin = zipfile.ZipFile(src)
base = zipfile.ZipFile(os.path.join(out, "runtime-base.zip"), "w", zipfile.ZIP_STORED)
addon = zipfile.ZipFile(os.path.join(out, "shadps4-addon.zip"), "w", zipfile.ZIP_STORED)
files = {"base": [], "addon": []}
for info in zin.infolist():
    if info.is_dir() or info.filename in DROP:
        continue
    data = zin.read(info.filename)
    which, z = ("addon", addon) if info.filename in ADDON else ("base", base)
    zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
    zi.external_attr = info.external_attr          # keeps the executable bits
    zi.compress_type = zipfile.ZIP_STORED
    z.writestr(zi, data)
    files[which].append({"path": info.filename, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()})
base.close(); addon.close()

m = json.load(open(manifest_path))
for name, key in (("runtime-base.manifest.json", "base"), ("shadps4-addon.manifest.json", "addon")):
    json.dump({"schemaVersion": 1, "kind": key, "runtimeVersion": m.get("runtimeVersion"), "protocolVersion": m.get("protocolVersion"),
               "components": m.get("components"), "files": files[key]}, open(os.path.join(out, name), "w"), indent=1)
for n in os.listdir(out):
    print(n, os.path.getsize(os.path.join(out, n)))
