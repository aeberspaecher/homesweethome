#!/bin/sh
# Compile the kernel of the moisture calculation to WebAssembly (needs clang and wasm-ld, on Debian: clang lld).
# Run after every change of hygrothermal.c and commit the .wasm and the hash of the source.
set -e
cd "$(dirname "$0")/../homesweethome/kernel"
clang --target=wasm32 -O3 -ffreestanding -fno-builtin -nostdlib -Wall \
    -Wl,--no-entry -Wl,--strip-all -Wl,-z,stack-size=524288 -o hygrothermal.wasm hygrothermal.c
sha256sum hygrothermal.c | cut -d" " -f1 > hygrothermal.sha256
ls -l hygrothermal.wasm
