#!/usr/bin/env python3
"""Verify, stage, install or roll back SICD Control on Depth118 SM-R800 v1.0."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
from types import ModuleType
import uuid

ROOT = Path(__file__).resolve().parent
SUPPORT = ROOT / "support"
RECEIPT = ROOT / "stage-receipt.txt"
APP = "io.github.emotionchipmissing.r800.sicd"
APK = "SM-R800-SICD-Control.apk"
O = "/oem/r800dev"
A = O + "/android/aod-clock-trial"
S = O + "/android/bt-sicd-switch"
NODE = "/sys/power/cpupm/sicd"
FACTORY = "323690a949c2985fe0b3a715a8881c5a03a99720f83bd34ac5a3d7de33fd8c96"
HELPER = "fbb6aed810480245d7bd815b38e324b39f4809d9165db75edb5e998d766a57ff"
START = "251200ec1b11a17cee0fcc552d3e3ac7261603ff96a9fb158054dc8edc3b235d"
ARCHIVES = {
    "switch": ("SM-R800-v1.0-SICD-Control.tar.md5", "5580355aced68c419d5c58cacd96d56b87a7bda3113bcf80e1bb976812910a92"),
    "stock": ("SM-R800-v1.0-BOOT-Rollback.tar.md5", "b04d649b36134931c9ff2bfb4a7d1292818b6e9dc211c0d7fe622feaa961c4e5"),
    "combined": ("SM-R800-v1.0-AOD-Combined.tar.md5", "1d6c0c12d41f254cc5d96d406a7f38a255ea80079cc6ab9d2f501dbfa6690fc8"),
}
BT = {
    "/system/lib/libbluetooth.so": "7396535d2bdd186c9b4afe4078709e9f80b89b398b3bf3add5ced5ff559f25f9",
    "/vendor/lib/libbt-vendor.so": "95b12847ab1a4b50cb8aea9f0f3fced86ac40d536a8d1707061a9eca26b9af63",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def verify_files():
    sums = {}
    for line in (ROOT / "SHA256SUMS.txt").read_text(encoding="ascii").splitlines():
        sha, name = line.split("  ", 1)
        p = ROOT / name
        require(p.resolve().is_relative_to(ROOT) and name not in sums, "Invalid manifest path")
        require(digest(p.read_bytes()) == sha, f"Damaged kit file {name}")
        sums[name] = sha
    for name in (APK, "kit.py", "support/flash.py", "support/install.py", "support/netodin.source",
                 "support/inputs.json", "support/payload/framework.bsdiff", "support/payload/startup.bsdiff"):
        require(name in sums, "Incomplete kit")
    require(sums.get("support/helper.sh") == HELPER and sums.get("support/start.sh") == START,
            "Unexpected startup files")
    sys.path.insert(0, str(SUPPORT))
    import install as lib
    import flash as guard
    for name, sha in ARCHIVES.values():
        require(sums.get("images/" + name) == sha, f"Wrong image {name}")
        lib.validate_ap((ROOT / "images" / name).read_bytes())
    require(sums["support/netodin.source"] == guard.NETODIN_SHA256, "Unexpected driver")
    return lib, guard, json.loads((SUPPORT / "inputs.json").read_bytes()), sums[APK]


class Watch:
    def __init__(self, serial):
        require(bool(serial.strip()), "An explicit ADB serial is required")
        self.adb = ["adb", "-s", serial]

    def shell(self, command):
        return subprocess.check_output(self.adb + ["shell", command], timeout=90, text=True).strip()

    def read(self, remote):
        return subprocess.check_output(self.adb + ["exec-out", "cat", remote], timeout=240)

    def exists(self, path):
        return self.shell(f"if [ -e {path} ] || [ -L {path} ]; then echo yes; else echo no; fi") == "yes"

    def sha(self, path):
        value = self.shell(f"test -f {path} && test ! -L {path} && sha256sum {path}")
        require(re.match(r"^[0-9a-f]{64}\s", value), f"Cannot verify {path}")
        return value.split()[0]

    def put(self, source, dest, expected):
        if self.exists(dest):
            require(self.sha(dest) == expected, f"Refusing to overwrite {dest}")
            return
        nonce = uuid.uuid4().hex
        tmp = "/data/local/tmp/sicd-" + nonce
        staged = dest + ".stage-" + nonce
        try:
            subprocess.run(self.adb + ["push", str(source), tmp], check=True, timeout=240)
            self.shell(f"set -e; umask 077; cat {tmp} > {staged}; "
                       f'test "$(sha256sum {staged} | cut -d " " -f1)" = {expected}; '
                       f"test ! -e {dest}; test ! -L {dest}; mv {staged} {dest}")
            require(self.sha(dest) == expected, f"Readback failed for {dest}")
        finally:
            self.shell(f"rm -f {tmp} {staged}")

    def app_hash(self):
        path = self.shell(f"pm path {APP} || true")
        if not path:
            return None
        require(re.fullmatch(r"package:/data/app/[A-Za-z0-9._~+=/-]+/base\.apk", path),
                "Unexpected APK location")
        return self.sha(path[8:])

    def install_app(self, expected):
        if self.app_hash() is None:
            subprocess.run(self.adb + ["install", str(ROOT / APK)], check=True, timeout=180)
        require(self.app_hash() == expected, "SICD Control APK verification failed")


def identify(w, info):
    for prop, expected in (("ro.hardware", "r800"), ("ro.product.device", "r11btwifi"),
                           ("ro.build.id", "RWDC.230905.003"), ("ro.build.version.sdk", "30"),
                           ("sys.boot_completed", "1")):
        require(w.shell("getprop " + prop) == expected, f"Unsupported or incomplete boot ({prop})")
    require(w.shell("am get-current-user") == "0", "Only the primary watch user is supported")
    raw = w.read("/sys/kernel/notes")
    needle = struct.pack("<III", 4, 20, 3) + b"GNU\0"
    pos = raw.find(needle)
    require(pos >= 0, "Missing kernel build ID")
    kernel = raw[pos+len(needle):pos+len(needle)+20].hex()
    variants = info["boot_variants"]
    require(kernel in (info["upstream_kernel_build_ids"] + variants["combined"]["kernel_build_ids"]
                       + variants["brightness"]["kernel_build_ids"]), "Unsupported kernel " + kernel)
    require(w.sha(O + "/start.sh") == info["start_sha256"], "Unexpected base startup")
    require(not w.exists(O + "/android/DEV"), "Use a normal boot with maintenance mode off")
    for path in (O + "/android", A, S):
        w.shell(f"test ! -L {path}")
    mode = w.shell("cat " + NODE)
    require(mode in ("enabled", "disabled"), "Unknown SICD state")
    jar = w.sha("/system/framework/services.jar")
    require(jar in (info["stock_services_sha256"], info["framework"]["output_sha256"]),
            "Unexpected live services.jar")
    active = jar == info["framework"]["output_sha256"]
    helper = w.sha(O + "/android-helper.sh")
    print("SM-R800 / v1.0 - kernel", kernel)
    print("SICD:", mode, "| Clock framework:", "active" if active else "stock",
          "| SICD helper:", "active" if helper == HELPER else "inactive")
    return kernel, active, helper, mode


def inspect_ready(w, info, apk_sha):
    kernel, active, helper, mode = identify(w, info)
    require(helper == FACTORY, "Different or already active helper. Use status or keep.")
    require(mode == "enabled", "Start with the kernel default enabled")
    for path, sha in BT.items():
        require(w.sha(path) == sha, f"Unexpected Bluetooth library {path}")
    require(w.app_hash() in (None, apk_sha), "Different SICD Control APK already installed")
    require(not w.exists(S + "/bypassed"), "Previous manual bypass found")
    for flag in (A + "/enabled", A + "/pending", A + "/used", S + "/enabled"):
        if w.exists(flag):
            w.shell(f"test -f {flag} && test ! -L {flag}")
    if w.exists(A + "/enabled"):
        require(active and not w.exists(A + "/pending"), "Unexpected AOD configuration")
    if active:
        require(kernel in info["boot_variants"]["combined"]["kernel_build_ids"], "Unknown AOD kernel")
    for path, expected in ((A + "/services.jar", info["framework"]["output_sha256"]),
                           (A + "/start.sh", info["startup"]["output_sha256"]),
                           (S + "/start.sh", START), (S + "/helper.sh", HELPER)):
        if w.exists(path):
            require(w.sha(path) == expected, f"Incompatible staged file {path}")
    require(w.shell("cat /sys/class/power_supply/ac/online") == "1", "Place watch on its dock")
    require(int(w.shell("cat /sys/class/power_supply/battery/capacity")) >= 50, "Charge to at least 50%")
    return active


def stage(w, lib, info, apk_sha):
    RECEIPT.unlink(missing_ok=True)
    active = inspect_ready(w, info, apk_sha)
    # Reconstruct the verified AOD files from this watch. No donor JAR in the kit.
    if active:
        jar = w.read("/system/framework/services.jar")
    else:
        base = lib.check(w.read("/system/framework/services.jar"), info["stock_services_sha256"], "Framework")
        jar = lib.apply_delta(base, "framework.bsdiff", info["framework"])
    lib.check(jar, info["framework"]["output_sha256"], "Clock framework")
    start = lib.apply_delta(lib.check(w.read(O + "/start.sh"), info["start_sha256"], "Startup"),
                            "startup.bsdiff", info["startup"])
    w.install_app(apk_sha)
    w.shell(f"set -e; umask 077; mkdir -p {A} {S}; test ! -L {A}; test ! -L {S}")
    with tempfile.TemporaryDirectory(prefix="r800-clock-") as directory:
        for name, data in (("services.jar", jar), ("start.sh", start)):
            local = Path(directory) / name
            local.write_bytes(data)
            w.put(local, A + "/" + name, digest(data))
    w.put(SUPPORT / "helper.sh", S + "/helper.sh", HELPER)
    w.put(SUPPORT / "start.sh", S + "/start.sh", START)
    inspect_ready(w, info, apk_sha)
    w.shell(f"set -e; umask 077; touch {S}/enabled; "
            f"if [ ! -f {A}/enabled ]; then touch {A}/pending; fi; sync")
    require(w.exists(S + "/enabled") and (w.exists(A + "/pending") or w.exists(A + "/enabled")),
            "Missing startup marker")
    RECEIPT.write_text(ARCHIVES["switch"][1] + "\n", encoding="ascii")
    print("Stage verified. Keep this folder. Leave SICD at the default until after keep.")


def keep(w, info, apk_sha):
    kernel, active, helper, _ = identify(w, info)
    require(active and helper == HELPER and kernel in info["boot_variants"]["combined"]["kernel_build_ids"],
            "Trial did not load. Do not keep it. Check the troubleshooting guide.")
    require(w.app_hash() == apk_sha, "Unexpected switch app")
    for path, sha in ((A + "/services.jar", info["framework"]["output_sha256"]),
                      (A + "/start.sh", info["startup"]["output_sha256"]),
                      (S + "/start.sh", START), (S + "/helper.sh", HELPER)):
        require(w.sha(path) == sha, f"Unexpected staged file {path}")
    w.shell(f"set -e; umask 077; test -f {S}/enabled; test ! -L {S}/enabled; "
            f"test ! -e {A}/pending; test ! -L {A}/enabled; touch {A}/enabled; sync")
    require(w.exists(A + "/enabled"), "AOD hook not enabled")
    print("Hook enabled. In SICD Control tap Disable SICD if needed, then restart normally.")


def bypass(w, info):
    identify(w, info)
    w.shell(f"set -e; cd {S}; test -f enabled; test ! -L enabled; test ! -e bypassed; "
            "test ! -L bypassed; mv enabled bypassed; sync")
    print("The switch will be bypassed after a normal restart. AOD files are unchanged.")


def driver_module(guard):
    mod = ModuleType("netodin")
    path = SUPPORT / "netodin.source"
    blob = guard.check(path.read_bytes(), guard.NETODIN_SHA256, "Driver")
    exec(compile(blob, "netodin.source", "exec"), mod.__dict__)
    guard.guard_flasher(mod)
    return mod


def transfer(variant, lib, guard):
    filename, sha = ARCHIVES[variant]
    if variant == "switch":
        require(RECEIPT.is_file() and RECEIPT.read_text(encoding="ascii").strip() == sha,
                "Run stage successfully for this watch first")
    data = lib.check((ROOT / "images" / filename).read_bytes(), sha, filename)
    lib.validate_ap(data)
    driver = driver_module(guard)
    with tempfile.TemporaryDirectory(prefix="r800-boot-") as directory:
        path = Path(directory) / filename
        path.write_bytes(data)
        lib.check(path.read_bytes(), sha, "AP copy")
        print("SM-R800 boot only:", filename, flush=True)
        print("Keep the watch on the dock. Connect to its SM-R800 AP when listening.", flush=True)
        driver.flash_ap_package(str(path))
    if variant == "switch":
        RECEIPT.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("check", help="Offline kit and archive integrity checks")
    for action, description in (("status", "Read the watch state without making changes"),
                                ("preflight", "Check the watch without making changes"),
                                ("stage", "Install APK and prepare verified startup files"),
                                ("keep", "Keep a successful trial on subsequent boots"),
                                ("bypass", "Bypass the switch after restarting")):
        commands.add_parser(action, help=description).add_argument("--serial", required=True)
    for action in ("flash", "rollback"):
        cmd = commands.add_parser(action, help="Write one verified boot image via Download (Wireless)")
        cmd.add_argument("--model", required=True, choices=["SM-R800"])
        if action == "rollback":
            cmd.add_argument("--to", required=True, choices=["stock", "combined"])
    args = parser.parse_args()
    try:
        lib, guard, info, app = verify_files()
        if args.action == "check":
            driver_module(guard)
            print("Kit verified. Three boot-only images, startup files, APK and guarded driver OK.")
        elif args.action in ("flash", "rollback"):
            transfer("switch" if args.action == "flash" else args.to, lib, guard)
        else:
            w = Watch(args.serial)
            if args.action == "status":
                identify(w, info)
                print("Persistent AOD hook:", w.exists(A + "/enabled"), "| Selector:", w.exists(S + "/enabled"))
            elif args.action == "preflight":
                inspect_ready(w, info, app)
                print("Preflight passed. No watch changes.")
            elif args.action == "stage":
                stage(w, lib, info, app)
            elif args.action == "keep":
                keep(w, info, app)
            elif args.action == "bypass":
                bypass(w, info)
    except (OSError, ValueError, subprocess.SubprocessError, KeyError) as error:
        parser.exit(1, f"Stopped: {error}\n")


if __name__ == "__main__":
    main()
