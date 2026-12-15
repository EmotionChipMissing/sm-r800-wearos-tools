"""Build the distribution from the v0.2.0 assets and pinned upstream checkout."""
import argparse
import gzip
import hashlib
import io
import json
import lzma
from pathlib import Path
import sys
import tarfile
import zipfile

HERE = Path(__file__).resolve().parent
AOD = HERE.parent / "aod-install"
sys.path.insert(0, str(AOD))
from install import check, sha256, validate_ap
from flash import NETODIN_SHA256

BASE = "SM-R800-v1.0-AOD-Combined.tar.md5"
STOCK = "SM-R800-v1.0-BOOT-Rollback.tar.md5"
IMAGE = "SM-R800-v1.0-SICD-Control.tar.md5"
APK = "SM-R800-SICD-Control.apk"
KIT = "SM-R800-v1.0-SICD-Control-Kit.zip"
AOD_ZIP = "SM-R800-v1.0-AOD-Install-Kit.zip"
HELPER = "323690a949c2985fe0b3a715a8881c5a03a99720f83bd34ac5a3d7de33fd8c96"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def lf(path):
    return path.read_bytes().replace(b"\r\n", b"\n")


def insert(source, needle, data, after=False):
    require(source.count(needle) == 1, "Ambiguous insertion point")
    return source.replace(needle, needle + data if after else data + needle)


def startup(normal, original):
    check(normal, HELPER, "Upstream helper")
    check(original, "d9dbe1aaeb4923251c1428cd144db09edf09f94f13216086510cfcf73cf57d41", "AOD startup")
    needle = b"    for c in 0 1; do echo 0 > /sys/devices/system/cpu/cpu$c/cpuidle/state1/disable 2>/dev/null; done\n"
    helper = insert(normal, needle, lf(HERE / "boot/after-boot.sh"), after=True)
    hook = lf(HERE / "boot/bind.sh").replace(b"@HELPER_HASH@", sha256(helper).encode())
    start = insert(original, b"\t# Our composer (zero-copy DECON present)", hook)
    wrapper = lf(HERE / "boot/wrapper.sh").replace(b"@START_HASH@", sha256(start).encode())
    require(sha256(helper).encode() in start and sha256(start).encode() in wrapper, "Broken pin")
    return helper, start, wrapper


def make_boot(base, wrapper):
    # Only the last regular file in this exact newc archive is replaced.
    validate_ap(base)
    with tarfile.open(fileobj=io.BytesIO(base), mode="r:") as t:
        entry, = t.getmembers()
        raw = t.extractfile(entry).read()
    a = 2048 + 0xF8839C
    b = a + 4388
    require(int.from_bytes(raw[b:b+4], "little") == b-a, "Unexpected archive size")
    cpio = check(gzip.decompress(raw[a:b]),
                 "2b34c6e1fccb21c36821db8c1cedef9b366135f1c4ef40dc8a48ad5d44b8295a", "Base initramfs")
    header, data = 8788, 8916
    require(cpio[header:header+6] == b"070701" and cpio[header+110:data] == b"r800-aod-start.sh\0",
            "Wrong boot wrapper")
    end = (data + int(cpio[header+54:header+62], 16) + 3) & ~3
    require(cpio[end+110:end+121] == b"TRAILER!!!\0", "Unexpected trailer")
    size = f"{len(wrapper):08x}".encode()
    archive = (cpio[:header+54] + size + cpio[header+62:data] + wrapper +
               b"\0" * (-len(wrapper) % 4) + cpio[end:end+124])
    archive += b"\0" * (-len(archive) % 512)
    packed = lzma.compress(archive, check=lzma.CHECK_CRC32,
                           filters=[{"id":lzma.FILTER_LZMA2, "dict_size":65536, "preset":9}])
    require(len(packed) <= b-a and lzma.decompress(packed) == archive, "Invalid replacement")
    image = raw[:a] + packed.ljust(b-a, b"\0") + len(packed).to_bytes(4,"little") + raw[b+4:]
    require(len(image) == len(raw) and image[:a] == raw[:a] and image[b+4:] == raw[b+4:],
            "Unexpected kernel, device tree or trailer change")
    result = io.BytesIO()
    with tarfile.open(fileobj=result, mode="w", format=tarfile.USTAR_FORMAT) as t:
        t.addfile(entry, io.BytesIO(image))
    tar = result.getvalue()
    ap = tar + f"{hashlib.md5(tar).hexdigest()}  {IMAGE[:-4]}\n".encode()
    validate_ap(ap)
    return ap


def assemble(old, upstream):
    bundle = check((old / AOD_ZIP).read_bytes(),
                   "ae2a32fee15f45c7b0fc531eb8391735c9ec7123b60de31dddd3c7aea560486a", "v0.2.0 ZIP")
    base = check((old / BASE).read_bytes(),
                 "1d6c0c12d41f254cc5d96d406a7f38a255ea80079cc6ab9d2f501dbfa6690fc8", "Combined")
    stock = check((old / STOCK).read_bytes(),
                  "b04d649b36134931c9ff2bfb4a7d1292818b6e9dc211c0d7fe622feaa961c4e5", "Rollback")
    validate_ap(stock)
    files = {f"images/{BASE}":base, f"images/{STOCK}":stock,
             APK:(HERE / "build" / APK).read_bytes(), "LICENSE":lf(HERE.parent / "LICENSE")}
    with zipfile.ZipFile(io.BytesIO(bundle)) as z:
        meta = json.loads(z.read("payload/metadata.json"))
        for name in z.namelist():
            if name.startswith("kernel-source/") or name == "UPSTREAM-LICENSE":
                files[name] = z.read(name)
        for name in ("framework.bsdiff", "startup.bsdiff"):
            files["support/payload/" + name] = z.read("payload/" + name)
    import install
    import tempfile
    with tempfile.TemporaryDirectory() as folder:
        saved = install.PAYLOAD
        try:
            install.PAYLOAD = Path(folder)
            (install.PAYLOAD / "startup.bsdiff").write_bytes(files["support/payload/startup.bsdiff"])
            original = install.apply_delta(check((upstream / "payload/start.sh").read_bytes(),
                                             meta["start_sha256"], "Upstream startup"),
                                         "startup.bsdiff", meta["startup"])
        finally:
            install.PAYLOAD = saved
    helper, start, wrapper = startup((upstream / "payload/android-helper.sh").read_bytes(), original)
    files.update({"support/helper.sh": helper, "support/start.sh": start,
                  "kernel-source/sicd-wrapper.sh": wrapper,
                  "images/" + IMAGE: make_boot(base, wrapper),
                  "support/netodin.source": check((upstream / "installer/netodin.py").read_bytes(),
                                                   NETODIN_SHA256, "NetOdin")})
    files["kernel-source/README.md"] += (
        b"\nFor SICD Control, use sicd-wrapper.sh instead of boot-wrapper.sh. "
        b"The release builder in src/assemble.py replaces only the startup wrapper in the "
        b"combined image and checks the surrounding bytes. See the installation guide for sources.\n")
    for name in ("flash.py", "install.py"):
        files["support/" + name] = lf(AOD / name)
    for name in ("app/MainActivity.java", "app/AndroidManifest.xml", "app/res/drawable/ic_sleep.xml",
                 "boot/after-boot.sh", "boot/bind.sh", "boot/wrapper.sh", "build_app.py",
                 "assemble.py", "test_kit.py"):
        files["src/" + name] = lf(HERE / name)
    files["src/toolchain.py"] = lf(HERE.parent / "toolchain.py")
    for name in ("README.md", "kit.py"):
        files[name] = lf(HERE / name)
    files["support/inputs.json"] = json.dumps({k:meta[k] for k in (
        "upstream_kernel_build_ids", "stock_services_sha256", "start_sha256",
        "boot_variants", "framework", "startup")}, indent=2).encode() + b"\n"
    files["SHA256SUMS.txt"] = "".join(f"{sha256(v)}  {k}\n" for k,v in sorted(files.items())).encode()
    result = io.BytesIO()
    with zipfile.ZipFile(result, "w") as archive:
        for name, blob in sorted(files.items()):
            info = zipfile.ZipInfo(name, (2026, 12, 15, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, blob, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
    return {KIT:result.getvalue(), APK:files[APK], IMAGE:files["images/"+IMAGE], STOCK:stock, BASE:base}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("v2_assets", type=Path)
    parser.add_argument("upstream", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    assets = assemble(args.v2_assets, args.upstream)
    assets["SHA256SUMS.txt"] = "".join(f"{sha256(v)}  {k}\n" for k,v in sorted(assets.items())).encode()
    args.output.mkdir(parents=True, exist_ok=True)
    for name, data in assets.items():
        (args.output / name).write_bytes(data)
        print(sha256(data), name)
