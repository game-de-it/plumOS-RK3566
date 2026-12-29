#!/bin/bash
# Rebuild the selected unpatched libretro cores when repacking a previous SYSTEM.
set -euo pipefail
upstream=${1:?Bubble git repository}
out=${2:?new output directory}
recipe=$(cd "$(dirname "$0")" && pwd)
mkdir "$out"
out=$(cd "$out" && pwd)
git -C "$upstream" show ec81d42c0c2c39e7a32973bfe4df9b3027512a5d:docker/plumos-bubble-core-tools/libretro-core-recipes.tsv >"$out/recipes"
python3 "$recipe/core-updates.py" subset "$out/recipes"
docker run --rm -i --platform linux/arm64 -v "$out:/out" plumos-rk3566-bubble-tools:ec81d42 bash -s <<'BUILD'
set -euo pipefail
mkdir /out/cores /out/licenses
cd /tmp
while IFS='|' read -r id class repo ref subdir makefile opts binary license_file; do
    git init -q "$id"
    git -C "$id" remote add origin "$repo"
    git -C "$id" fetch --depth=1 origin "$ref"
    git -C "$id" checkout -q --detach FETCH_HEAD
    test "$(git -C "$id" rev-parse HEAD)" = "$ref"
    if [ -f "$id/.gitmodules" ]; then
        git -C "$id" submodule update --init --recursive --depth=1
    fi
    read -r -a flags <<<"$opts"
    if [[ $makefile == CMakeLists.txt ]]; then
        # Same recipe syntax and Release profile as the full core build.
        cmake_args=()
        target=()
        for flag in "${flags[@]}"; do
            case "$flag" in
                target=*) target=(--target "${flag#target=}") ;;
                *) cmake_args+=("$flag") ;;
            esac
        done
        cmake -S "$id/$subdir" -B "$id/build-libretro" -DCMAKE_BUILD_TYPE=Release "${cmake_args[@]}"
        cmake --build "$id/build-libretro" --parallel 4 "${target[@]}"
        source_binary="$id/build-libretro/$binary"
    else
        make -C "$id/$subdir" -j4 -f "$makefile" "${flags[@]}" GIT_VERSION="-${ref:0:7}"
        # The full build also normalizes the upstream Amped filename.
        output_name=$binary
        if [[ $id == km_mame2003_xtreme ]]; then
            output_name=km_mame2003_xtreme_amped_libretro.so
        fi
        source_binary="$id/${subdir:+$subdir/}$output_name"
    fi
    strip -o "/out/cores/$binary" "$source_binary"
    install -m644 "$id/$license_file" "/out/licenses/$id-LICENSE"
    printf '%s %s\n' "$repo" "$ref" >"/out/$id.source"
done </out/recipes
BUILD
