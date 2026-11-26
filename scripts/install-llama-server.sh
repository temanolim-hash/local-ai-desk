#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
source_dir="$repo_root/.build/llama.cpp"
build_dir="$source_dir/build"
install_dir="$repo_root/bin"
version="v1.1.0"

for tool in git cmake c++; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        printf 'Required build tool "%s" was not found; install git, CMake, and a C++ compiler.\n' "$tool" >&2
        exit 1
    fi
done

mkdir -p "$repo_root/.build"
if [[ ! -d "$source_dir/.git" ]]; then
    git clone \
        --depth 1 \
        --branch "$version" \
        --recurse-submodules \
        --shallow-submodules \
        https://github.com/ggml-org/llama.cpp.git \
        "$source_dir"
else
    git -C "$source_dir" fetch --depth 1 origin "refs/tags/$version"
    git -C "$source_dir" checkout --detach FETCH_HEAD
    git -C "$source_dir" submodule update --init --depth 1
fi

cpu_options=(-DGGML_NATIVE=OFF)
if [[ "$(uname -m)" == "x86_64" ]]; then
    cpu_options+=(
        -DGGML_SSE42=ON
        -DGGML_AVX=ON
        -DGGML_AVX2=ON
        -DGGML_FMA=ON
        -DGGML_F16C=ON
    )
fi

# Codespaces may move between hosts, so avoid build-host-specific instructions.
cmake -S "$source_dir" -B "$build_dir" \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_BUILD_WITH_INSTALL_RPATH=ON \
    -DCMAKE_BUILD_RPATH_USE_ORIGIN=ON \
    "${cpu_options[@]}" \
    -DLLAMA_BUILD_SERVER=ON \
    -DLLAMA_BUILD_TESTS=OFF \
    -DLLAMA_BUILD_EXAMPLES=OFF \
    -DCMAKE_INSTALL_RPATH='$ORIGIN'
cmake --build "$build_dir" --target llama-server --parallel 2

mkdir -p "$install_dir"
install -m 755 "$build_dir/bin/llama-server" "$install_dir/llama-server"
cp -a "$build_dir"/bin/*.so* "$install_dir/"
printf 'Installed llama-server at %s\n' "$install_dir/llama-server"
