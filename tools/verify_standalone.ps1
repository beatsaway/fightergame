# Reproducible standalone check: runs PrismRiot.exe from this repository with
# bundled gameplay data and the generated reskin assets. It deliberately uses
# a fresh empty config directory so no installer, OpenLF2 copy or downloaded
# game data from the developer machine can participate.
$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..')
$exe = Join-Path $root 'PrismRiot\PrismRiot.exe'
$gameData = Join-Path $root 'game-data'
$reskin = Join-Path $root 'mods\prism-reskin'
$bootstrap = Join-Path $root 'tests\trace-bootstrap'
$config = Join-Path $env:TEMP 'prism-standalone-verify'
if (Test-Path -LiteralPath $config) { Remove-Item -LiteralPath $config -Recurse -Force }
$out = Join-Path $env:TEMP 'prism-standalone-verify-out.txt'
$err = Join-Path $env:TEMP 'prism-standalone-verify-err.txt'
$trace = ',*4,r*34,c*3,,*20,c*3,,*28,u*3,,*90'
$arguments = '--headless --seed 42 --game-data "{0}" --config-dir "{1}" --mod "{2}" --mod "{3}" --input-trace "{4}"' -f $gameData, $config, $reskin, $bootstrap, $trace
$process = Start-Process -FilePath $exe -WorkingDirectory (Split-Path -Parent $exe) -ArgumentList $arguments -Wait -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
if ($process.ExitCode -ne 0) { throw "PrismRiot.exe exited $($process.ExitCode): $((Get-Content -LiteralPath $err -Tail 10) -join ' | ')" }
$stderr = Get-Content -LiteralPath $err
if ($stderr -notcontains 'opening bundled Prism Riot gameplay data') { throw 'The standalone bundled gameplay-data loader was not used.' }
if ($stderr | Where-Object { $_ -match 'installer|locat.*LF2' }) { throw 'The run tried to locate or download an LF2 installer.' }
$lines = @(Get-Content -LiteralPath $out)
$state = $lines | Where-Object { $_ -match '^screen=match ' } | Select-Object -Last 1
if ($state -notmatch '^screen=match frame=189 background=7 camera=353 ' -or $state -notmatch 'item0\{id=11 ' -or $state -notmatch 'item4\{id=51 ') {
    throw "Unexpected standalone game state: $state"
}
Write-Host 'STANDALONE PASS: no installer/OpenLF2 lookup; bundled game-data + generated reskin assets produced the expected 189-frame match state.'
Write-Host "Files indexed: $((Get-ChildItem -LiteralPath $gameData -Recurse -File).Count) bundled gameplay files."
