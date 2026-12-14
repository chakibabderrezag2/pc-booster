"""Build dist/PCBooster.exe with PyInstaller (used locally and by GitHub Actions).

    python build.py [--work DIR] [--dist DIR]
"""
import argparse
import importlib.util
import subprocess  # nosec B404 - runs PyInstaller with a fixed argument list
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from pcbooster import __version__  # noqa: E402

VERSION_INFO = """VSVersionInfo(
  ffi=FixedFileInfo(filevers=({t}), prodvers=({t}), mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', 'chakibabderrezag2'),
      StringStruct('FileDescription', 'PC Booster'),
      StringStruct('FileVersion', '{v}'),
      StringStruct('InternalName', 'PCBooster'),
      StringStruct('LegalCopyright', 'MIT License'),
      StringStruct('OriginalFilename', 'PCBooster.exe'),
      StringStruct('ProductName', 'PC Booster'),
      StringStruct('ProductVersion', '{v}')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default=str(ROOT / "build"))
    ap.add_argument("--dist", default=str(ROOT / "dist"))
    a = ap.parse_args()
    work = Path(a.work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    parts = [int(x) for x in __version__.split(".")] + [0] * 4
    vfile = work / "version_info.txt"
    vfile.write_text(VERSION_INFO.format(t=", ".join(map(str, parts[:4])), v=__version__), encoding="utf-8")
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--windowed", "--noupx",
           "--name", "PCBooster", "--icon", str(ROOT / "assets" / "pcbooster.ico"),
           "--version-file", str(vfile),
           "--add-data", f"{ROOT / 'pcbooster' / 'data'};pcbooster/data",
           *(["--collect-submodules", "winrt"] if importlib.util.find_spec("winrt") else []),
           "--workpath", str(work), "--distpath", str(Path(a.dist).resolve()), "--specpath", str(work), str(ROOT / "run.py")]
    print("PC Booster", __version__)
    sys.exit(subprocess.call(cmd))  # nosec B603 - no user input, no shell


if __name__ == "__main__":
    main()
