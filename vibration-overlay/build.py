"""Build a vibration RRO from resources extracted from your own watch."""
import argparse
import hashlib
from pathlib import Path
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from toolchain import run, sign_local_apk, tool_paths

NAMESPACE = "http://schemas.android.com/apk/res/android"
SETTING = "pref_silenceWhenNotWorn"
SETTINGS_SHA256 = "e1dbc2967ad3a874a3d075073ef2ab161eaf5ed7143f0f72cc6f9cd977560ba4"
SETTINGS_PACKAGE = "com.google.android.apps.wearable.settings"


def patched_xml(source, destination):
    ET.register_namespace("android", NAMESPACE)
    tree = ET.parse(source)
    screen = tree.getroot()
    if screen.tag != "PreferenceScreen":
        raise SystemExit("Expected a PreferenceScreen resource.")
    keys = {item.get(f"{{{NAMESPACE}}}key") for item in screen.iter()}
    if SETTING in keys or "pref_vibrateForRotaryInput" not in keys:
        raise SystemExit("Expected the v1.0 legacy vibration resource with the switch missing.")
    element = ET.SubElement(screen, "SwitchPreference")
    attributes = {
        "key": SETTING,
        "title": f"@*{SETTINGS_PACKAGE}:string/{SETTING}",
        "summary": f"@*{SETTINGS_PACKAGE}:string/{SETTING}_description",
        "persistent": "false",
    }
    for key, value in attributes.items():
        element.set(f"{{{NAMESPACE}}}{key}", value)
    ET.indent(tree, space="    ")
    tree.write(destination, encoding="utf-8", xml_declaration=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--legacy-xml", type=Path, required=True)
    parser.add_argument("--framework-apk", type=Path, required=True)
    parser.add_argument("--settings-apk", type=Path, required=True)
    args = parser.parse_args()
    if hashlib.sha256(args.settings_apk.read_bytes()).hexdigest() != SETTINGS_SHA256:
        raise SystemExit("Settings APK does not match the tested v1.0 target.")
    build, _, _, signer = tool_paths()
    out = ROOT / "build"
    out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="compile-", dir=out) as directory:
        stage = Path(directory)
        xml = stage / "res" / "xml"
        xml.mkdir(parents=True)
        patched_xml(args.legacy_xml, xml / "prefs_vibration_legacy.xml")
        run(build / "aapt2.exe", "compile", "--dir", stage / "res", "-o", stage / "res.zip")
        run(build / "aapt2.exe", "link", "--manifest", ROOT / "AndroidManifest.xml",
            "-I", args.framework_apk, "-I", args.settings_apk, "--package-id", "0x7e",
            "--allow-reserved-package-id", "--no-auto-version", "--no-resource-deduping",
            "--no-resource-removal", "-o", stage / "unsigned.apk", stage / "res.zip")
        run(build / "zipalign.exe", "-f", "4", stage / "unsigned.apk", stage / "aligned.apk")
        result = out / "R800VibrationFix.apk"
        sign_local_apk(signer, stage / "aligned.apk", result)
        print(result)


if __name__ == "__main__":
    main()
