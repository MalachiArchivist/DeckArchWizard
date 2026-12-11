"""Build and smoke-test the portable Windows x64 release."""
import hashlib
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from importlib.metadata import distribution
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
DIST = ROOT / "dist"
BUNDLE = DIST / "DeckArchWizard"
QT_URL = "https://download.qt.io/archive/qt/6.8/6.8.3/submodules/"
PYSIDE_URL = "https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.8.3-src/"
SOURCES = {
    "pyside-setup-everywhere-src-6.8.3.tar.xz":
        "d2c896f7f1a6a7ea4c9f98cfe317272fd139703ddf612b86999f09e48aeef0e6",
    "qtbase-everywhere-src-6.8.3.tar.xz":
        "56001b905601bb9023d399f3ba780d7fa940f3e4861e496a7c490331f49e0b80",
    "qtimageformats-everywhere-src-6.8.3.tar.xz":
        "049bfb99845e4801672aca07c3c4fc4c140f932a3a33faa899419579e33ef1c8",
    "qtsvg-everywhere-src-6.8.3.tar.xz":
        "35eb516460f00f264eb504baa253432384351cf23fb9980a5857190e8deef438",
    "qttranslations-everywhere-src-6.8.3.tar.xz":
        "c3c61d79c3d8fe316a20b3617c64673ce5b5519b2e45535f49bee313152fa531",
}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def source_archive(name, expected):
    cache = BUILD / "third-party-sources"
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / name
    if path.is_file() and digest(path) == expected:
        return path
    base_url = PYSIDE_URL if name.startswith("pyside-") else QT_URL
    with tempfile.NamedTemporaryFile(dir=cache, delete=False) as stream:
        temporary = Path(stream.name)
    try:
        with urllib.request.urlopen(base_url + name, timeout=60) as response, temporary.open("wb") as output:
            shutil.copyfileobj(response, output)
        if digest(temporary) != expected:
            raise ValueError(f"Source archive checksum mismatch: {name}")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    return path


def bundle_notices(archives):
    notices = BUNDLE / "Third-party"
    sources = notices / "Source archives"
    sources.mkdir(parents=True, exist_ok=True)
    for archive in archives:
        shutil.copy2(archive, sources)
    qtbase = next(path for path in archives if path.name.startswith("qtbase-"))
    with tarfile.open(qtbase, "r:xz") as archive:
        for license_name in ("LGPL-3.0-only.txt", "GPL-3.0-only.txt"):
            member = f"qtbase-everywhere-src-6.8.3/LICENSES/{license_name}"
            with archive.extractfile(member) as stream:
                (notices / license_name).write_bytes(stream.read())
    shutil.copy2(Path(sys.base_prefix) / "LICENSE.txt", notices / "Python LICENSE.txt")
    for package, filename in (("Pillow", "LICENSE"), ("PyInstaller", "COPYING.txt")):
        metadata = distribution(package)
        path = next(file for file in metadata.files if file.name == filename and "licenses" in file.parts)
        shutil.copy2(metadata.locate_file(path), notices / f"{package} {filename}")
    (notices / "NOTICE.txt").write_text(
        "DeckArchWizard includes Qt 6.8.3, PySide6 Essentials 6.8.3 and\n"
        "Shiboken 6.8.3 from The Qt Company and contributors under LGPL v3.\n"
        "The matching source archives and license texts are included here.\n"
        "The runtime DLLs can be replaced with compatible modified builds.\n"
        "You may reverse engineer the application to debug those modifications.\n\n"
        "Python, Pillow and the PyInstaller bootloader are distributed under\n"
        "the terms in their accompanying license files.\n",
        encoding="utf-8",
    )


def smoke_test(executable):
    with tempfile.TemporaryDirectory(prefix="DeckArchWizard verification ") as directory:
        folder = Path(directory)
        env = dict(os.environ)
        windows = Path(os.environ["SystemRoot"])
        env["PATH"] = os.pathsep.join((str(windows / "System32"), str(windows)))
        for key in ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV", "QT_PLUGIN_PATH", "QT_QPA_PLATFORM"):
            env.pop(key, None)
        startup = subprocess.STARTUPINFO()
        startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startup.wShowWindow = subprocess.SW_HIDE
        result = subprocess.run([str(executable), "--smoke-test", str(folder)],
                                cwd=folder, env=env, startupinfo=startup, timeout=30)
        if result.returncode or not (folder / "passed.txt").is_file():
            error = folder / "error.txt"
            detail = error.read_text(encoding="utf-8") if error.exists() else str(result.returncode)
            raise RuntimeError(f"Bundled executable smoke test failed: {detail}")


def build():
    if sys.platform != "win32" or platform.machine().upper() != "AMD64":
        raise SystemExit("Build the portable release on Windows x64.")
    if sys.version_info[:2] != (3, 12):
        raise SystemExit("Use Python 3.12 to build this release.")
    for name in ("PySide6-Essentials", "shiboken6"):
        if distribution(name).version != "6.8.3":
            raise SystemExit(f"Install {name} 6.8.3 to match the bundled source archives.")
    archives = [source_archive(name, checksum) for name, checksum in SOURCES.items()]
    subprocess.run([sys.executable, "-B", "-m", "PyInstaller", "--noconfirm", "--onedir",
                    "--windowed", "--noupx", "--name", BUNDLE.name, "--specpath", str(BUILD),
                    "--icon", str(ROOT / "deckarchwizard" / "deck.ico"),
                    "--add-data", f'{ROOT / "deckarchwizard" / "deck.ico"}:deckarchwizard',
                    "--workpath", str(BUILD / "pyinstaller"), "--distpath", str(DIST),
                    "--paths", str(ROOT), str(ROOT / "packaging" / "windows_entry.py")],
                   cwd=ROOT, check=True)
    # The QWidget editor uses the raster paint engine.
    (BUNDLE / "_internal" / "PySide6" / "opengl32sw.dll").unlink(missing_ok=True)
    shutil.copy2(ROOT / "packaging" / "QUICK START.txt", BUNDLE)
    bundle_notices(archives)
    release = DIST / "DeckArchWizard-Windows-x64.zip"
    with tempfile.NamedTemporaryFile(dir=DIST, delete=False) as stream:
        temporary = Path(stream.name)
    try:
        with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED, compresslevel=5) as archive:
            for file in sorted(BUNDLE.rglob("*")):
                if file.is_file():
                    archive.write(file, file.relative_to(DIST))
        with tempfile.TemporaryDirectory(prefix="DeckArchWizard extracted ") as directory:
            with zipfile.ZipFile(temporary) as archive:
                archive.extractall(directory)
            smoke_test(Path(directory) / BUNDLE.name / "DeckArchWizard.exe")
        temporary.replace(release)
    finally:
        temporary.unlink(missing_ok=True)
    print(f"Verified portable release: {release}")


if __name__ == "__main__":
    build()
