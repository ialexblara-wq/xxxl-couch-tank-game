# Automatic Download-and-Play Launcher for XXXL Couch Tank Game (Windows)
# - Auto-finds Godot 4 (or auto-downloads official Godot 4.8-stable portable)
# - Closes any stale copy of this game so ports 8080/8081 never collide
# - Auto-imports 3D assets ONLY when .godot/ is missing or .glb / textures changed
# - Uses Godot's native --log-file (no PowerShell pipe hangs!)
# - Launches straight into the game with clear error reporting if anything fails

$ErrorActionPreference = "Continue"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjDir = $ScriptDir
$RepoRoot = Split-Path -Parent $ProjDir
$EngineCache = Join-Path $RepoRoot ".godot_engine"
$LogFile = Join-Path $ProjDir "last_launch.log"

$Host.UI.RawUI.WindowTitle = "XXXL Couch Tank Game - Launcher"

function Find-Godot {
    param([switch]$PreferConsole)

    $candidates = New-Object System.Collections.Generic.List[string]

    # 1. Local auto-downloaded portable Godot
    if (Test-Path $EngineCache) {
        Get-ChildItem -Path $EngineCache -Filter "Godot_v4*win64*.exe" -Recurse -ErrorAction SilentlyContinue |
            ForEach-Object { $candidates.Add($_.FullName) }
    }

    # 2. PATH
    foreach ($cmdName in @("godot4", "godot")) {
        $cmd = Get-Command $cmdName -ErrorAction SilentlyContinue
        if ($cmd -and $cmd.Source -and (Test-Path $cmd.Source)) {
            $candidates.Add($cmd.Source)
        }
    }

    # 3. Common user folders (fast targeted search)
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
            Start-Sleep -Milliseconds 700
        }
    } catch { }
}

function Get-AssetStamp {
    # ONLY hash real source assets (.glb, .gltf, and curated textures/).
    # Ignore Godot-generated .import, .uid, and auto-extracted glTF sidecar images
    # so importing never invalidates its own stamp and causes an infinite re-import loop!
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

# Close any leftover instance of THIS game (leaves Blender / other projects untouched!)
Stop-ExistingGameInstances

# Find Godot (or auto-download!)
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

# Decide if first-time import (or real asset change) is actually needed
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
    Write-Host "First-time setup / new 3D assets detected!" -ForegroundColor Yellow
    Write-Host "Importing models and textures (live progress below; happens once per update)..." -ForegroundColor Cyan

    $ActiveLog = $LogFile
    try {
        Remove-Item -Force -ErrorAction SilentlyContinue $LogFile
        [System.IO.File]::Open($LogFile, [System.IO.FileMode]::OpenOrCreate, [System.IO.FileAccess]::Write, [System.IO.FileShare]::ReadWrite).Close()
    } catch {
        $ActiveLog = Join-Path $env:TEMP ("tank_game_import_" + (Get-Date -Format "HHmmss") + ".log")
    }

    # Self-heal if a previous import was interrupted and left a half-written .godot cache
    if ((Test-Path $DotGodot) -and (-not (Test-Path $ClassCache))) {
        Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $DotGodot
    }

    # IMPORTANT: Do NOT pass --quit alongside --import (known Godot 4.x hang/crash in loading_editor_layout!).
    # --import already exits automatically when import completes.
    & $GodotConsole --headless --path $ProjDir --log-file $ActiveLog --import
    $importExit = $LASTEXITCODE
    if ($importExit -ne 0) {
        Write-Host ""
        Write-Host "[WARNING] Import returned exit code $importExit. Check log: $ActiveLog" -ForegroundColor Yellow
    } else {
        # Compute and save stamp AFTER import finishes so it matches 100% next launch!
        $PostStamp = Get-AssetStamp
        New-Item -ItemType Directory -Force -Path $DotGodot | Out-Null
        Set-Content -Path $StampFile -Value $PostStamp -Encoding ASCII -NoNewline
        Write-Host "Import complete!" -ForegroundColor Green
    }
} else {
    Write-Host "Assets up to date - skipping import!" -ForegroundColor DarkGreen
}

# Launch the game!
Write-Host ""
Write-Host "Starting game..." -ForegroundColor Green
$RunLog = Join-Path $ProjDir "last_run.log"
Remove-Item -Force -ErrorAction SilentlyContinue $RunLog
$proc = Start-Process -FilePath $GodotGui -ArgumentList @("--path", "`"$ProjDir`"", "--log-file", "`"$RunLog`"") -PassThru

Start-Sleep -Seconds 4
if ($proc.HasExited -and $proc.ExitCode -ne 0) {
    Write-Host ""
    Write-Host "[ERROR] Game exited immediately (code $($proc.ExitCode))." -ForegroundColor Red
    if (Test-Path $RunLog) {
        Write-Host "--- last_run.log ---" -ForegroundColor Yellow
        Get-Content $RunLog -Tail 40
    } else {
        & $GodotConsole --path $ProjDir --log-file $LogFile
    }
    Read-Host "Press Enter to exit"
    exit 1
}

if (Test-Path $RunLog) {
    $runText = Get-Content $RunLog -Raw -ErrorAction SilentlyContinue
    if ($runText -match "SCRIPT ERROR:|ERROR: Failed to load script|Parse Error:|Compile Error:") {
        Write-Host ""
        Write-Host "[ERROR] Godot reported script errors on launch (see $RunLog):" -ForegroundColor Red
        Get-Content $RunLog | Where-Object { $_ -match "ERROR:|at:|res://|NetworkManager" } | Select-Object -First 25 | ForEach-Object {
            Write-Host "  $_" -ForegroundColor Yellow
        }
        Read-Host "Press Enter to exit"
        exit 1
    }
}

Write-Host "Game launched! You can close this window anytime." -ForegroundColor Cyan
Start-Sleep -Seconds 1
exit 0
