#!/bin/sh
# Builds latte-gbm-wrapper.c for both kinds of Android processes: ./build-gbm-wrapper.sh DIRECTORY
# Needs gcc-multilib. The real libdl.so is in Android, here an empty one with the same name is enough.
set -e
here=$(dirname "$0"); out=${1:?directory}; tmp=$(mktemp -d); trap 'rm -r "$tmp"' EXIT
echo 'void dlopen(void) {} void dlsym(void) {}' > "$tmp/dl.c"
for bits in 32 64; do
    [ $bits = 32 ] && lib=lib || lib=lib64
    mkdir -p "$out/$lib"
    flags="-m$bits -O2 -fPIC -shared -nostdlib -ffreestanding -fno-builtin -fno-stack-protector -fcf-protection=none"
    gcc $flags -Wl,-soname,libdl.so -o "$tmp/libdl.so" "$tmp/dl.c"
    gcc $flags -Wall -s -Wl,-soname,libgbm_mesa_wrapper.so -Wl,-z,max-page-size=4096 -Wl,--hash-style=both \
        -o "$out/$lib/libgbm_mesa_wrapper.so" "$here/latte-gbm-wrapper.c" "$tmp/libdl.so"
done
