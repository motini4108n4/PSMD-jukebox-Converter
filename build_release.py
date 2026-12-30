"""Build the Windows application using an existing runtime directory."""
from pathlib import Path
import argparse, os, shutil, subprocess, sys, hashlib, json

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--runtime-root",type=Path,required=True)
    ap.add_argument("--destination",type=Path,required=True)
    ap.add_argument("--build-root",type=Path,required=True)
    a=ap.parse_args()
    source=Path(__file__).resolve().parent
    runtime=a.runtime_root.resolve(); dest=a.destination.resolve(); build=a.build_root.resolve()
    if dest.exists() or build.exists():raise SystemExit("Destination and build root must be new")
    for file in ("tools/ffmpeg/bin/ffmpeg.exe","tools/ffmpeg/bin/ffprobe.exe",
                 "tools/ffmpeg/bin/libmp3lame-0.dll"):
        if not (runtime/file).is_file():raise SystemExit("Missing runtime: "+file)
    locked = json.loads((source/"audio-runtime.lock.json").read_text(encoding="utf8"))
    for name,digest in locked.items():
        if hashlib.sha256((runtime/"tools/ffmpeg/bin"/name).read_bytes()).hexdigest()!=digest:
            raise SystemExit("Audio runtime hash mismatch: "+name)
    build.mkdir(parents=True)
    env=os.environ.copy()
    env.update(PYINSTALLER_CONFIG_DIR=str(build/"cache"),PYTHONDONTWRITEBYTECODE="1")
    for name,mode,entry in (("PSMD-jukebox_Converter",["--onedir","--windowed"],source/"src/psmd_ost_tool.py"),
                            ("psmd_pipeline",["--onefile","--console"],source/"tools/psmd_pipeline.py")):
        subprocess.run([sys.executable,"-B","-m","PyInstaller","--noconfirm","--clean",*mode,
            *(["--icon",str(source/"artwork/jukebox_icon.ico")] if name=="PSMD-jukebox_Converter" else []),
            "--name",name,"--paths",str(source/"src"),"--distpath",str(build/"dist"),
            "--workpath",str(build/(name+"-work")),"--specpath",str(build),str(entry)],env=env,check=True)
    shutil.copytree(build/"dist/PSMD-jukebox_Converter",dest)
    for folder in ("data","locales","config","licenses","artwork"):
        shutil.copytree(source/folder,dest/folder)
    (dest/"tools").mkdir()
    shutil.copy2(build/"dist/psmd_pipeline.exe",dest/"tools/psmd_pipeline.exe")
    dll=source/"native/pmd_audio_core.dll"
    if hashlib.sha256(dll.read_bytes()).hexdigest()!="9281b3562b6edf2448fe8296da28def9b47a5acce3492d29df0686912c6cd900":raise SystemExit("Native core hash mismatch")
    shutil.copy2(dll,dest/"tools/pmd_audio_core.dll")
    for doc in ("NATIVE_CORE_LICENSE.txt","vgmstream-COPYING.txt"):
        shutil.copy2(source/"native"/doc,dest/"licenses"/doc)
    for folder in ("ffmpeg",):
        shutil.copytree(runtime/"tools"/folder,dest/"tools"/folder)
    for name in ("README.md","README_ja.md","README_en.md","LICENSE_GPL-3.0.txt","THIRD_PARTY.md","BUILD_AND_REPRODUCE.md","RUNTIME_HASHES.json","audio-runtime.lock.json","source-audio-runtime.lock.json","NATIVE_CORE_BUILD.md","VALIDATION.md","CHANGELOG.md"):
        shutil.copy2(source/name,dest/name)
if __name__=="__main__":main()
