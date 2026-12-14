"""Build the finite AOD light-sensor trial for app_process."""

import os
from pathlib import Path
import sys
import tempfile


ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from toolchain import java_tool, run, sdk_root


def build():
    sdk = sdk_root()
    android = Path(os.environ.get("R800_ANDROID_JAR", sdk / "platforms" / "android-30" / "android.jar"))
    build_tools = Path(os.environ.get("R800_BUILD_TOOLS", sdk / "build-tools" / "35.0.0"))
    d8 = Path(os.environ.get("R800_D8_JAR", build_tools / "lib" / "d8.jar"))
    for required in (android, d8):
        if not required.is_file():
            raise SystemExit(f"Missing Android build input: {required}")

    output = ROOT / "build" / "adaptive-aod.jar"
    output.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="r800-adaptive-aod-") as directory:
        work = Path(directory)
        classes = work / "classes"
        classes.mkdir()
        compiled = work / "adaptive-aod.zip"
        run(java_tool("javac"), "--release", "8", "-classpath", android, "-d", classes,
            ROOT / "AdaptiveAod.java")
        run(java_tool("java"), "-cp", d8, "com.android.tools.r8.D8", "--min-api", "30",
            "--lib", android, "--output", compiled, *sorted(classes.rglob("*.class")))
        output.write_bytes(compiled.read_bytes())
    print(output)


if __name__ == "__main__":
    build()
