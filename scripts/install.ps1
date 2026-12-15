<#
.SYNOPSIS
From a fresh clone to a working Alternative Drive on Windows in one command.

.DESCRIPTION
  .\scripts\install.ps1               Python brain in .venv + the Windows client (release build)
  .\scripts\install.ps1 -SkipClient   only the Python brain (no Rust build)
  .\scripts\install.ps1 -DebugClient  faster debug build of the client

Needs Windows 10 or 11, Python 3.11+ (or uv, which can fetch Python for you)
and, for the client, Rust 1.85+ through rustup with the MSVC toolchain.
Installs pinned dependencies only, into .venv inside this folder. Nothing is
installed system-wide and no key is asked for here.
#>
param(
    [switch]$SkipClient,
    [switch]$DebugClient
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Start = Get-Date

function Step($text) { Write-Host "`n==> $text" -ForegroundColor Cyan }
function Fail($text) { Write-Host "`nerror: $text" -ForegroundColor Red; exit 1 }

if (-not ($env:OS -eq "Windows_NT")) { Fail "scripts/install.ps1 is for Windows; on macOS or Linux run scripts/install.sh." }

# ---------------------------------------------------------------- Python brain
Step "Python brain (.venv)"
$Venv = Join-Path $Root ".venv"
$VenvPy = Join-Path $Venv "Scripts\python.exe"
$Uv = Get-Command uv -ErrorAction SilentlyContinue

function Find-Python {
    $candidates = @()
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) { foreach ($v in @("3.13", "3.12", "3.11")) { $candidates += ,@("py", "-$v") } }
    foreach ($name in @("python3.13", "python3.12", "python3.11", "python", "python3")) {
        $c = Get-Command $name -ErrorAction SilentlyContinue
        if ($c) { $candidates += ,@($c.Source) }
    }
    foreach ($c in $candidates) {
        $exe = $c[0]; $pre = @($c | Select-Object -Skip 1)
        try {
            & $exe @pre -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" 2>$null
            if ($LASTEXITCODE -eq 0) { return ,@($exe, $pre) }
        } catch { }
    }
    return $null
}

$needVenv = $true
if (Test-Path $VenvPy) {
    & $VenvPy -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" 2>$null
    if ($LASTEXITCODE -eq 0) { $needVenv = $false }
}
if ($needVenv) {
    if (Test-Path $Venv) { Remove-Item $Venv -Recurse -Force }
    if ($Uv) {
        # On-device speech has no wheels for 3.14 yet: prefer 3.12 or 3.13 when uv can get one.
        & $Uv.Source venv --quiet --no-python-downloads --python ">=3.12,<3.14" $Venv 2>$null
        if ($LASTEXITCODE -ne 0) { & $Uv.Source venv --quiet --python ">=3.11" $Venv }
        if ($LASTEXITCODE -ne 0) { Fail "uv could not create a Python 3.11+ environment. Install Python from python.org or run: uv python install 3.12" }
    } else {
        $found = Find-Python
        if (-not $found) { Fail "Python 3.11 or newer is missing. Install uv (https://docs.astral.sh/uv/) or Python from python.org." }
        $exe = $found[0]; $pre = @($found | Select-Object -Skip 1)
        & $exe @pre -m venv $Venv
        if ($LASTEXITCODE -ne 0) { Fail "could not create .venv with $exe" }
    }
}
if (-not (Test-Path $VenvPy)) { Fail "the virtual environment has no Python at $VenvPy" }
Write-Host "    $(& $VenvPy --version) at $Venv"

if ($Uv) {
    & $Uv.Source pip install --quiet --python $VenvPy -e $Root
} else {
    & $VenvPy -m pip install --quiet --disable-pip-version-check -e $Root
}
if ($LASTEXITCODE -ne 0) { Fail "the brain did not install; see the pip output above" }
& $VenvPy -m altdrive.cli --version | Out-Null
if ($LASTEXITCODE -ne 0) { Fail "the brain did not import; see the output above" }
Write-Host "    brain installed (pinned dependencies)"

# ---------------------------------------------------------------- Windows client
$Client = Join-Path $Root "clients\target\release\altdrive-windows.exe"
if (-not $SkipClient) {
    Step "Windows client (Rust, release build)"
    $Cargo = Get-Command cargo -ErrorAction SilentlyContinue
    if (-not $Cargo) {
        Write-Host "    cargo was not found. Install Rust from https://rustup.rs/ and run this script again," -ForegroundColor Yellow
        Write-Host "    or keep using the brain: .\.venv\Scripts\altdrive.exe" -ForegroundColor Yellow
    } else {
        $profile = if ($DebugClient) { "dev" } else { "release" }
        $cargoArgs = @("build", "--locked", "--manifest-path", (Join-Path $Root "clients\Cargo.toml"), "-p", "altdrive-windows")
        if (-not $DebugClient) { $cargoArgs += "--release" }
        & $Cargo.Source @cargoArgs
        if ($LASTEXITCODE -ne 0) { Fail "cargo build failed; see the output above" }
        $Client = Join-Path $Root "clients\target\$profile\altdrive-windows.exe"
        if (-not (Test-Path $Client)) { Fail "the build finished but $Client is missing" }
        Write-Host "    client built at $Client"
    }
}

# ---------------------------------------------------------------- done
$Elapsed = [int]((Get-Date) - $Start).TotalSeconds
Step "Ready in $Elapsed s"
Write-Host "    .\.venv\Scripts\altdrive.exe run --provider fake:demo --decider local --text `"show me a dry run`""
Write-Host "    .\.venv\Scripts\altdrive.exe doctor"
Write-Host "    .\.venv\Scripts\altdrive.exe serve      (terminal 1: brain on ws://127.0.0.1:8765)"
if (Test-Path $Client) {
    Write-Host "    $Client --text `"open Notepad and type hello`"     (terminal 2)"
}
