"""Offline release tests. Never call adb, mount anything, or listen on a socket."""
import argparse
import lzma
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import kit


def rejected(function):
    try:
        function()
    except (ValueError, FileNotFoundError, subprocess.CalledProcessError):
        return
    raise AssertionError("Expected rejection")


def images(lib, guard):
    driver = kit.driver_module(guard)
    rejected(lambda: driver.send_control_packet(None, driver.CMD_FILE_TRANSFER, 0))
    rejected(lambda: driver.parse_pit(b"wrong PIT"))
    rejected(lambda: driver.send_control_packet(None, driver.CMD_FILE_TRANSFER, 0))
    def image(key):
        file = kit.ROOT / "images" / kit.ARCHIVES[key][0]
        require_md5 = driver.verify_md5(str(file))
        assert require_md5
        with tarfile.open(file) as t:
            return t.extractfile("dzImage").read()
    combined, switch = image("combined"), image("switch")
    a = 2048 + 0xF8839C
    b = a + 4388
    assert combined[:a] == switch[:a] and combined[b+4:] == switch[b+4:]
    size = int.from_bytes(switch[b:b+4], "little")
    assert 0 < size <= b-a and not any(switch[a+size:b])
    raw = lzma.decompress(switch[a:a+size])
    wrapper = (kit.ROOT / "kernel-source/sicd-wrapper.sh").read_bytes()
    assert raw.count(wrapper) == 1 and kit.START.encode() in wrapper
    assert kit.HELPER.encode() in (kit.SUPPORT / "start.sh").read_bytes()
    assert kit.APP.encode() in (kit.SUPPORT / "helper.sh").read_bytes()
    rejected(lambda: lib.validate_ap(b"bad image"))
    print("PASS archive checks, live-PIT gate and kernel comparison")


def simulate(root, stock, original, lib, info, apk_sha):
    # The only shell interpreter here is BusyBox in an isolated temporary tree.
    busy = shutil.which("busybox")
    assert busy and str(root).startswith("/tmp/") and " " not in str(root)
    def sh(code):
        return subprocess.check_output([busy, "sh", "-c", code], cwd=root, text=True).strip()

    class TestWatch(kit.Watch):
        def __init__(self):
            self.adb = ["FAKE"]
            self.installed = None
            self.battery = "81"
            self.model = "r800"
            self.kernel = info["upstream_kernel_build_ids"][0]
            self.current = stock
            self.helper = kit.FACTORY
            self.interrupt = True

        def read(self, remote):
            if remote == "/sys/kernel/notes":
                return struct.pack("<III", 4, 20, 3) + b"GNU\0" + bytes.fromhex(self.kernel)
            if remote == "/system/framework/services.jar":
                return self.current
            if remote == kit.O + "/start.sh":
                return original
            raise AssertionError(remote)

        def sha(self, path):
            if path in kit.BT:
                return kit.BT[path]
            if path == kit.O + "/android-helper.sh":
                return self.helper
            if path in (kit.O + "/start.sh", "/system/framework/services.jar"):
                return kit.digest(self.read(path))
            return super().sha(path)

        def shell(self, command):
            props = {"ro.hardware": self.model, "ro.product.device":"r11btwifi",
                     "ro.build.id":"RWDC.230905.003", "ro.build.version.sdk":"30",
                     "sys.boot_completed":"1"}
            if command.startswith("getprop "):
                return props[command.split()[1]]
            if command == "am get-current-user":
                return "0"
            if command.startswith("cat /sys/"):
                return {kit.NODE:"enabled", "/sys/class/power_supply/ac/online":"1",
                        "/sys/class/power_supply/battery/capacity":self.battery}[command[4:]]
            assert "/oem/" in command or "/data/local/tmp/" in command
            safe = command.replace(kit.O, str(root)).replace("/data/local/tmp/", str(root)+"/")
            return sh(safe)

        def app_hash(self):
            return self.installed

        def install_app(self, expected):
            self.installed = expected

    w = TestWatch()
    def push(args, **kw):
        assert args[:2] == ["FAKE","push"] and args[3].startswith("/data/local/tmp/sicd-")
        if w.interrupt and args[2].endswith("helper.sh"):
            raise OSError("simulated ADB loss")
        shutil.copyfile(args[2], root / Path(args[3]).name)

    w.model = "r810"
    rejected(lambda: kit.stage(w, lib, info, apk_sha))
    w.model = "r800"
    w.battery = "15"
    rejected(lambda: kit.stage(w, lib, info, apk_sha))
    w.battery = "81"
    w.current = b"wrong framework"
    rejected(lambda: kit.stage(w, lib, info, apk_sha))
    assert w.installed is None
    w.current = stock
    with patch.object(subprocess, "run", side_effect=push) as stub:
        # Keep the mock specific to ADB file transfers.
        stub.side_effect = lambda *a, **k: push(*a, **k) if a[0][0] == "FAKE" else real_run(*a, **k)
        try:
            kit.stage(w, lib, info, apk_sha)
        except OSError as err:
            assert str(err) == "simulated ADB loss"
        else:
            raise AssertionError("Interruption missed")
        assert not kit.RECEIPT.exists() and not w.exists(kit.S + "/enabled")
        w.interrupt = False
        kit.stage(w, lib, info, apk_sha)
        assert w.exists(kit.A + "/pending") and kit.RECEIPT.exists()
        rejected(lambda: kit.keep(w, info, apk_sha))
        w.kernel = info["boot_variants"]["combined"]["kernel_build_ids"][-1]
        w.current = (root / "android/aod-clock-trial/services.jar").read_bytes()
        w.helper = kit.HELPER

        wrapper = (kit.ROOT / "kernel-source/sicd-wrapper.sh").read_text()
        wrapper = wrapper.replace("B=/data/r800dev/bin/busybox", "B="+busy)
        wrapper = wrapper.replace("/data/r800dev", str(root)).replace('exec "$B" sh ', 'exec echo ')
        assert 'exec "$B"' not in wrapper
        runtime = root / ".aod-clock-runtime"
        assert sh(wrapper) == str(runtime / "power-start.sh")
        assert sh(wrapper) == str(root / "start.sh")
        # Restage from the original watch after a trial expires.
        w.current, w.helper = stock, kit.FACTORY
        kit.stage(w, lib, info, apk_sha)
        assert sh(wrapper) == str(runtime / "power-start.sh")
        w.current, w.helper = (runtime / "services.jar").read_bytes(), kit.HELPER
        kit.keep(w, info, apk_sha)
        assert sh(wrapper) == str(runtime / "power-start.sh")
        # An existing Combined installation keeps its original enable flag.
        w.helper = kit.FACTORY
        kit.stage(w, lib, info, apk_sha)
        assert w.exists(kit.A + "/enabled") and not w.exists(kit.A + "/pending")
        w.helper = kit.HELPER
        kit.bypass(w, info)
        assert sh(wrapper) == str(runtime / "start.sh")
    print("PASS stock, interrupted stage, retry, trial expiry, keep, Combined upgrade and bypass")
    script = (kit.ROOT / "src/boot/after-boot.sh").read_text()
    script = script.replace(kit.O, str(root)).replace("/data/user_de", str(root)+"/users")
    script = script.replace(kit.NODE, str(root / "node"))
    script = script.replace("/system/bin/getprop sys.boot_completed", 'echo "$DONE"')
    assert "/sys/power" not in script and "/data/" not in script and "/oem/" not in script
    marker = root / "users/0" / kit.APP / "files/sicd-off"
    marker.parent.mkdir(parents=True)
    enabled = root / "android/bt-sicd-switch/enabled"
    def attempt(wanted, done=1):
        (root / "node").write_text("enabled\n")
        sh(f"B={busy}; DONE={done}\n" + script)
        assert (root / "node").read_text().strip() == wanted
    marker.touch()
    attempt("enabled")
    enabled.touch()
    attempt("enabled", done=0)
    attempt("0")
    attempt("0")
    marker.unlink()
    attempt("enabled")
    marker.symlink_to(enabled)
    attempt("enabled")
    marker.unlink()
    marker.write_text("invalid")
    attempt("enabled")
    marker.write_bytes(b"")
    (root / "android/DEV").touch()
    attempt("enabled")
    print("PASS preference, repeat boot, restore, bypass, malformed preference and maintenance guards")


real_run = subprocess.run
if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--stock-jar", type=Path)
    args.add_argument("--stock-start", type=Path)
    inputs = args.parse_args()
    lib, guard, info, apk_sha = kit.verify_files()
    read = Path.read_bytes
    with patch.object(Path, "read_bytes", lambda p: b"damaged" if p == kit.SUPPORT / "start.sh" else read(p)):
        rejected(kit.verify_files)
    print("PASS damaged startup file rejected")
    images(lib, guard)
    with tempfile.TemporaryDirectory() as work:
        kit.RECEIPT = Path(work) / "receipt"
        rejected(lambda: kit.transfer("switch", lib, guard))
        if inputs.stock_jar and inputs.stock_start:
            simulate(Path(work), inputs.stock_jar.read_bytes(), inputs.stock_start.read_bytes(),
                     lib, info, apk_sha)
