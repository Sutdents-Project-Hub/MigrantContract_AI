"""Build a local-only classroom app on each target OS. Run after export.mjs."""

import platform
import plistlib
import shutil
import subprocess
import sys
import sysconfig
import tempfile
from importlib import metadata
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BACKEND = ROOT / "backend"
WEB = ROOT / "build/ui"
DIST = ROOT / "dist"
NAME = "MigrantContract"
MAC = sys.platform == "darwin"
WINDOWS = sys.platform == "win32"


def notices(destination: Path) -> None:
    parts = []
    stdlib = Path(sysconfig.get_path("stdlib"))
    license_file = next(
        p
        for p in (stdlib / "LICENSE.txt", Path(sys.base_prefix) / "LICENSE.txt")
        if p.exists()
    )
    parts.append("Python\n" + license_file.read_text(encoding="utf-8"))
    packages = [
        "annotated-doc",
        "annotated-types",
        "anyio",
        "certifi",
        "click",
        "fastapi",
        "h11",
        "httpcore",
        "httpx",
        "idna",
        "opentelemetry-api",
        "pydantic",
        "pydantic-core",
        "python-dotenv",
        "starlette",
        "typing-extensions",
        "typing-inspection",
        "uvicorn",
    ]
    if WINDOWS and "colorama" in metadata.packages_distributions():
        packages.append("colorama")
    for name in packages:
        dist = metadata.distribution(name)
        for file in dist.files or []:
            if file.name.lower().startswith(("license", "copying")):
                parts.append(
                    f"{name} {dist.version}\n" + file.read_text(encoding="utf-8")
                )
    destination.write_text("\n\n".join(parts), encoding="utf-8")


def build(tmp: Path) -> None:
    arch = {"aarch64": "arm64", "arm64": "arm64", "amd64": "x64", "x86_64": "x64"}[
        platform.machine().lower()
    ]
    os_name = {"darwin": "macOS", "win32": "Windows", "linux": "Linux"}[sys.platform]
    stem = f"{NAME}-{os_name}-{arch}"
    DIST.mkdir(exist_ok=True)
    notices(tmp / "python-licenses.txt")
    args = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--noupx",
        "--name",
        NAME,
        "--specpath",
        str(tmp),
        "--workpath",
        str(tmp / "work"),
        "--distpath",
        str(tmp / "app"),
        "--add-data",
        f"{WEB}:ui",
        "--add-data",
        f"{tmp / 'python-licenses.txt'}:ui",
        "--add-data",
        f"{BACKEND / 'teaching_replays'}:teaching_replays",
        "--collect-data",
        "certifi",
        "--exclude-module",
        "pytest",
        "--exclude-module",
        "mypy",
        "--exclude-module",
        "ast_serialize",
        "--exclude-module",
        "librt",
        "--exclude-module",
        "tkinter",
        "--exclude-module",
        "IPython",
    ]
    if MAC:
        args += [
            "--onedir",
            "--windowed",
            "--icon",
            str(HERE / "mark.icns"),
            "--osx-bundle-identifier",
            "org.migrantcontract.classroom",
        ]
    else:
        args += ["--onefile"]
        if WINDOWS:
            args += ["--windowed", "--icon", str(HERE / "mark.ico")]
    subprocess.run([*args, str(BACKEND / "portable.py")], cwd=BACKEND, check=True)
    if MAC:
        image = tmp / "image"
        image.mkdir()
        bundle = image / f"{NAME}.app"
        shutil.move(tmp / "app" / bundle.name, bundle)
        info = bundle / "Contents/Info.plist"
        plist = plistlib.loads(info.read_bytes())
        plist.update(
            LSUIElement=True,
            CFBundleVersion="1.0.0",
            CFBundleShortVersionString="1.0.0",
        )
        info.write_bytes(plistlib.dumps(plist))
        exe = bundle / "Contents/MacOS" / NAME
        subprocess.run(
            ["codesign", "--force", "--deep", "--sign", "-", str(bundle)], check=True
        )
        subprocess.run(
            ["codesign", "--verify", "--deep", "--strict", str(bundle)], check=True
        )
    else:
        exe = tmp / "app" / (NAME + (".exe" if WINDOWS else ""))
    # Exercise the actual frozen binary from a directory outside the checkout.
    subprocess.run([str(exe), "--check"], cwd=tmp, check=True, timeout=120)
    if MAC:
        (image / "Applications").symlink_to("/Applications")
        result = DIST / f"{stem}.dmg"
        subprocess.run(
            [
                "hdiutil",
                "create",
                "-ov",
                "-volname",
                NAME,
                "-srcfolder",
                str(image),
                "-format",
                "UDZO",
                str(result),
            ],
            check=True,
        )
        subprocess.run(["hdiutil", "verify", str(result)], check=True)
    else:
        result = DIST / (stem + (".exe" if WINDOWS else ""))
        shutil.copy2(exe, result)
    print("Portable build passed:", result.name)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="mc-build-") as folder:
        build(Path(folder))
