"""Rebuild the AOD clock patch for the tested SM-R800 framework."""

import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parent
STOCK_SHA256 = "2a9aae9ff9c6d42e0e6cd90830192335c0880470767f31886781f16d7c0abf50"
PATCHED_DEX_SHA256 = "c6a132103393cfe2040eca47d89e2ee5a46d52b27199cec88dbf158b0c8a4d3d"


def build(stock, smali_jar, output):
    digest = hashlib.sha256(stock.read_bytes()).hexdigest()
    if digest != STOCK_SHA256:
        raise SystemExit(f"Unsupported services.jar SHA-256: {digest}")
    if output.exists():
        raise SystemExit(f"Output already exists: {output}")

    with tempfile.TemporaryDirectory(prefix="r800-aod-clock-") as directory:
        work = Path(directory)
        smali = work / "smali"
        original_dex = work / "classes.dex"
        patched_dex = work / "classes-patched.dex"
        patched_jar = work / "services.jar"
        java = ["java", "-cp", str(smali_jar)]

        with ZipFile(stock) as original:
            original_dex.write_bytes(original.read("classes.dex"))
            subprocess.run(
                [*java, "com.android.tools.smali.baksmali.Main", "disassemble",
                 "--api", "30", "-j", "6", str(original_dex), "-o", str(smali)],
                check=True,
            )
            subprocess.run(
                ["git", "-c", "core.autocrlf=false", "apply", "--whitespace=error",
                 str(ROOT / "delay-ambient-wakeup.patch")],
                cwd=smali, check=True,
            )
            subprocess.run(
                [*java, "com.android.tools.smali.smali.Main", "assemble",
                 "--api", "30", "-j", "6", str(smali), "-o", str(patched_dex)],
                check=True,
            )

            payload = patched_dex.read_bytes()
            if hashlib.sha256(payload).hexdigest() != PATCHED_DEX_SHA256:
                raise SystemExit("Rebuilt DEX differs from the verified build. Use jadx 1.5.7's bundled smali tools.")
            with ZipFile(patched_jar, "w") as archive:
                for member in original.infolist():
                    content = payload if member.filename == "classes.dex" else original.read(member)
                    archive.writestr(member, content)

        with patched_jar.open("rb") as source, output.open("xb") as target:
            shutil.copyfileobj(source, target)
    print(f"{output}\nSHA-256 {hashlib.sha256(output.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stock_jar", type=Path, help="Unmodified services.jar from your own watch")
    parser.add_argument("--smali-jar", type=Path, required=True, help="jadx-1.5.7-all.jar")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build(args.stock_jar.resolve(), args.smali_jar.resolve(), args.output.resolve())
