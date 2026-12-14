#!/usr/bin/env python3
"""Merges the patched VLC .deb packages into one installable package.

Usage: scripts/make-single-deb.py DEB_DIR [OUTPUT.deb]

All packages except *-dev are merged. The result provides/conflicts/replaces
the original package names, so installing it replaces the distribution's VLC.
"""

import glob
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile

PACKAGE = "vlc-jumpskip-native"
REVISION = os.environ.get("JS_REVISION", "js1")
ABI_PROVIDE = "vlc-plugin-abi-3-0-0ft64"
EXTRA_PROVIDES = [ABI_PROVIDE, "mp3-decoder"]


def run(*args, **kwargs):
    return subprocess.run(args, check=True, text=True, capture_output=True, **kwargs)


def field(deb, name):
    result = run("dpkg-deb", "-f", deb, name)
    return result.stdout.strip()


def split_clauses(value):
    clauses, depth, current = [], 0, ""
    for char in value:
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
        if char == "," and depth == 0:
            clauses.append(current.strip())
            current = ""
        else:
            current += char
    if current.strip():
        clauses.append(current.strip())
    return [c for c in clauses if c]


def alternative_name(alternative):
    match = re.match(r"^\s*([^\s(:]+)", alternative)
    return match.group(1) if match else ""


def main():
    if len(sys.argv) < 2:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    deb_dir = os.path.abspath(sys.argv[1])
    debs = sorted(glob.glob(os.path.join(deb_dir, "*.deb")))
    if not debs:
        print(f"error: no .deb files in {deb_dir}", file=sys.stderr)
        return 1

    debs = [d for d in debs if not os.path.basename(d).startswith("vlc-jumpskip-native_")]
    included = [d for d in debs if "-dev" not in field(d, "Package")]
    if not included:
        print("error: no packages to merge", file=sys.stderr)
        return 1

    names = [field(d, "Package") for d in included]
    vlc = next((n for n in names if n == "vlc"), None)
    if not vlc:
        print("error: the 'vlc' package is missing from the merge set", file=sys.stderr)
        return 1
    vlc_version = field(next(d for d in included if field(d, "Package") == "vlc"), "Version")
    architecture = field(included[0], "Architecture")
    version = vlc_version + "+" + REVISION

    internal = set(names) | {ABI_PROVIDE}

    depends, recommends = [], []
    for clause in split_clauses(",\n".join(field(d, "Depends") for d in included)):
        alternatives = [a.strip() for a in clause.split("|")]
        if any(alternative_name(a) not in internal for a in alternatives):
            if clause not in depends:
                depends.append(clause)
    for clause in split_clauses(",\n".join(field(d, "Recommends") for d in included)):
        alternatives = [a.strip() for a in clause.split("|")]
        if any(alternative_name(a) not in internal for a in alternatives):
            if clause not in recommends:
                recommends.append(clause)

    work = tempfile.mkdtemp(prefix="vlc-jumpskip-single.")
    root = os.path.join(work, "root")
    os.makedirs(root)
    try:
        for deb in included:
            run("dpkg-deb", "-x", deb, root)

        multiarch = ""
        match = glob.glob(os.path.join(root, "usr/lib/*/vlc/plugins"))
        if match:
            multiarch = os.path.basename(os.path.dirname(os.path.dirname(match[0])))

        control_dir = os.path.join(root, "DEBIAN")
        os.makedirs(control_dir)

        installed_size = 0
        for base, _dirs, files in os.walk(root):
            if os.path.abspath(base) == os.path.abspath(control_dir):
                continue
            for name in files:
                installed_size += os.lstat(os.path.join(base, name)).st_size
        installed_size = (installed_size + 1023) // 1024

        provided = [f"{name} (= {vlc_version})" for name in names] + EXTRA_PROVIDES
        control = [
            f"Package: {PACKAGE}",
            f"Version: {version}",
            f"Architecture: {architecture}",
            "Maintainer: Noreat <125321815+Noreat@users.noreply.github.com>",
            f"Installed-Size: {installed_size}",
            "Section: video",
            "Priority: optional",
            f"Depends: {', '.join(depends)}",
        ]
        if recommends:
            control.append(f"Recommends: {', '.join(recommends)}")
        control += [
            f"Provides: {', '.join(provided)}",
            f"Conflicts: {', '.join(names)}",
            f"Replaces: {', '.join(names)}",
            "Homepage: https://github.com/Noreat/vlc-jumpskip-native",
            "Description: VLC with native JumpSkip intro/outro segment support",
            " VLC 3.0.20 with the native JumpSkip integration: colored intro,",
            " recap, outro, preview and post-credits segments on the seek bar,",
            " skip and auto-skip via the seek bar context menu, and segment",
            " reporting, all in-process.",
            " .",
            " This package bundles the patched VLC binaries, libraries and plugins",
            " and replaces the distribution's vlc, vlc-bin, vlc-data, vlc-plugin-*,",
            " libvlc5 and libvlccore9 packages.",
        ]
        with open(os.path.join(control_dir, "control"), "w", encoding="utf-8") as handle:
            handle.write("\n".join(control) + "\n")

        plugins = f"/usr/lib/{multiarch}/vlc/plugins" if multiarch else "/usr/lib/vlc/plugins"
        cache_gen = f"/usr/lib/{multiarch}/vlc/vlc-cache-gen" if multiarch else "/usr/lib/vlc/vlc-cache-gen"

        postinst = f"""#!/bin/sh
set -e

if [ "$1" = configure ]; then
    if command -v ldconfig >/dev/null 2>&1; then ldconfig; fi
    if test -d '{plugins}'; then
        if find '{plugins}' -name '*.so' -type f -print -quit | grep -q .; then
            '{cache_gen}' '{plugins}' >/dev/null 2>&1 || \\
                echo "vlc-jumpskip-native: warning: regenerating the VLC plugin cache failed" >&2
        else
            rm -f '{plugins}/plugins.dat'
        fi
    fi
    if command -v update-desktop-database >/dev/null 2>&1; then update-desktop-database -q || true; fi
    if command -v gtk-update-icon-cache >/dev/null 2>&1; then
        gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor 2>/dev/null || true
    fi
    if command -v update-mime-database >/dev/null 2>&1; then update-mime-database /usr/share/mime || true; fi
fi
exit 0
"""
        prerm = f"""#!/bin/sh
set -e
if [ "$1" = remove ]; then
    rm -f '{plugins}/plugins.dat'
fi
exit 0
"""
        triggers = "activate-noawait ldconfig\n"
        for name, text in (("postinst", postinst), ("prerm", prerm), ("triggers", triggers)):
            path = os.path.join(control_dir, name)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(text)
            os.chmod(path, 0o755 if name != "triggers" else 0o644)

        sums = []
        for base, _dirs, files in os.walk(root):
            if os.path.abspath(base) == os.path.abspath(control_dir):
                continue
            for name in sorted(files):
                path = os.path.join(base, name)
                if os.path.islink(path):
                    continue
                relative = os.path.relpath(path, root)
                digest = hashlib.md5(open(path, "rb").read()).hexdigest()
                sums.append(f"{digest}  {relative}")
        with open(os.path.join(control_dir, "md5sums"), "w", encoding="utf-8") as handle:
            handle.write("\n".join(sums) + "\n")

        output = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else os.path.join(
            deb_dir, f"{PACKAGE}_{version}_{architecture}.deb")
        run("dpkg-deb", "--root-owner-group", "--build", root, output)
        print(output)
        print(f"{len(included)} packages merged, {installed_size} KiB installed")
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
