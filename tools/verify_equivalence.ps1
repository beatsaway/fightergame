# Compares stock OpenLF2 with the reskinned build under identical inputs and RNG seed.
# Both runs use the test-only trace-bootstrap decorator to enter the same local Versus match.
$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..')
$workspace = Resolve-Path (Join-Path $root '..')
$exe = Join-Path $workspace 'OpenLF2\openlf2.exe'
$installer = Join-Path $workspace 'OpenLF2-main\LF2_v2.0a.exe'
$reskin = Join-Path $root 'mods\prism-reskin'
$bootstrap = Join-Path $root 'tests\trace-bootstrap'
$trace = ',*4,r*34,c*3,,*20,c*3,,*28,u*3,,*90'

function Invoke-Trace([string]$tag, [string]$mods) {
    $config = Join-Path $env:TEMP ('prism-parity-' + $tag)
    if (Test-Path -LiteralPath $config) { Remove-Item -LiteralPath $config -Recurse -Force }
    $out = Join-Path $env:TEMP ('prism-parity-' + $tag + '-out.txt')
    $err = Join-Path $env:TEMP ('prism-parity-' + $tag + '-err.txt')
    $arguments = '--headless --seed 42 --installer "{0}" --config-dir "{1}" {2} --input-trace "{3}"' -f $installer, $config, $mods, $trace
    $process = Start-Process -FilePath $exe -ArgumentList $arguments -Wait -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
    if ($process.ExitCode -ne 0) { throw "$tag OpenLF2 exited $($process.ExitCode): $((Get-Content -LiteralPath $err -Tail 8) -join ' | ')" }
    return @(Get-Content -LiteralPath $out | Where-Object { $_ -notmatch '^Indexed ' })
}

$stock = Invoke-Trace 'stock' ('--mod "' + $bootstrap + '"')
$reskinned = Invoke-Trace 'reskin' ('--mod "' + $reskin + '" --mod "' + $bootstrap + '"')
$difference = Compare-Object $stock $reskinned
if ($difference) {
    $difference | Format-List
    throw 'Gameplay trace differed between stock OpenLF2 and the reskin.'
}
Write-Host 'IDENTICAL: stock OpenLF2 and reskinned OpenLF2 produced the same local-match state/action trace.'
Write-Host 'Trace: 189 Lua frames; Davis + Firzen, items, projectiles and RNG seed 42.'
