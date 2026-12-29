# Automatic Download-and-Play Launcher for XXXL Couch Tank Game (Windows)
# Pure 7-bit ASCII so PowerShell 5.1 (CP1252) and PowerShell 7+ both parse identically.
# - Auto-finds Godot 4.8 (or auto-downloads portable Godot 4.8-stable)
# - Closes any stale copy of this game so ports 8080/8081 never collide
# - Auto-imports 3D assets ONLY when .godot/ is missing or .glb / textures changed
# - Guards against Godot 4.8 --headless --import teardown hang after [ DONE ] loading_editor_layout
# - Always logs startup to last_run.log and displays any error clearly instead of closing silently

$ErrorActionPreference = "Continue"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjDir = $ScriptDir
$RepoRoot = Split-Path -Parent $ProjDir
$EngineCache = Join-Path $RepoRoot ".godot_engine"
$LogFile = Join-Path $ProjDir "last_launch.log"
$RunLog = Join-Path $ProjDir "last_run.log"

$Host.UI.RawUI.WindowTitle = "XXXL Couch Tank Game - Launcher"

function Find-Godot {
    param([switch]$PreferConsole)

    $candidates = New-Object System.Collections.Generic.List[string]

    if (Test-Path $EngineCache) {
        Get-ChildItem -Path $EngineCache -Filter "Godot_v4*win64*.exe" -Recurse -ErrorAction SilentlyContinue |
            ForEach-Object { $candidates.Add($_.FullName) }
    }

    foreach ($cmdName in @("godot4", "godot")) {
        $cmd = Get-Command $cmdName -ErrorAction SilentlyContinue
        if ($cmd -and $cmd.Source -and (Test-Path $cmd.Source)) {
            $candidates.Add($cmd.Source)
        }
    }

    $roots = @(
        $RepoRoot,
        (Split-Path -Parent $RepoRoot),
        (Join-Path $env:USERPROFILE "Downloads"),
        (Join-Path $env:USERPROFILE "Desktop"),
        (Join-Path $env:USERPROFILE "Documents"),
        "C:\Godot",
        "C:\Program Files",
        "C:\Program Files (x86)"
    ) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -Unique

    foreach ($r in $roots) {
        Get-ChildItem -Path $r -Filter "Godot_v4*win64*.exe" -File -ErrorAction SilentlyContinue |
            ForEach-Object { $candidates.Add($_.FullName) }
        Get-ChildItem -Path $r -Directory -Filter "*Godot*" -ErrorAction SilentlyContinue | ForEach-Object {
            Get-ChildItem -Path $_.FullName -Filter "Godot_v4*win64*.exe" -File -Recurse -ErrorAction SilentlyContinue |
                ForEach-Object { $candidates.Add($_.FullName) }
        }
    }

    $unique = $candidates | Select-Object -Unique
    if (-not $unique) { return $null }

    $sorted = $unique | Sort-Object -Descending {
        $score = 0
        $n = Split-Path $_ -Leaf
        if ($n -match "4\.8") { $score += 100 }
        elseif ($n -match "4\.[4-9]") { $score += 50 }
        if ($PreferConsole -and $n -match "_console\.exe$") { $score += 20 }
        if (-not $PreferConsole -and $n -notmatch "_console\.exe$") { $score += 20 }
        $score
    }
    return ($sorted | Select-Object -First 1)
}

function Download-Godot {
    Write-Host ""
    Write-Host "Godot 4.8 not found on this PC." -ForegroundColor Yellow
    Write-Host "Auto-downloading official Godot 4.8-stable (portable, no install needed)..." -ForegroundColor Cyan
    New-Item -ItemType Directory -Force -Path $EngineCache | Out-Null
    $zipPath = Join-Path $EngineCache "godot_4.8_win64.zip"
    $urls = @(
        "https://github.com/godotengine/godot-builds/releases/download/4.8-stable/Godot_v4.8-stable_win64.exe.zip",
        "https://github.com/godotengine/godot/releases/download/4.8-stable/Godot_v4.8-stable_win64.exe.zip"
    )
    $ok = $false
    foreach ($url in $urls) {
        try {
            Write-Host "  Trying: $url" -ForegroundColor DarkGray
            [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
            Invoke-WebRequest -Uri $url -OutFile $zipPath -UseBasicParsing
            if ((Test-Path $zipPath) -and ((Get-Item $zipPath).Length -gt 20MB)) {
                $ok = $true
                break
            }
        } catch {
            Write-Host "  Download failed: $($_.Exception.Message)" -ForegroundColor DarkYellow
        }
    }
    if (-not $ok) {
        Write-Host "[ERROR] Could not auto-download Godot 4.8. Check internet or download from https://godotengine.org/download" -ForegroundColor Red
        Read-Host "Press Enter to exit"
        exit 1
    }
    Write-Host "Extracting Godot 4.8..." -ForegroundColor Cyan
    Expand-Archive -Path $zipPath -DestinationPath $EngineCache -Force
    Remove-Item -Force -ErrorAction SilentlyContinue $zipPath
    return (Find-Godot)
}

function Stop-ExistingGameInstances {
    $normProj = $ProjDir.TrimEnd('\').ToLowerInvariant()
    try {
        $existing = Get-CimInstance Win32_Process -Filter "Name LIKE 'Godot_v4%.exe'" -ErrorAction SilentlyContinue |
            Where-Object { $_.CommandLine -and $_.CommandLine.ToLowerInvariant().Contains($normProj) }
        foreach ($p in $existing) {
            Write-Host "Closing already-running copy of the game (PID $($p.ProcessId))..." -ForegroundColor Yellow
            Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
        }
        if ($existing) {
            Start-Sleep -Milliseconds 800
        }
    } catch { }
}

function Get-AssetStamp {
    $assetsDir = Join-Path $ProjDir "assets"
    $texDir = Join-Path $assetsDir "textures"
    $items = New-Object System.Collections.Generic.List[object]

    if (Test-Path $assetsDir) {
        Get-ChildItem -Path $assetsDir -File -Recurse -ErrorAction SilentlyContinue |
            Where-Object { $_.Extension -in @(".glb", ".gltf") } |
            ForEach-Object { $items.Add($_) }
    }
    if (Test-Path $texDir) {
        Get-ChildItem -Path $texDir -File -Recurse -ErrorAction SilentlyContinue |
            Where-Object { $_.Extension -in @(".png", ".jpg", ".jpeg", ".hdr", ".webp") } |
            ForEach-Object { $items.Add($_) }
    }

    $count = $items.Count
    $latest = 0
    if ($count -gt 0) {
        $latest = ($items | Sort-Object LastWriteTimeUtc -Descending | Select-Object -First 1).LastWriteTimeUtc.Ticks
    }
    return "v2-$count-$latest"
}

Write-Host "============================================" -ForegroundColor Cyan
Write-Host "  XXXL COUCH TANK GAME - AUTO LAUNCHER" -ForegroundColor White
Write-Host "============================================" -ForegroundColor Cyan

if (-not (Test-Path (Join-Path $ProjDir "project.godot"))) {
    Write-Host "[ERROR] Missing project.godot in $ProjDir" -ForegroundColor Red
    Read-Host "Press Enter to exit"
    exit 1
}

Stop-ExistingGameInstances

$GodotConsole = Find-Godot -PreferConsole
$GodotGui = Find-Godot
if (-not $GodotGui) {
    $GodotGui = Download-Godot
    $GodotConsole = Find-Godot -PreferConsole
}
if (-not $GodotGui) {
    Write-Host "[ERROR] Could not locate Godot 4 executable." -ForegroundColor Red
    Read-Host "Press Enter to exit"
    exit 1
}
if (-not $GodotConsole) { $GodotConsole = $GodotGui }

Write-Host "Using Godot: $GodotGui" -ForegroundColor Green

$DotGodot = Join-Path $ProjDir ".godot"
$ClassCache = Join-Path $DotGodot "global_script_class_cache.cfg"
$ImportedDir = Join-Path $DotGodot "imported"
$StampFile = Join-Path $DotGodot ".auto_import_stamp"
$CurrentStamp = Get-AssetStamp
$SavedStamp = ""
if (Test-Path $StampFile) {
    $SavedStamp = (Get-Content $StampFile -Raw -ErrorAction SilentlyContinue).Trim()
}

$NeedsImport = (-not (Test-Path $DotGodot)) -or (-not (Test-Path $ClassCache)) -or (-not (Test-Path $ImportedDir)) -or ($SavedStamp -ne $CurrentStamp)

if ($NeedsImport) {
    Write-Host ""
    Write-Host "[STEP 1/2] First-time setup / new 3D assets detected!" -ForegroundColor Yellow
    Write-Host "Importing models and textures (happens once per update)..." -ForegroundColor Cyan

    $ActiveLog = $LogFile
    try {
        Remove-Item -Force -ErrorAction SilentlyContinue $LogFile
        [System.IO.File]::Open($LogFile, [System.IO.FileMode]::OpenOrCreate, [System.IO.FileAccess]::Write, [System.IO.FileShare]::ReadWrite).Close()
    } catch {
        $ActiveLog = Join-Path $env:TEMP ("tank_game_import_" + (Get-Date -Format "HHmmss") + ".log")
    }

    if ((Test-Path $DotGodot) -and (-not (Test-Path $ClassCache))) {
        Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $DotGodot
    }

    # Launch headless import in its own process and monitor the log file directly.
    # Fixes Godot 4.8 teardown hang where --import finishes ([ DONE ] loading_editor_layout)
    # and stalls forever before returning control to PowerShell.
    $impArgs = @("--headless", "--path", "`"$ProjDir`"", "--log-file", "`"$ActiveLog`"", "--import")
    $impProc = Start-Process -FilePath $GodotConsole -ArgumentList $impArgs -PassThru -WindowStyle Hidden

    $lastLineCount = 0
    $doneSeenAt = $null
    $lastGrowthAt = Get-Date
    $forcedKill = $false

    while (-not $impProc.HasExited) {
        Start-Sleep -Seconds 1
        if (Test-Path $ActiveLog) {
            try {
                $fs = [System.IO.File]::Open($ActiveLog, [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read, [System.IO.FileShare]::ReadWrite)
                $sr = New-Object System.IO.StreamReader($fs)
                $all = $sr.ReadToEnd()
                $sr.Close()
                $fs.Close()
                $lines = $all -split "`r?`n"
                if ($lines.Count -gt $lastLineCount) {
                    for ($i = $lastLineCount; $i -lt $lines.Count; $i++) {
                        $ln = $lines[$i]
                        if ($ln -match "reimport \| Started|DONE\] reimport|first_scan_filesystem|loading_editor_layout|ERROR:|SCRIPT ERROR:") {
                            Write-Host "  $ln" -ForegroundColor DarkGray
                        }
                    }
                    $lastLineCount = $lines.Count
                    $lastGrowthAt = Get-Date
                }
                if ($all -match "\[ DONE \] loading_editor_layout") {
                    if ($null -eq $doneSeenAt) {
                        $doneSeenAt = Get-Date
                    } elseif (((Get-Date) - $doneSeenAt).TotalSeconds -ge 6) {
                        Write-Host "  Import finished (closing hung Godot teardown process)..." -ForegroundColor Yellow
                        Stop-Process -Id $impProc.Id -Force -ErrorAction SilentlyContinue
                        $forcedKill = $true
                        break
                    }
                } elseif ((Test-Path $ClassCache) -and (Test-Path $ImportedDir) -and (((Get-Date) - $lastGrowthAt).TotalSeconds -ge 20)) {
                    Write-Host "  Import cache ready and idle for 20s - moving on to game launch..." -ForegroundColor Yellow
                    Stop-Process -Id $impProc.Id -Force -ErrorAction SilentlyContinue
                    $forcedKill = $true
                    break
                }
            } catch { }
        }
    }

    $importOk = $forcedKill -or ($impProc.ExitCode -eq 0) -or ((Test-Path $ClassCache) -and (Test-Path $ImportedDir))
    if ($importOk) {
        $PostStamp = Get-AssetStamp
        New-Item -ItemType Directory -Force -Path $DotGodot | Out-Null
        Set-Content -Path $StampFile -Value $PostStamp -Encoding ASCII -NoNewline
        Write-Host "[STEP 1/2] Import complete! (exit=$($impProc.ExitCode), forced=$forcedKill)" -ForegroundColor Green
    } else {
        Write-Host ""
        Write-Host "[WARNING] Import exited with code $($impProc.ExitCode). Tail of log ($ActiveLog):" -ForegroundColor Yellow
        if (Test-Path $ActiveLog) { Get-Content $ActiveLog -Tail 30 }
        Read-Host "Press Enter to try launching anyway"
    }
} else {
    Write-Host "Assets up to date - skipping import!" -ForegroundColor DarkGreen
}

Write-Host ""
Write-Host "[STEP 2/2] Starting game..." -ForegroundColor Green
Remove-Item -Force -ErrorAction SilentlyContinue $RunLog
$proc = Start-Process -FilePath $GodotGui -ArgumentList @("--path", "`"$ProjDir`"", "--log-file", "`"$RunLog`"") -PassThru

Start-Sleep -Seconds 5
if ($proc.HasExited) {
    Write-Host ""
    Write-Host "[ERROR] Game closed right after launch (exit code $($proc.ExitCode))." -ForegroundColor Red
    if (Test-Path $RunLog) {
        Write-Host "--- last_run.log ---" -ForegroundColor Yellow
        Get-Content $RunLog -Tail 40
    } else {
        Write-Host "(No last_run.log was written - trying console launch for output...)" -ForegroundColor Yellow
        & $GodotConsole --path $ProjDir
    }
    Read-Host "Press Enter to exit"
    exit 1
}

if (Test-Path $RunLog) {
    try {
        $fs2 = [System.IO.File]::Open($RunLog, [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read, [System.IO.FileShare]::ReadWrite)
        $sr2 = New-Object System.IO.StreamReader($fs2)
        $runText = $sr2.ReadToEnd()
        $sr2.Close()
        $fs2.Close()
        if ($runText -match "SCRIPT ERROR:|ERROR: Failed to load script|Parse Error:|Compile Error:") {
            Write-Host ""
            Write-Host "[ERROR] Godot reported script errors on launch (see $RunLog):" -ForegroundColor Red
            ($runText -split "`r?`n") | Where-Object { $_ -match "ERROR:|at:|res://|NetworkManager" } | Select-Object -First 30 | ForEach-Object {
                Write-Host "  $_" -ForegroundColor Yellow
            }
            Read-Host "Press Enter to exit"
            exit 1
        }
    } catch { }
}

Write-Host "Game launched! (PID $($proc.Id)) You can close this window anytime." -ForegroundColor Cyan
Start-Sleep -Seconds 2
exit 0
