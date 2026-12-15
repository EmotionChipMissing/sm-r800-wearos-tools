"""Build the small Wear OS switch on Windows. The installer uses a signed APK."""
import os
from pathlib import Path
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from toolchain import java_tool, maven_jar, run, sign_local_apk, tool_paths


def main():
    bt, api, dex, signer = tool_paths()
    java = java_tool("java")
    ecj = maven_jar("org.eclipse.jdt", "ecj", "3.33.0", "jar",
                   "f7686c4960cf70c2ebc5c500a73a8cfc04541b730c18f1c5c21329889b137f45")
    source = HERE / "app"
    out = HERE / "build"
    out.mkdir(exist_ok=True)
    package = out / "SM-R800-SICD-Control.apk"
    with tempfile.TemporaryDirectory(prefix="compile-", dir=out) as work:
        w = Path(work)
        classes = w / "classes"
        classes.mkdir()
        run(bt / "aapt2.exe", "compile", "--dir", source / "res", "-o", w / "res.zip")
        run(bt / "aapt2.exe", "link", "--manifest", source / "AndroidManifest.xml",
            "-I", api, "-o", w / "app.apk", w / "res.zip")
        run(java, "-jar", ecj, "-encoding", "UTF-8", "-source", "1.8", "-target", "1.8",
            "-nowarn", "-bootclasspath", api, "-d", classes, source / "MainActivity.java")
        run(java, "-cp", dex, "com.android.tools.r8.D8", "--lib", api, "--min-api", "26",
            "--output", w, *sorted(classes.rglob("*.class")))
        with zipfile.ZipFile(w / "app.apk", "a") as z:
            z.write(w / "classes.dex", "classes.dex")
        aligned = w / "aligned.apk"
        run(bt / "zipalign.exe", "-f", "4", w / "app.apk", aligned)
        if "SICD_KEYSTORE" in os.environ:
            run(java, "-jar", signer, "sign", "--ks", os.environ["SICD_KEYSTORE"],
                "--ks-key-alias", "sicd", "--ks-pass", "env:SICD_STORE_PASSWORD",
                "--key-pass", "env:SICD_STORE_PASSWORD", "--out", package, aligned)
        else:
            sign_local_apk(signer, aligned, package)
        print(run(java, "-jar", signer, "verify", "--verbose", "--print-certs", package))
        permissions = run(bt / "aapt2.exe", "dump", "permissions", package)
        if "uses-permission" in permissions:
            raise ValueError(permissions)
        print(permissions)


if __name__ == "__main__":
    main()
