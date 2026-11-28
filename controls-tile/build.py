"""Build and locally sign the Controls Tile APK on Windows."""
from pathlib import Path
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from toolchain import java_tool, maven_jar, run, sign_local_apk, tool_paths

DEPENDENCIES = [
    ("androidx.wear.tiles", "tiles", "1.1.0", "aar",
     "d869b13f1b1cdccc1bb302fa965fbe7e4a609d018b7e4d08d75bdf490b440d6b"),
    ("androidx.wear.tiles", "tiles-proto", "1.1.0", "jar",
     "c4d24e70cb6e9c93ae6c54fb0ce038273ea4d6f8ee690a8fe2a5bf25908c52d0"),
    ("androidx.annotation", "annotation", "1.2.0", "jar",
     "9029262bddce116e6d02be499e4afdba21f24c239087b76b3b57d7e98b490a36"),
    ("androidx.annotation", "annotation-experimental", "1.2.0", "aar",
     "a4aead7df0f3da937960a7fd95774a53d7aa5f4e9874063a0c73a95ca293897f"),
    ("com.google.guava", "listenablefuture", "1.0", "jar",
     "e4ad7607e5c0477c6f890ef26a49cb8d1bb4dffb650bab4502afee64644e3069"),
]


def main():
    build, android, d8, signer = tool_paths()
    java = java_tool("java")
    jars = [maven_jar(*dependency) for dependency in DEPENDENCIES]
    compiler = maven_jar("org.eclipse.jdt", "ecj", "3.33.0", "jar",
                         "f7686c4960cf70c2ebc5c500a73a8cfc04541b730c18f1c5c21329889b137f45")
    out = ROOT / "build"
    out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="compile-", dir=out) as directory:
        stage = Path(directory)
        for name in ("gen", "classes", "dex"):
            (stage / name).mkdir()
        run(build / "aapt2.exe", "compile", "--dir", ROOT / "res", "-o", stage / "res.zip")
        run(build / "aapt2.exe", "link", "--manifest", ROOT / "AndroidManifest.xml",
            "-I", android, "--java", stage / "gen", "-o", stage / "resources.apk", stage / "res.zip")
        sources = sorted((ROOT / "src").rglob("*.java")) + sorted((stage / "gen").rglob("*.java"))
        run(java, "-jar", compiler, "-encoding", "UTF-8", "-source", "1.8", "-target", "1.8",
            "-bootclasspath", android, "-classpath", ";".join(map(str, jars)),
            "-d", stage / "classes", *sources)
        run(java, "-cp", d8, "com.android.tools.r8.D8", "--lib", android, "--min-api", "26",
            "--output", stage / "dex", *sorted((stage / "classes").rglob("*.class")), *jars)
        with zipfile.ZipFile(stage / "resources.apk") as resources, zipfile.ZipFile(stage / "unsigned.apk", "w") as apk:
            for entry in resources.infolist():
                apk.writestr(entry, resources.read(entry.filename))
            for part in sorted((stage / "dex").glob("*.dex")):
                apk.write(part, part.name)
        run(build / "zipalign.exe", "-f", "4", stage / "unsigned.apk", stage / "aligned.apk")
        result = out / "WatchControls.apk"
        sign_local_apk(signer, stage / "aligned.apk", result)
        print(result)


if __name__ == "__main__":
    main()
