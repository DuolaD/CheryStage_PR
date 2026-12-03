"""Build the native physics baker (mmdbake) and copy it into the add-on.

Steps:
  1. ensure git submodules (saba, Bullet) are checked out
  2. apply patches in native/mmdbake/patches/ (skipped if already applied)
  3. configure + build with CMake for each requested target platform
  4. copy mmdbake-<platform>[.exe] to chery_stage/mmd_bake/bin/

Usage:
  python tools/build.py                           # build for current host platform
  python tools/build.py --target macos-arm64 macos-x64 windows-x64
  python tools/build.py --target all              # build every target supported on this host
"""

import argparse
import os
import platform
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NATIVE = os.path.join(ROOT, "native", "mmdbake")
BIN_DIR = os.path.join(ROOT, "chery_stage", "mmd_bake", "bin")

ALL_TARGETS = ("windows-x64", "windows-arm64", "macos-arm64", "macos-x64")

PATCHES = {
    "third_party/saba": "patches/saba-multithread.patch",
    "third_party/bullet3": "patches/bullet-mt-island-fix.patch",
}


def host_platform():
    sys_map = {"darwin": "macos"}
    arch_map = {"x86_64": "x64", "amd64": "x64", "aarch64": "arm64"}
    s = sys_map.get(platform.system().lower(), platform.system().lower())
    m = arch_map.get(platform.machine().lower(), platform.machine().lower())
    return f"{s}-{m}"


def binary_name(target):
    ext = ".exe" if target.startswith("windows-") else ""
    return f"mmdbake-{target}{ext}"


def run(cmd, cwd=None, check=True, quiet=False):
    print("+", " ".join(cmd))
    res = subprocess.run(cmd, cwd=cwd, capture_output=quiet, text=True)
    if check and res.returncode != 0:
        if quiet:
            print(res.stdout, res.stderr)
        sys.exit(f"command failed: {' '.join(cmd)}")
    return res


def ensure_submodules_and_patches():
    # core.longpaths: Bullet's repo has example files whose paths exceed Windows' 260-char limit
    run(["git", "-c", "core.longpaths=true", "submodule", "update", "--init", "--depth", "1"], cwd=ROOT)

    for sub, patch in PATCHES.items():
        repo = os.path.join(NATIVE, sub)
        patch_path = os.path.join(NATIVE, patch)
        already = run(["git", "apply", "--reverse", "--check", patch_path], cwd=repo, check=False, quiet=True)
        if already.returncode == 0:
            print(f"  {patch}: already applied")
            continue
        run(["git", "apply", patch_path], cwd=repo)


def _find_mingw(prefix):
    for cxx_name, strip_name in (
        (f"{prefix}-clang++", "llvm-strip"),
        (f"{prefix}-g++", f"{prefix}-strip"),
    ):
        cxx = shutil.which(cxx_name)
        if cxx:
            return cxx, shutil.which(strip_name)
    return None


def configure_and_build(target, compiler="auto"):
    build_dir = os.path.join(NATIVE, f"build-{target}")
    cmake_args = ["-S", NATIVE, "-B", build_dir, "-DCMAKE_BUILD_TYPE=Release"]
    build_args = ["--build", build_dir, "-j", str(os.cpu_count() or 4)]
    out_exe = os.path.join(build_dir, "mmdbake.exe" if target.startswith("windows-") else "mmdbake")
    strip_tool = None

    if target in ("macos-arm64", "macos-x64"):
        if sys.platform != "darwin":
            raise RuntimeError(f"{target} must be built on macOS")
        arch = "arm64" if target == "macos-arm64" else "x86_64"
        cmake_args += [
            "-G", "Ninja",
            f"-DCMAKE_OSX_ARCHITECTURES={arch}",
            "-DCMAKE_OSX_DEPLOYMENT_TARGET=11.0",
        ]
    elif target == "windows-x64":
        if sys.platform == "win32":
            if compiler == "msvc" or (compiler == "auto" and not shutil.which("g++")):
                cmake_args += ["-A", "x64"]
                build_args += ["--config", "Release"]
                out_exe = os.path.join(build_dir, "Release", "mmdbake.exe")
            else:
                cmake_args += ["-G", "Ninja"]
                strip_tool = shutil.which("strip")
        else:
            tc = _find_mingw("x86_64-w64-mingw32")
            if not tc:
                raise RuntimeError("x86_64-w64-mingw32 toolchain not found on PATH")
            cxx, strip_tool = tc
            cmake_args += [
                "-G", "Ninja",
                "-DCMAKE_SYSTEM_NAME=Windows",
                f"-DCMAKE_CXX_COMPILER={cxx}",
            ]
    elif target == "windows-arm64":
        tc = _find_mingw("aarch64-w64-mingw32")
        if sys.platform == "win32" and (compiler == "msvc" or (compiler == "auto" and not tc)):
            cmake_args += ["-A", "ARM64"]
            build_args += ["--config", "Release"]
            out_exe = os.path.join(build_dir, "Release", "mmdbake.exe")
        elif tc:
            cxx, strip_tool = tc
            cmake_args += [
                "-G", "Ninja",
                "-DCMAKE_SYSTEM_NAME=Windows",
                f"-DCMAKE_CXX_COMPILER={cxx}",
            ]
        else:
            raise RuntimeError(
                "windows-arm64 toolchain not found (install llvm-mingw with aarch64-w64-mingw32, "
                "or build on Windows with MSVC / Visual Studio ARM64)"
            )
    else:
        raise RuntimeError(f"unsupported target: {target}")

    run(["cmake", *cmake_args])
    run(["cmake", *build_args])

    os.makedirs(BIN_DIR, exist_ok=True)
    dst = os.path.join(BIN_DIR, binary_name(target))
    shutil.copy2(out_exe, dst)

    if target.startswith("macos-"):
        if shutil.which("strip"):
            run(["strip", "-x", dst])
        if shutil.which("codesign"):
            run(["codesign", "--force", "--sign", "-", dst])
        os.chmod(dst, 0o755)
    elif strip_tool:
        run([strip_tool, "--strip-unneeded", dst])

    print(f"OK -> {os.path.relpath(dst, ROOT)}")


def resolve_targets(raw_targets):
    if not raw_targets:
        return [host_platform()]
    if "all" in raw_targets:
        targets = []
        for t in ALL_TARGETS:
            if t.startswith("macos-") and sys.platform != "darwin":
                continue
            if t == "windows-x64" and sys.platform != "win32" and not _find_mingw("x86_64-w64-mingw32"):
                continue
            if t == "windows-arm64" and sys.platform != "win32" and not _find_mingw("aarch64-w64-mingw32"):
                continue
            targets.append(t)
        return targets
    return list(dict.fromkeys(raw_targets))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--target",
        nargs="+",
        help=f"Target platform(s): {', '.join(ALL_TARGETS)}, or 'all' for all buildable on this host",
    )
    ap.add_argument("--compiler", choices=("auto", "mingw", "msvc"), default="auto")
    ap.add_argument("--skip-submodules", action="store_true")
    args = ap.parse_args()

    if not args.skip_submodules:
        ensure_submodules_and_patches()

    targets = resolve_targets(args.target)
    if not targets:
        sys.exit("No buildable target platforms found on this host")

    for target in targets:
        print(f"=== Building {target} ===")
        configure_and_build(target, compiler=args.compiler)


if __name__ == "__main__":
    main()
