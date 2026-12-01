$ErrorActionPreference = "Stop"

$scriptRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$repoRoot = if ($env:ASSISTANT_APP_ROOT) {
    [System.IO.Path]::GetFullPath($env:ASSISTANT_APP_ROOT)
}
else {
    $scriptRoot
}
$sourceDir = Join-Path $repoRoot ".build\llama.cpp"
$installDir = Join-Path $repoRoot "bin"
$version = "v1.1.0"

function Invoke-ProjectPython([string[]]$Arguments) {
    if ($env:PYTHON) {
        & $env:PYTHON (Join-Path $scriptRoot "run.py") @Arguments
    }
    elseif (Get-Command "py" -ErrorAction SilentlyContinue) {
        & py -3 (Join-Path $scriptRoot "run.py") @Arguments
    }
    else {
        & python (Join-Path $scriptRoot "run.py") @Arguments
    }
    return $LASTEXITCODE
}

if ($env:ASSISTANT_SKIP_PREBUILT -ne "1") {
    $prebuiltStatus = Invoke-ProjectPython @("--prebuilt-only")
    if ($prebuiltStatus -eq 0) {
        exit 0
    }
    Write-Warning "В релизах не найден совместимый бинарник; перехожу к сборке из исходников."
}

foreach ($command in @("git", "cmake")) {
    if (-not (Get-Command $command -ErrorAction SilentlyContinue)) {
        throw "Не найдена команда $command. Установите Git, CMake и C++-компилятор."
    }
}

if (-not (Test-Path (Join-Path $sourceDir ".git"))) {
    if (Test-Path $sourceDir) {
        throw "$sourceDir существует, но не является Git-репозиторием. "
    }
    git clone --depth 1 --branch $version --recurse-submodules `
        --shallow-submodules https://github.com/ggml-org/llama.cpp.git $sourceDir
    if ($LASTEXITCODE -ne 0) {
        throw "Не удалось скачать llama.cpp ($version)."
    }
}
else {
    git -C $sourceDir fetch --depth 1 origin "refs/tags/$version"
    if ($LASTEXITCODE -ne 0) {
        throw "Не удалось получить llama.cpp ($version)."
    }
    git -C $sourceDir checkout --detach FETCH_HEAD
    if ($LASTEXITCODE -ne 0) {
        throw "Не удалось выбрать llama.cpp ($version)."
    }
    git -C $sourceDir submodule update --init --depth 1
    if ($LASTEXITCODE -ne 0) {
        throw "Не удалось подготовить подмодули llama.cpp."
    }
}

$backends = [System.Collections.Generic.List[string]]::new()
$nvcc = Get-Command "nvcc" -ErrorAction SilentlyContinue
if ($nvcc -or $env:CUDA_PATH) {
    $backends.Add("cuda")
}
if ($env:VULKAN_SDK) {
    $backends.Add("vulkan")
}
$backends.Add("cpu")

foreach ($backend in $backends) {
    $buildDir = Join-Path $sourceDir "build-win-$backend"
    $cmakeOptions = @(
        "-S", $sourceDir,
        "-B", $buildDir,
        "-DCMAKE_BUILD_TYPE=Release",
        "-DGGML_NATIVE=OFF",
        "-DLLAMA_BUILD_SERVER=ON",
        "-DLLAMA_BUILD_TESTS=OFF",
        "-DLLAMA_BUILD_EXAMPLES=OFF"
    )
    if ($backend -eq "cuda") {
        $cmakeOptions += "-DGGML_CUDA=ON"
    }
    elseif ($backend -eq "vulkan") {
        $cmakeOptions += "-DGGML_VULKAN=ON"
    }

    Write-Host "Собираю llama.cpp backend: $backend"
    & cmake @cmakeOptions
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "Конфигурация backend $backend завершилась ошибкой; пробую следующий."
        continue
    }
    & cmake --build $buildDir --target llama-server --config Release --parallel 2
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "Сборка backend $backend завершилась ошибкой; пробую следующий."
        continue
    }

    $server = Get-ChildItem -Path $buildDir -Filter "llama-server.exe" -Recurse -File |
        Sort-Object LastWriteTime -Descending |
        Select-Object -First 1
    if (-not $server) {
        Write-Warning "Сборка backend $backend не создала llama-server.exe."
        continue
    }

    New-Item -ItemType Directory -Force -Path $installDir | Out-Null
    Copy-Item -Path $server.FullName `
        -Destination (Join-Path $installDir "llama-server.exe") -Force
    Get-ChildItem -Path $server.DirectoryName -Filter "*.dll" -File |
        Copy-Item -Destination $installDir -Force
    if ($env:ASSISTANT_FROZEN -ne "1") {
        $recordStatus = Invoke-ProjectPython @("--record-compiled")
        if ($recordStatus -ne 0) {
            throw "Не удалось записать профиль установленной сборки."
        }
    }
    Write-Host "llama-server ($backend) установлен в $installDir"
    exit 0
}

throw "Не удалось собрать llama-server ни с GPU-backend, ни с CPU."
