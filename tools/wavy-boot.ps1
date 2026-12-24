# Run from the esp32sim root after cargo build --release --bin esp32sim.
param(
    [Parameter(Mandatory)][string]$Package,
    [string]$Python = 'py',
    [string]$Simulator = 'target/release/esp32sim.exe'
)
$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Force target/wavy | Out-Null
& $Python tools/wavy-flash.py $Package target/wavy/flash.bin
if ($LASTEXITCODE) { throw 'RC1 image verification failed' }

$common = @('--board','waveshare-touch-lcd-3.49','--boot','rom',
            '--rom','web/wasm/fw/esp32s3_rev0_rom.elf','--flash-image','target/wavy/flash.bin',
            '--pwm','42','--pwm','8','--adc','4')
function Invoke-WavyRun($name, $seconds, [string[]]$extra) {
    $log = "target/wavy/$name.log"
    $png = "target/wavy/$name.png"
    & $Simulator @common --max-seconds $seconds --tft-png $png @extra *> $log
    if ($LASTEXITCODE) { throw "Run failed, see $log" }
    $lines = Get-Content $log
    if ($name -ne 'early' -and !($lines -match 'pstotal=8388608')) { throw "Missing PSRAM result in $log" }
    foreach ($pattern in @('board v2 te=18', 'firmware=v2\.0\.3-126-g7134d85',
                            'GPIO42: [0-9.]+ Hz', 'on=true sleeping=false te=true')) {
        if (!($lines -match $pattern)) { throw "Missing $pattern in $log" }
    }
    if ($lines -match 'display: (flush timeout|stuck)|Guru Meditation|panicked') { throw "Fault in $log" }
    $lines -match '^\[touch349\]'
    (Get-FileHash $png).Hash
}

Invoke-WavyRun early '1.2' @()
Invoke-WavyRun startup '2.5' @('--debug','spi')
Invoke-WavyRun plain '10' @()
Invoke-WavyRun swipe '10' @('--script','tools/wavy-touch.txt')
if ((Select-String '^\[spi3\] transfer tx=11008 ' target/wavy/startup.log).Count -ne 480) {
    throw 'Unexpected DMA chain count'
}
if (!(Select-String 'contact_reports=[1-9]' target/wavy/swipe.log) -or
    !(Select-String 'contact_reports=0' target/wavy/plain.log) -or
    (Get-FileHash target/wavy/plain.png).Hash -eq (Get-FileHash target/wavy/swipe.png).Hash) {
    throw 'Expected a visible response to the swipe'
}
