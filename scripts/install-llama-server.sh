#!/usr/bin/env bash
set -euo pipefail

script_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
repo_root="${ASSISTANT_APP_ROOT:-$script_root}"
source_dir="$repo_root/.build/llama.cpp"
install_dir="$repo_root/bin"
version="v1.1.0"
system_name="$(uname -s)"
architecture="$(uname -m)"

if [[ "${ASSISTANT_SKIP_PREBUILT:-0}" != "1" ]]; then
    python_bin="${PYTHON:-python3}"
    if command -v "$python_bin" >/dev/null 2>&1 \
        && "$python_bin" "$script_root/run.py" --prebuilt-only; then
        exit 0
    fi
    printf 'No compatible binary release found; falling back to source compilation.\n' >&2
fi

for tool in git cmake c++; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        printf 'Required build tool "%s" was not found; install Git, CMake, and a C++ compiler.\n' "$tool" >&2
        exit 1
    fi
done

mkdir -p "$repo_root/.build"
if [[ ! -d "$source_dir/.git" ]]; then
    if [[ -e "$source_dir" ]]; then
        printf 'Refusing to overwrite non-Git source directory: %s\n' "$source_dir" >&2
        exit 1
    fi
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

backends=()
case "$system_name" in
    Darwin)
        if [[ "$architecture" == "arm64" ]]; then
            backends+=(metal)
        fi
        ;;
    Linux)
        if command -v nvcc >/dev/null 2>&1; then
            backends+=(cuda)
        fi
        if [[ -n "${VULKAN_SDK:-}" ]] \
            || command -v vulkaninfo >/dev/null 2>&1 \
            || (command -v pkg-config >/dev/null 2>&1 && pkg-config --exists vulkan); then
            backends+=(vulkan)
        fi
        ;;
    *)
        printf 'Unsupported operating system for this installer: %s\n' "$system_name" >&2
        exit 1
        ;;
esac
backends+=(cpu)

build_server() {
    local backend="$1"
    local build_dir="$source_dir/build-$backend"
    local install_rpath='$ORIGIN'
    local -a backend_options=()
    case "$backend" in
        cuda) backend_options+=(-DGGML_CUDA=ON) ;;
        vulkan) backend_options+=(-DGGML_VULKAN=ON) ;;
        metal) backend_options+=(-DGGML_METAL=ON) ;;
        cpu) ;;
        *) return 2 ;;
    esac
    if [[ "$system_name" == "Darwin" ]]; then
        install_rpath='@loader_path'
    fi

    printf 'Configuring llama.cpp backend: %s\n' "$backend"
    if ! cmake -S "$source_dir" -B "$build_dir" \
        -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_BUILD_WITH_INSTALL_RPATH=ON \
        -DCMAKE_BUILD_RPATH_USE_ORIGIN=ON \
        -DGGML_NATIVE=OFF \
        "${backend_options[@]}" \
        -DLLAMA_BUILD_SERVER=ON \
        -DLLAMA_BUILD_TESTS=OFF \
        -DLLAMA_BUILD_EXAMPLES=OFF \
        -DCMAKE_INSTALL_RPATH="$install_rpath"; then
        return 1
    fi
    if ! cmake --build "$build_dir" --target llama-server --parallel 2; then
        return 1
    fi

    local server="$build_dir/bin/llama-server"
    if [[ ! -x "$server" ]]; then
        printf 'Build completed, but %s was not created.\n' "$server" >&2
        return 1
    fi
    mkdir -p "$install_dir"
    if ! install -m 755 "$server" "$install_dir/llama-server"; then
        return 1
    fi
    while IFS= read -r -d '' library; do
        if ! cp -p "$library" "$install_dir/"; then
            return 1
        fi
    done < <(
        find "$build_dir/bin" -maxdepth 1 -type f \
            \( -name '*.so' -o -name '*.so.*' -o -name '*.dylib' \) -print0
    )
    printf 'Installed llama-server (%s) at %s\n' "$backend" "$install_dir/llama-server"
}

for backend in "${backends[@]}"; do
    if build_server "$backend"; then
        python_bin="${PYTHON:-python3}"
        if [[ "${ASSISTANT_FROZEN:-0}" != "1" ]] \
            && command -v "$python_bin" >/dev/null 2>&1; then
            "$python_bin" "$script_root/run.py" --record-compiled
        fi
        exit 0
    fi
    if [[ "$backend" != "cpu" ]]; then
        printf 'Backend %s failed; trying the next available backend.\n' "$backend" >&2
    fi
done

printf 'Could not build llama-server, including the CPU fallback.\n' >&2
exit 1
