[CmdletBinding()]
param([switch]$ValidateOnly)
$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$sourceMod = Join-Path $projectRoot 'mods\klbq_kanami'
$gameMods = [IO.Path]::GetFullPath("E:\steam\steamapps\common\Don't Starve Together\mods")
if (!(Test-Path -LiteralPath (Join-Path $sourceMod 'modinfo.lua'))) { throw 'Source mod missing' }
$deployVersion = [regex]::Match([IO.File]::ReadAllText((Join-Path $sourceMod 'modinfo.lua')), '(?m)^version\s*=\s*"([^"]+)"').Groups[1].Value
if (!$deployVersion) { throw 'Source version missing' }
$installedMod = Join-Path $gameMods 'klbq_kanami'
$ownerMarker = Join-Path $installedMod '.kanami-task-owned'
if (Test-Path -LiteralPath $installedMod) {
    if ((Resolve-Path -LiteralPath $installedMod).Path -ne [IO.Path]::GetFullPath($installedMod)) { throw "Redirected target: $installedMod" }
    if ((Get-Item -LiteralPath $installedMod -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Linked mod: $installedMod" }
    if (!(Test-Path -LiteralPath $ownerMarker)) { throw "Unowned local mod: $installedMod" }
    $links = @(Get-ChildItem -LiteralPath $installedMod -Recurse -Force | Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint })
    if ($links.Count -gt 0) { throw "Linked child in target: $installedMod" }
}
if ($ValidateOnly) {
    [pscustomobject]@{ Name = 'local'; Path = $installedMod }
    return
}
$files = @(Get-ChildItem -LiteralPath $sourceMod -File -Recurse | Sort-Object FullName)
$runningGame = @(Get-Process dontstarve* -ErrorAction SilentlyContinue).Count -gt 0
if ($runningGame) {
    $sourcePaths = @($files | ForEach-Object { $_.FullName.Substring($sourceMod.Length).TrimStart([IO.Path]::DirectorySeparatorChar) })
    foreach ($installed in (Get-ChildItem -LiteralPath $installedMod -File -Recurse)) {
        $relative = $installed.FullName.Substring($installedMod.Length).TrimStart([IO.Path]::DirectorySeparatorChar)
        if ($sourcePaths -notcontains $relative -and $relative -notin @('mod.manifest', '.kanami-task-owned')) {
            throw 'Save and fully exit DST before retiring old runtime paths.'
        }
    }
    foreach ($file in $files) {
        $relative = $file.FullName.Substring($sourceMod.Length).TrimStart([IO.Path]::DirectorySeparatorChar)
        $copy = Join-Path $installedMod $relative
        if (!(Test-Path -LiteralPath $copy)) { throw 'Save and fully exit DST before installing new runtime paths.' }
        if ((Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash -eq (Get-FileHash -LiteralPath $copy -Algorithm SHA256).Hash) { continue }
        if ($relative -eq 'README.md') { continue }
        if ($relative -eq 'modinfo.lua') {
            $pattern = '(?m)^version\s*=\s*"[^"]+"'
        } elseif ($relative -eq 'modmain.lua') {
            $pattern = '\[KLBQ_KANAMI\] [0-9.]+ registered'
        } else { throw 'Save and fully exit DST before replacing runtime code or assets.' }
        $sourceText = [IO.File]::ReadAllText($file.FullName)
        $installedText = [IO.File]::ReadAllText($copy)
        if (($sourceText -replace $pattern, 'VERSION') -cne ($installedText -replace $pattern, 'VERSION')) {
            throw 'Save and fully exit DST before replacing runtime code or configuration.'
        }
    }
}
$backupRoot = Join-Path 'D:\SOFTWARE\CodexData\temp\kanami-local-deploy' (Get-Date -Format 'yyyyMMdd-HHmmss-fff')
$backupDir = Join-Path $backupRoot 'local'
New-Item -ItemType Directory -Path $installedMod -Force | Out-Null
$changed = @()
foreach ($file in $files) {
    $relative = $file.FullName.Substring($sourceMod.Length).TrimStart([IO.Path]::DirectorySeparatorChar)
    $copy = Join-Path $installedMod $relative
    if ((Test-Path -LiteralPath $copy) -and (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash -eq (Get-FileHash -LiteralPath $copy -Algorithm SHA256).Hash) { continue }
    if (Test-Path -LiteralPath $copy) {
        $backup = Join-Path $backupDir $relative
        New-Item -ItemType Directory -Path (Split-Path $backup -Parent) -Force | Out-Null
        Copy-Item -LiteralPath $copy -Destination $backup
    }
    New-Item -ItemType Directory -Path (Split-Path $copy -Parent) -Force | Out-Null
    Copy-Item -LiteralPath $file.FullName -Destination $copy -Force
    $changed += $relative
}
Set-Content -LiteralPath $ownerMarker -Value "Created by Kanami development; current install $deployVersion" -Encoding utf8
foreach ($file in $files) {
    $relative = $file.FullName.Substring($sourceMod.Length).TrimStart([IO.Path]::DirectorySeparatorChar)
    if ((Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash -ne (Get-FileHash -LiteralPath (Join-Path $installedMod $relative) -Algorithm SHA256).Hash) { throw "Deploy hash mismatch: $relative" }
}
$report = [ordered]@{
    version = $deployVersion
    source = $sourceMod
    backup = $backupRoot
    restart_required = $runningGame
    targets = @([ordered]@{ name = 'local'; path = $installedMod; verified_files = $files.Count; changed_files = $changed })
}
$reportPath = Join-Path $projectRoot 'docs\reports\local-deploy-latest.json'
[IO.File]::WriteAllText($reportPath, ($report | ConvertTo-Json -Depth 6) + [Environment]::NewLine, [Text.UTF8Encoding]::new($false))
Write-Output "Installed development copy $deployVersion at $installedMod. Every runtime file matches source."
if ($runningGame) { Write-Output 'Fully restart DST to load the updated version metadata.' }
Write-Output $reportPath
