# Alternative Drive in one line (Windows 10/11, PowerShell):
#
#   irm https://ashiqurrahmananik.github.io/alternative-drive/install.ps1 -OutFile install.ps1
#   .\install.ps1
#
# Clones the repository into .\alternative-drive (or $env:ALTDRIVE_DIR) and runs
# scripts\install.ps1: the Python brain in .venv and the Rust Windows client.
# Needs git, Python 3.11+ (or uv) and Rust via rustup. Never asks for a key.
param(
    [switch]$SkipClient,
    [switch]$DebugClient
)
$ErrorActionPreference = "Stop"
$repo = if ($env:ALTDRIVE_REPO) { $env:ALTDRIVE_REPO } else { "https://github.com/ashiqurrahmananik/alternative-drive.git" }
$dir = if ($env:ALTDRIVE_DIR) { $env:ALTDRIVE_DIR } else { "alternative-drive" }
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw "git is required to download Alternative Drive" }
if (Test-Path (Join-Path $dir ".git")) {
    Write-Host "Updating $dir"
    git -C $dir pull --ff-only
    if ($LASTEXITCODE -ne 0) { throw "could not update $dir; move it away or set ALTDRIVE_DIR" }
} else {
    Write-Host "Downloading Alternative Drive into $dir"
    git clone --depth 1 $repo $dir
    if ($LASTEXITCODE -ne 0) { throw "could not clone $repo" }
}
$script = Join-Path $dir "scripts\install.ps1"
& $script -SkipClient:$SkipClient -DebugClient:$DebugClient
exit $LASTEXITCODE
