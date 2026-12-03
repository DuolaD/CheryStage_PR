"""Package the add-on into installable Blender extension zip(s) under dist/.

Run tools/build.py first so binaries exist in chery_stage/mmd_bake/bin/.
Usage:
  python tools/pack.py                     # single multi-platform zip: dist/CheryStage_v<version>.zip
  python tools/pack.py --split-platforms   # one zip per available platform: dist/CheryStage_v<version>-<platform>.zip
"""

import argparse
import os
import re
import sys
import tomllib
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "chery_stage")
BIN_REL_DIR = os.path.join("mmd_bake", "bin")
SKIP_DIRS = {"__pycache__", "icons_cache"}


def load_manifest():
    text = open(os.path.join(SRC, "blender_manifest.toml"), encoding="utf-8").read()
    data = tomllib.loads(text)
    return text, data["version"], list(data.get("platforms", []))


def available_binaries():
    bin_dir = os.path.join(SRC, BIN_REL_DIR)
    found = {}
    for fname in sorted(os.listdir(bin_dir)):
        if fname == ".gitkeep" or fname.startswith("."):
            continue
        if fname.startswith("mmdbake-"):
            plat = fname[len("mmdbake-"):]
            if plat.endswith(".exe"):
                plat = plat[:-4]
            found[plat] = fname
    return found


def rewrite_manifest_platforms(manifest_text, platforms):
    formatted = ", ".join(f'"{p}"' for p in platforms)
    return re.sub(
        r'^platforms\s*=\s*\[[^\]]*\]',
        f"platforms = [{formatted}]",
        manifest_text,
        count=1,
        flags=re.M,
    )


def write_zip(out_path, manifest_override=None, only_binaries=None):
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    count = 0
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as z:
        for r, dirs, files in os.walk(SRC):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
            rel_dir = os.path.relpath(r, SRC)
            for f in sorted(files):
                if f.endswith(".pyc") or f.startswith("."):
                    continue
                rel_path = f if rel_dir == "." else os.path.join(rel_dir, f)
                arcname = rel_path.replace(os.sep, "/")

                if rel_dir == BIN_REL_DIR and only_binaries is not None and f not in only_binaries:
                    continue

                if rel_path == "blender_manifest.toml" and manifest_override is not None:
                    zi = zipfile.ZipInfo(arcname)
                    zi.external_attr = 0o100644 << 16
                    z.writestr(zi, manifest_override.encode("utf-8"))
                    count += 1
                    continue

                p = os.path.join(r, f)
                zi = zipfile.ZipInfo.from_file(p, arcname)
                if rel_dir == BIN_REL_DIR and not f.endswith(".exe"):
                    zi.create_system = 3  # Unix: preserve executable bit across platforms
                    zi.external_attr = 0o100755 << 16
                with open(p, "rb") as fh:
                    z.writestr(zi, fh.read(), compress_type=zipfile.ZIP_DEFLATED)
                count += 1
    print(f"OK -> {os.path.relpath(out_path, ROOT)} ({count} files)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split-platforms", action="store_true",
                    help="Build one zip per built platform instead of one combined zip")
    ap.add_argument("--platforms", nargs="+",
                    help="Explicit list of platforms to package (default: all declared/available)")
    ap.add_argument("--strict", action="store_true",
                    help="Fail if any declared platform binary is missing")
    args = ap.parse_args()

    manifest_text, version, declared = load_manifest()
    avail = available_binaries()
    if not avail:
        sys.exit("No binaries found in chery_stage/mmd_bake/bin/: run `python tools/build.py` first")

    targets = args.platforms or declared or list(avail.keys())
    missing = [p for p in targets if p not in avail]
    if missing:
        msg = f"Missing binaries for declared platform(s): {', '.join(missing)}"
        if args.strict:
            sys.exit(msg)
        print(f"WARNING: {msg}", file=sys.stderr)

    present = [p for p in targets if p in avail]
    if not present:
        sys.exit("None of the requested platform binaries are present")

    dist_dir = os.path.join(ROOT, "dist")
    if args.split_platforms:
        for plat in present:
            out = os.path.join(dist_dir, f"CheryStage_v{version}-{plat}.zip")
            override = rewrite_manifest_platforms(manifest_text, [plat])
            write_zip(out, manifest_override=override, only_binaries={avail[plat]})
    else:
        out = os.path.join(dist_dir, f"CheryStage_v{version}.zip")
        override = rewrite_manifest_platforms(manifest_text, present) if args.platforms else None
        only_bins = {avail[p] for p in present} if args.platforms else None
        write_zip(out, manifest_override=override, only_binaries=only_bins)


if __name__ == "__main__":
    main()
