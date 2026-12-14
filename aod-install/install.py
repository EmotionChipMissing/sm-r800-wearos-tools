#!/usr/bin/env python3
"""Prepare and stage the verified SM-R800 v1.0 AOD binaries without compiling."""

import argparse
import bz2
import hashlib
import io
import json
from pathlib import Path
import re
import shlex
import struct
import subprocess
import sys
import tarfile
import tempfile
import uuid
import zipfile


ROOT = Path(__file__).resolve().parent
PAYLOAD = ROOT / "payload"
TRIAL = "/oem/r800dev/android/aod-clock-trial"
SAMPLER = "/data/local/tmp/r800-adaptive-aod-public"
BOOT_PARTITION_SIZE = 18 * 1024 * 1024
MD5_LINE = re.compile(rb"([0-9a-f]{32})[ \t]+[^\r\n]+\n?\Z")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def check(data, expected, label):
    if sha256(data) != expected:
        raise ValueError(f"{label} does not match the supported v1.0 build.")
    return data


def signed_number(data):
    """Read a sign-magnitude 64-bit integer from a BSDIFF40 stream."""
    n = int.from_bytes(data, "little")
    return -(n & ((1 << 63) - 1)) if n >> 63 else n


def apply_delta(base, filename, info):
    delta = check((PAYLOAD / filename).read_bytes(), info["delta_sha256"], filename)
    if len(delta) < 32 or delta[:8] != b"BSDIFF40":
        raise ValueError(f"Invalid patch header in {filename}")
    ctrl_len, diff_len, size = (signed_number(delta[i:i + 8]) for i in (8, 16, 24))
    diff_start = 32 + ctrl_len
    extra_start = diff_start + diff_len
    if min(ctrl_len, diff_len) < 0 or extra_start > len(delta) or size != info["output_size"]:
        raise ValueError(f"Invalid patch lengths in {filename}")

    ctrl = bz2.decompress(delta[32:diff_start])
    diff = bz2.decompress(delta[diff_start:extra_start])
    extra = bz2.decompress(delta[extra_start:])
    if len(ctrl) % 24 or len(diff) + len(extra) != size:
        raise ValueError(f"Invalid patch streams in {filename}")

    result = bytearray()
    old_pos = diff_pos = extra_pos = 0
    for pos in range(0, len(ctrl), 24):
        diff_count, extra_count, advance = (
            signed_number(ctrl[pos + i:pos + i + 8]) for i in (0, 8, 16)
        )
        if (min(diff_count, extra_count) < 0
                or diff_pos + diff_count > len(diff)
                or extra_pos + extra_count > len(extra)):
            raise ValueError(f"Invalid patch instructions in {filename}")
        block = bytearray(diff[diff_pos:diff_pos + diff_count])
        first = max(0, -old_pos)
        last = min(diff_count, len(base) - old_pos)
        if last > first:
            block[first:last] = bytes(
                (a + b) & 255
                for a, b in zip(block[first:last], base[old_pos + first:old_pos + last])
            )
        result.extend(block)
        result.extend(extra[extra_pos:extra_pos + extra_count])
        diff_pos += diff_count
        extra_pos += extra_count
        old_pos += diff_count + advance
    if len(result) != size:
        raise ValueError(f"Incomplete patch in {filename}")
    return check(bytes(result), info["output_sha256"], info["output_name"])


def stock_boot(release, info):
    with release.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != info["upstream_zip_sha256"]:
            raise ValueError("Use the original Depth118 v1.0 R800-WearOS.zip.")
    with zipfile.ZipFile(release) as package, package.open("R800-WearOS.tar.md5") as stream:
        with tarfile.open(fileobj=stream, mode="r|*") as archive:
            for entry in archive:
                if entry.name == "dzImage" and entry.isfile() and entry.size == BOOT_PARTITION_SIZE:
                    return check(archive.extractfile(entry).read(), info["upstream_boot_sha256"], "Stock boot image")
    raise ValueError("No matching dzImage in the release.")


def validate_ap(data):
    checksum = MD5_LINE.search(data[-256:])
    offset = len(data) - 256 + checksum.start() if checksum else None
    if offset is None or hashlib.md5(data[:offset]).hexdigest().encode() != checksum.group(1):
        raise ValueError("Invalid Odin MD5 trailer.")
    with tarfile.open(fileobj=io.BytesIO(data[:offset]), mode="r:") as archive:
        members = archive.getmembers()
        if (len(members) != 1 or members[0].name != "dzImage"
                or not members[0].isfile() or members[0].size != BOOT_PARTITION_SIZE):
            raise ValueError("The AP archive must contain only the SM-R800 boot image.")


def install_file(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f"Refusing to overwrite {path}")
    else:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(data)
        try:
            temporary.rename(path) if sys.platform == "win32" else temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
    print(path)


def prepare(args, info):
    base = stock_boot(args.release, info)
    for variant, target in info["boot_variants"].items():
        data = apply_delta(base, variant + ".bsdiff", target)
        validate_ap(data)
        install_file(args.output / target["output_name"], data)


class Watch:
    def __init__(self, serial):
        self.adb = ["adb", "-s", serial]

    def read(self, remote_file):
        return subprocess.check_output(self.adb + ["exec-out", "cat", remote_file], timeout=180)

    def shell(self, command):
        return subprocess.check_output(self.adb + ["shell", command], text=True, timeout=180).strip()

    def identify(self):
        if self.shell("getprop ro.boot.hardware") != "r800":
            raise ValueError("This kit requires an SM-R800 already running the Wear OS port.")
        note = self.read("/sys/kernel/notes")
        signature = struct.pack("<III", 4, 20, 3) + b"GNU\0"
        pos = note.find(signature)
        if pos < 0 or len(note) < pos + len(signature) + 20:
            raise ValueError("Could not verify the running kernel build ID.")
        begin = pos + len(signature)
        return note[begin:begin + 20].hex()

    def push(self, path, destination):
        subprocess.run(self.adb + ["push", str(path), destination], check=True, timeout=180)


def need_kernel(watch, permitted):
    build = watch.identify()
    if build not in permitted:
        raise ValueError(f"Unsupported running kernel build ID: {build}")


def stage(args, info):
    watch = Watch(args.serial)
    variant = args.variant
    allowed = info["upstream_kernel_build_ids"]
    if variant == "combined":
        allowed = allowed + info["boot_variants"]["brightness"]["kernel_build_ids"]
    need_kernel(watch, allowed)
    target = info["boot_variants"][variant]
    ap = check(args.ap.read_bytes(), target["output_sha256"], "Prepared AP archive")
    validate_ap(ap)
    if variant == "brightness":
        print("Brightness image verified. Flash it in AP, then run sampler.")
        return

    base = check(watch.read("/system/framework/services.jar"), info["stock_services_sha256"], "Watch framework")
    startup = check(watch.read("/oem/r800dev/start.sh"), info["start_sha256"], "Watch startup script")
    patched = {
        "services.jar": apply_delta(base, "framework.bsdiff", info["framework"]),
        "start.sh": apply_delta(startup, "startup.bsdiff", info["startup"]),
    }

    watch.shell(f"set -e; umask 077; test ! -e {TRIAL}/enabled; mkdir -p {TRIAL}")
    with tempfile.TemporaryDirectory(prefix="r800-aod-stage-") as directory:
        for name, data in patched.items():
            path = Path(directory) / name
            path.write_bytes(data)
            remote = "/data/local/tmp/r800-aod-stage-" + uuid.uuid4().hex
            staged = f"{TRIAL}/{name}.next-{uuid.uuid4().hex}"
            try:
                watch.push(path, remote)
                watch.shell(
                    f'set -e; umask 077; cat {remote} > {staged}; '
                    f'test "$(sha256sum {staged} | cut -d " " -f1)" = {sha256(data)}; '
                    f'mv -f {staged} {TRIAL}/{name}'
                )
            finally:
                watch.shell(f"rm -f {remote} {staged}")

    watch.shell(
        f'set -e; umask 077; test ! -e {TRIAL}/enabled; '
        f'test "$(sha256sum {TRIAL}/services.jar | cut -d " " -f1)" = {info["framework"]["output_sha256"]}; '
        f'test "$(sha256sum {TRIAL}/start.sh | cut -d " " -f1)" = {info["startup"]["output_sha256"]}; '
        f'touch {TRIAL}/pending; sync'
    )
    print("One boot of the clock fix is armed. Flash the combined boot-only archive in AP.")


def status(args, info):
    watch = Watch(args.serial)
    build = watch.identify()
    jar = sha256(watch.read("/system/framework/services.jar"))
    print("Kernel build ID:", build)
    print("Active framework:", "clock fix" if jar == info["framework"]["output_sha256"] else
          "stock v1.0" if jar == info["stock_services_sha256"] else "different build")
    print(watch.shell(
        f'for flag in pending enabled used; do if [ -f "{TRIAL}/$flag" ]; then echo "$flag"; fi; done'
    ) or "No clock boot flags.")


def enable(args, info):
    watch = Watch(args.serial)
    need_kernel(watch, info["boot_variants"]["combined"]["kernel_build_ids"])
    check(watch.read("/system/framework/services.jar"), info["framework"]["output_sha256"], "Active trial framework")
    watch.shell(
        f'set -e; umask 077; test ! -e {TRIAL}/pending; '
        f'test "$(sha256sum {TRIAL}/services.jar | cut -d " " -f1)" = {info["framework"]["output_sha256"]}; '
        f'test "$(sha256sum {TRIAL}/start.sh | cut -d " " -f1)" = {info["startup"]["output_sha256"]}; '
        f'touch {TRIAL}/enabled; sync'
    )
    print("Clock fix will load on future boots.")


def disable(args, info):
    watch = Watch(args.serial)
    watch.identify()
    watch.shell(f"rm -f {TRIAL}/pending {TRIAL}/enabled; sync")
    print("Clock fix is disarmed. Restart to return to the original framework.")


def sampler(args, info):
    watch = Watch(args.serial)
    allowed = info["boot_variants"]["combined"]["kernel_build_ids"] + info["boot_variants"]["brightness"]["kernel_build_ids"]
    need_kernel(watch, allowed)
    if not 60 <= args.seconds <= 900:
        raise ValueError("The brightness trial must last 60–900 seconds.")
    watch.shell(f"umask 077; mkdir -p {SAMPLER}")
    for name in ("adaptive-aod.jar", "run-trial.sh"):
        local = PAYLOAD / name
        check(local.read_bytes(), info["sampler_hashes"][name], name)
        watch.push(local, f"{SAMPLER}/{name}")
    subprocess.run(watch.adb + ["shell", f"sh {SAMPLER}/run-trial.sh {args.seconds}"], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    prep = commands.add_parser("prepare", help="Generate the boot-only AP archives locally")
    prep.add_argument("release", type=Path, help="Original Depth118 v1.0 R800-WearOS.zip")
    prep.add_argument("--output", type=Path, default=ROOT / "output")
    for action, description in (
        ("stage", "Verify the watch and arm one boot of the combined clock fix"),
        ("status", "Identify the running kernel, framework, and boot flags"),
        ("enable", "Keep a successful clock trial enabled across reboots"),
        ("disable", "Disarm the clock fix for the next reboot"),
        ("sampler", "Run the prebuilt adaptive-brightness trial"),
    ):
        command = commands.add_parser(action, help=description)
        command.add_argument("--serial", required=True, help="Watch entry in adb devices")
        if action == "stage":
            command.add_argument("--ap", type=Path, required=True, help="Selected prepared AP archive")
            command.add_argument("--variant", choices=("combined", "brightness"), default="combined")
        if action == "sampler":
            command.add_argument("--seconds", type=int, default=420)
    args = parser.parse_args()
    info = json.loads((PAYLOAD / "metadata.json").read_text(encoding="utf-8"))
    try:
        {"prepare": prepare, "stage": stage, "status": status, "enable": enable,
         "disable": disable, "sampler": sampler}[args.action](args, info)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Stopped: {error}\n")


if __name__ == "__main__":
    main()
