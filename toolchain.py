"""Shared Android build inputs for the Windows source builds."""
import hashlib
import io
import os
from pathlib import Path
import shutil
import subprocess
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent
GOOGLE = "https://dl.google.com/dl/android/maven2/"
CENTRAL = "https://repo.maven.apache.org/maven2/"
DEPS = ROOT / ".deps"


def run(*args):
    result = subprocess.run(list(map(str, args)), capture_output=True, text=True,
                            errors="replace", timeout=300)
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    return result.stdout


def maven_jar(group, name, version, extension="jar", checksum=None):
    base = GOOGLE if group.startswith(("androidx.", "com.google.android.")) else CENTRAL
    artifact = f"{name}-{version}.{extension}"
    url = f"{base}{group.replace('.', '/')}/{name}/{version}/{artifact}"
    target = DEPS / f"{group}.{artifact}"
    DEPS.mkdir(exist_ok=True)
    if target.exists():
        payload = target.read_bytes()
    else:
        with urllib.request.urlopen(url, timeout=30) as response:
            payload = response.read()
    if checksum and hashlib.sha256(payload).hexdigest() != checksum:
        raise RuntimeError(f"Download checksum mismatch for {url}")
    if not target.exists():
        target.write_bytes(payload)
    if extension == "jar":
        return target
    jar = target.with_name(target.stem + "-classes.jar")
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        jar.write_bytes(archive.read("classes.jar"))
    return jar


def sdk_root():
    root = os.environ.get("ANDROID_SDK_ROOT") or os.environ.get("ANDROID_HOME")
    if not root:
        raise SystemExit("Set ANDROID_SDK_ROOT to your Android SDK directory.")
    return Path(root)


def java_tool(name):
    if "JAVA_HOME" in os.environ:
        candidate = Path(os.environ["JAVA_HOME"]) / "bin" / (name + ".exe")
        if candidate.is_file():
            return candidate
    return shutil.which(name) or name


def tool_paths():
    sdk = sdk_root()
    build = Path(os.environ.get("R800_BUILD_TOOLS", sdk / "build-tools" / "35.0.0"))
    android = Path(os.environ.get("R800_ANDROID_JAR", sdk / "platforms" / "android-30" / "android.jar"))
    d8 = Path(os.environ.get("R800_D8_JAR", build / "lib" / "d8.jar"))
    signer = build / "lib" / "apksigner.jar"
    if not signer.is_file():
        signer = build / "apksigner.jar"
    for required in (android, d8, signer, build / "aapt2.exe", build / "zipalign.exe"):
        if not required.is_file():
            raise SystemExit(f"Missing Android build input: {required}")
    return build, android, d8, signer


def sign_local_apk(signer, aligned, output):
    key = aligned.parent.parent / "local-build.keystore"
    if not key.exists():
        run(java_tool("keytool"), "-genkeypair", "-keystore", key,
            "-storepass", "android", "-keypass", "android", "-alias", "local",
            "-keyalg", "RSA", "-keysize", "2048", "-validity", "10000",
            "-dname", "CN=Local SM-R800 Build")
    java = java_tool("java")
    run(java, "-jar", signer, "sign", "--ks", key, "--ks-key-alias", "local",
        "--ks-pass", "pass:android", "--key-pass", "pass:android", "--out", output, aligned)
    print(run(java, "-jar", signer, "verify", "--verbose", output).strip())
