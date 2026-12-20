"""Compile l'app Android (version sideload signée) et la publie sur le serveur NineReader.
Les tablettes appairées verront la mise à jour dans Réglages."""
import json, os, shutil, subprocess, sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
ANDROID = BASE / "android"
DATA = Path(os.environ.get("NINEREADER_DATA", BASE / "data"))
SORTIE = ANDROID / "app/build/outputs/apk/sideload/release"

env = dict(os.environ)
env.setdefault("JAVA_HOME", r"C:\Program Files\Microsoft\jdk-21.0.13.103-hotspot")
notes = " ".join(sys.argv[1:])
subprocess.run([str(ANDROID / "gradlew.bat"), ":app:assembleSideloadRelease", "--console=plain", "-q"], cwd=ANDROID, env=env, check=True)
meta = json.loads((SORTIE / "output-metadata.json").read_text(encoding="utf-8"))["elements"][0]
dest = DATA / "apk"
dest.mkdir(parents=True, exist_ok=True)
shutil.copy2(SORTIE / meta["outputFile"], dest / "ninereader.apk.tmp")
os.replace(dest / "ninereader.apk.tmp", dest / "ninereader.apk")
(dest / "version.json").write_text(json.dumps({"versionCode": meta["versionCode"], "versionName": meta["versionName"], "notes": notes}, ensure_ascii=False), encoding="utf-8")
print(f"Publié : NineReader {meta['versionName']} ({meta['versionCode']})")
