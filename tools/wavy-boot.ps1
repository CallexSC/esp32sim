# Run from the esp32sim root after cargo build --release --bin esp32sim.
param(
    [Parameter(Mandatory)][string]$Package,
    [string]$Python = 'py',
    [string]$Simulator = 'target/release/esp32sim.exe',
    [string]$Fixture = "tools/wavy-rc1.json"
)
$ErrorActionPreference = 'Stop'
$run = (New-Item -ItemType Directory -Path "target/wavy/$([guid]::NewGuid())").FullName
Write-Output "Artifacts $run"

function Invoke-WavyProcess($name, $exe, [string[]]$arguments) {
    $out = "$run\$name.log"
    $err = "$run\$name.stderr.log"
    Write-Output "$out`n$err"
    # Direct file redirection avoids PowerShell's native stderr error records.
    # All arguments here are switches, values or file paths (no trailing slash).
    $quoted = foreach ($arg in $arguments) {
        if ($arg.Contains('"') -or $arg.EndsWith('\')) { throw "Invalid argument $arg" }
        '"' + $arg + '"'
    }
    $process = Start-Process -FilePath $exe -ArgumentList $quoted -NoNewWindow -Wait -PassThru `
        -RedirectStandardOutput $out -RedirectStandardError $err
    if ($process.ExitCode -ne 0) {
        throw "$name exited with code $($process.ExitCode). See $out and $err"
    }
    if (!(Get-Item -LiteralPath $out).Length) { throw "Empty log $out" }
}

$expected = Get-Content -Raw -LiteralPath $Fixture | ConvertFrom-Json
$flash = "$run\flash.bin"
Invoke-WavyProcess load $Python @('tools/wavy-flash.py', $Package, $flash, '--fixture', $Fixture)
Get-Content -LiteralPath "$run\load.log"
if ((Get-FileHash -LiteralPath $flash).Hash -ne $expected.flashSha256) { throw "Bad flash $flash" }
Write-Output $flash

$common = @('--board','waveshare-touch-lcd-3.49','--boot','rom','--console','usb',
            '--rom','web/wasm/fw/esp32s3_rev0_rom.elf','--flash-image',$flash,
            '--pwm','42','--pwm','8','--adc','4')
function Invoke-WavyRun($name, $seconds, [string[]]$extra) {
    $log = "$run\$name.log"
    $stderr = "$run\$name.stderr.log"
    $png = "$run\$name.png"
    Invoke-WavyProcess $name $Simulator ($common + @('--max-seconds',$seconds,'--tft-png',$png) + $extra)
    $lines = Get-Content -LiteralPath $log,$stderr
    if (@($lines -match '^ESP-ROM:').Count -ne 1) { throw "Expected one ROM boot in $log" }
    if ($name -ne 'early' -and !($lines -match 'pstotal=8388608\b')) { throw "Missing PSRAM result in $log" }
    $version = [regex]::Escape($expected.version)
    foreach ($pattern in @('touch349: board v2 te=18\b', "firmware=$version(\s|$)",
                            'GPIO42: [0-9.]+ Hz', 'on=true sleeping=false te=true')) {
        if (!($lines -match $pattern)) { throw "Missing $pattern in $log or $stderr" }
    }
    if ($lines -match 'display: (flush timeout|stuck)|Guru Meditation|panicked') { throw "Fault in $log or $stderr" }
    $lines -match '^\[touch349\]'
    Write-Output "$png $((Get-FileHash -LiteralPath $png).Hash)"
}

Invoke-WavyRun early '1.2' @()
Invoke-WavyRun startup '2.5' @('--debug','spi')
Invoke-WavyRun plain '10' @()
Invoke-WavyRun swipe '10' @('--script','tools/wavy-touch.txt')
if (@(Select-String '^\[spi3\] transfer tx=11008 ' "$run\startup.stderr.log").Count -ne 480) {
    throw 'Unexpected DMA chain count'
}
if (!(Select-String 'contact_reports=[1-9]' "$run\swipe.stderr.log") -or
    !(Select-String 'contact_reports=0\b' "$run\plain.stderr.log")) {
    throw 'Unexpected touch report counts'
}
Invoke-WavyProcess captures $Python @('tools/wavy-captures.py', $run)
Get-Content -LiteralPath "$run\captures.log"
