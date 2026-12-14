#!/bin/sh
# SPDX-License-Identifier: MIT
# Usage: make-initramfs.sh ARM64-ALPINE-ROOT MODULE-DIR OUTPUT.gz [--fedora-subdir UUID ROOT-ID]
set -eu
case $# in
    3) fedora=no ;;
    6) [ "$4" = --fedora-subdir ] || exit 2
       printf '%s\n' "$5" | LC_ALL=C grep -Exq '[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}' || exit 2
       case $5 in *[!a-f0-9-]*) exit 2 ;; esac
       case $6 in ''|[-_]*|*[!A-Za-z0-9_-]*) exit 2 ;; esac
       [ "${#6}" -le 128 ] || exit 2
       fedora=yes ;;
    *) echo 'expected ROOT MODULES OUTPUT [--fedora-subdir UUID ROOT-ID]' >&2; exit 2 ;;
esac
src=$(realpath "$1")
mods=$(realpath "$2")
out=$(realpath -m "$3")
test ! -e "$out"
release=$(basename "$mods")
printf '%s\n' "$release" | grep -Eq '^7\.3\.[0-9]+$'
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
mkdir -p "$stage"/bin "$stage/lib/modules/$release" "$stage"/dev "$stage"/proc "$stage"/sys "$stage"/sysroot
if [ "$fedora" = yes ]; then
    mkdir -p "$stage/run" "$stage/usr/lib/cmi-storage"
    sed -e "s/@ROOT_UUID@/$5/g" -e "s/@ROOT_ID@/$6/g" -e "s/@KREL@/$release/g" \
        "$(dirname "$0")/fedora-init.in" > "$stage/init"
    chmod 755 "$stage/init"
else
    install -m755 "$(dirname "$0")/init" "$stage/init"
fi
install -m755 "$src/usr/bin/busybox" "$stage/bin/busybox"
install -m755 "$src/lib/ld-musl-aarch64.so.1" "$stage/lib/"
readelf -h "$stage/bin/busybox" | grep -q AArch64
for m in phy-qcom-qmp-ufs ufs-qcom; do
    rel=$(grep -E "^[^:]+/${m}\\.ko:$" "$mods/modules.dep" | cut -d: -f1)
    test -f "$mods/$rel"
    vermagic=$(modinfo -F vermagic "$mods/$rel")
    test "${vermagic%% *}" = "$release"
    if [ "$fedora" = yes ]; then
        install -m644 "$mods/$rel" "$stage/usr/lib/cmi-storage/$m.ko"
        continue
    fi
    install -Dm644 "$mods/$rel" "$stage/lib/modules/$release/$rel"
    printf '%s:\n' "$rel" >> "$stage/lib/modules/$release/modules.dep"
done
archive=$(mktemp)
trap 'rm -rf "$stage"; rm -f "$archive"' EXIT
(cd "$stage" && find . | LC_ALL=C sort | cpio --quiet -o -H newc --owner=0:0) > "$archive"
packed=$(mktemp "$(dirname "$out")/.initramfs.XXXXXXXX")
trap 'rm -rf "$stage"; rm -f "$archive" "$packed"' EXIT
gzip -nc "$archive" > "$packed"
ln -T "$packed" "$out"
