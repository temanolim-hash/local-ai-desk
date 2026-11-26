$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$sourceDir = Join-Path $repoRoot ".build\llama.cpp"
$buildDir = Join-Path $sourceDir "build"
$installDir = Join-Path $repoRoot "bin"
$version = "v1.1.0"

foreach ($command in @("git", "cmake")) {
    if (-not (Get-Command $command -ErrorAction SilentlyContinue)) {
        throw "Не найдена команда $command. Установите Git и CMake, затем повторите сборку."
    }
}

if (-not $env:VULKAN_SDK) {
    throw "Не найден Vulkan SDK. Установите Vulkan SDK и перезапустите PowerShell."
}

if (-not (Test-Path (Join-Path $sourceDir ".git"))) {
    if (Test-Path $sourceDir) {
        throw "$sourceDir уже существует, но это не Git-репозиторий. Удалите или переименуйте только эту папку и повторите сборку."
    }
    git clone --depth 1 --branch $version https://github.com/ggml-org/llama.cpp.git $sourceDir
    if ($LASTEXITCODE -ne 0) {
        throw "Не удалось скачать llama.cpp ($version)."
    }
}

cmake -S $sourceDir -B $buildDir `
    -DGGML_VULKAN=ON `
    -DGGML_NATIVE=ON `
    -DLLAMA_BUILD_SERVER=ON `
    -DLLAMA_BUILD_TESTS=OFF `
    -DLLAMA_BUILD_EXAMPLES=OFF `
    -DCMAKE_BUILD_TYPE=Release
if ($LASTEXITCODE -ne 0) {
    throw "Конфигурация llama.cpp завершилась с ошибкой."
}

cmake --build $buildDir --target llama-server --config Release --parallel 2
if ($LASTEXITCODE -ne 0) {
    throw "Сборка llama-server завершилась с ошибкой."
}

$server = Get-ChildItem -Path $buildDir -Filter "llama-server.exe" -Recurse -File |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 1
if (-not $server) {
    throw "Сборка завершилась, но llama-server.exe не найден в $buildDir."
}

New-Item -ItemType Directory -Force -Path $installDir | Out-Null
Copy-Item -Path $server.FullName -Destination (Join-Path $installDir "llama-server.exe") -Force
Get-ChildItem -Path $server.DirectoryName -Filter "*.dll" -File |
    Copy-Item -Destination $installDir -Force

Write-Host "llama-server с Vulkan установлен в $installDir"
Write-Host "Проверьте доступность RX 7800 XT командой: .\bin\llama-server.exe --list-devices"
