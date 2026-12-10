
param(
    [string]$InstallDirectory = $PSScriptRoot
)

$ErrorActionPreference = "Stop"

$InstallDirectory = (Resolve-Path -LiteralPath $InstallDirectory).Path

if (!(Test-Path (Join-Path $InstallDirectory "chef.py")) -or
    !(Test-Path (Join-Path $InstallDirectory "install.py"))) {
    Write-Host "This does not appear to be a valid Chef installation."
    Read-Host "Press Enter to exit"
    exit 1
}

Write-Host ""
Write-Host "=========================================="
Write-Host "       CHEF TERMINAL UNINSTALLER"
Write-Host "=========================================="
Write-Host ""
Write-Host "1. Standard uninstall"
Write-Host "   Removes Chef but preserves personal commands and plugins."
Write-Host ""
Write-Host "2. Complete uninstall"
Write-Host "   Removes Chef and all files in its installation directory."
Write-Host ""

$choice = Read-Host "Choose an uninstall option (1 or 2)"

if ($choice -notin @("1", "2")) {
    Write-Host "Invalid selection."
    Read-Host "Press Enter to exit"
    exit 1
}

$backupDirectory = $null

if ($choice -eq "1") {
    $customCommands = Join-Path $InstallDirectory "ChefCommands\Custom"
    $plugins = Join-Path $InstallDirectory "ChefPlugins"

    $backupRoot = Join-Path `
        ([Environment]::GetFolderPath("MyDocuments")) `
        "Chef Backups"

    $timestamp = Get-Date -Format "yyyy-MM-dd_HH-mm-ss"

    $backupDirectory = Join-Path $backupRoot "Chef_$timestamp"

    $hasPersonalFiles = (Test-Path $customCommands) -or
                        (Test-Path $plugins)

    if ($hasPersonalFiles) {
        New-Item -ItemType Directory -Path $backupDirectory -Force |
            Out-Null

        if (Test-Path $customCommands) {
            Copy-Item $customCommands `
                (Join-Path $backupDirectory "Custom Commands") `
                -Recurse -Force
        }

        if (Test-Path $plugins) {
            Copy-Item $plugins `
                (Join-Path $backupDirectory "ChefPlugins") `
                -Recurse -Force
        }
    }
}

Write-Host ""

if ($choice -eq "2") {
    Write-Host "WARNING: This will permanently remove all files"
    Write-Host "inside:"
    Write-Host $InstallDirectory
    Write-Host ""

    $confirmation = Read-Host "Type REMOVE to confirm"

    if ($confirmation -cne "REMOVE") {
        Write-Host "Uninstallation cancelled."
        Read-Host "Press Enter to exit"
        exit 0
    }
}
else {
    $confirmation = Read-Host "Continue with standard uninstall? (Y/N)"

    if ($confirmation -notmatch "^(Y|YES)$") {
        Write-Host "Uninstallation cancelled."
        Read-Host "Press Enter to exit"
        exit 0
    }
}

Write-Host ""
Write-Host "Removing Explorer integration..."

$registryPaths = @(
    "HKCU:\Software\Classes\Directory\shell\ChefTerminal",
    "HKCU:\Software\Classes\Directory\Background\shell\ChefTerminal"
)

foreach ($path in $registryPaths) {
    if (Test-Path $path) {
        Remove-Item -LiteralPath $path -Recurse -Force
    }
}

Write-Host "Removing shortcuts..."

$desktop = [Environment]::GetFolderPath("Desktop")
$programs = [Environment]::GetFolderPath("Programs")

$desktopShortcut = Join-Path $desktop "Chef Terminal.lnk"
$startMenuFolder = Join-Path $programs "Chef Terminal"

if (Test-Path $desktopShortcut) {
    Remove-Item $desktopShortcut -Force
}

if (Test-Path $startMenuFolder) {
    Remove-Item $startMenuFolder -Recurse -Force
}

Write-Host "Removing Chef installation..."

Set-Location $env:TEMP

Remove-Item -LiteralPath $InstallDirectory -Recurse -Force

Write-Host ""
Write-Host "=========================================="
Write-Host "       UNINSTALLATION COMPLETE"
Write-Host "=========================================="

if ($choice -eq "1" -and $backupDirectory) {
    Write-Host ""
    Write-Host "Your personal files were backed up to:"
    Write-Host $backupDirectory
}

Write-Host ""
Read-Host "Press Enter to exit"
