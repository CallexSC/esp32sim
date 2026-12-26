# Windows PowerShell 5.1 or PowerShell 7 from the repository root. Start from the unchanged wavy-boot.ps1 image.
param([Parameter(Mandatory)][string]$Flash, [string]$Python = 'py')
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/wavy-process.ps1"
$fixture = Get-Content -Raw tools/wavy-rc1.json | ConvertFrom-Json
if ((Get-FileHash -LiteralPath $Flash).Hash -ne $fixture.flashSha256) { throw 'Expected a fresh RC1 image' }
$dir = (New-Item -ItemType Directory "target/wavy/persistence/$([guid]::NewGuid())").FullName
Write-Output "Persistence $dir"
$common = @('--board','waveshare-touch-lcd-3.49','--boot','rom','--console','usb',
            '--rom','web/wasm/fw/esp32s3_rev0_rom.elf')
$setup = 'tools/wavy-set-time.txt'
# Stop after opening Date & Time to inspect the saved clock format without editing.
Get-Content $setup -First 6 | Set-Content "$dir/read.txt" -Encoding ascii

function Invoke-WavyRestart($name, $seconds, $valid, [string[]]$extra) {
    $log = "$dir/$name.log"
    Invoke-WavyProcess $dir $name 'target/release/esp32sim.exe' ($common + @('--max-seconds',"$seconds",'--tft-png',"$dir/$name.png") + $extra)
    $lines = Get-Content -LiteralPath $log,"$dir/$name.stderr.log"
    if (@($lines -match '^ESP-ROM:').Count -ne 1 -or !($lines -match "\[RTC\] valid=$valid\b") -or
        $lines -match 'settings:|Guru Meditation|panicked') { throw "Unexpected boot in $log" }
    if ((Get-FileHash -LiteralPath "$dir/$name.png").Hash -ne $fixture.screenshots.$name) {
        throw "$name screenshot differs from the accepted guest display"
    }
    $lines -match '\[RTC\]|RTC synchronized|mount failed'
}

$disk = "$dir/flash.bin"
$clock = "$dir/battery.rtc"
Invoke-WavyRestart set 14 0 @('--flash-image',$Flash,'--flash-file',$disk,'--rtc-file',$clock,'--script',$setup)
if (!(Select-String 'RTC synchronized' -Path "$dir/set.log","$dir/set.stderr.log")) { throw 'Manual setup failed' }
Copy-Item $disk "$dir/set.bin"
Copy-Item $clock "$dir/set.rtc"
Invoke-WavyRestart resume 10 1 @('--flash-file',$disk,'--rtc-file',$clock,'--script',"$dir/read.txt")
Copy-Item $disk "$dir/resume.bin"
Copy-Item $clock "$dir/resume.rtc"
Invoke-WavyRestart again 10 1 @('--flash-file',$disk,'--rtc-file',$clock)
if (Select-String 'esp_littlefs:' -Path "$dir/again.log","$dir/again.stderr.log") { throw 'Unexpected third-boot mount error' }
Invoke-WavyRestart flashOnly 5 0 @('--flash-image',"$dir/set.bin")
Copy-Item "$dir/set.rtc" "$dir/only.rtc"
Invoke-WavyRestart rtcOnly 5 0 @('--flash-image',$Flash,'--rtc-file',"$dir/only.rtc")
Invoke-WavyProcess $dir verify $Python @('tools/wavy-verify.py', $Flash, $dir)
Get-Content -LiteralPath "$dir/verify.log"
Get-ChildItem $dir -File | Get-FileHash | Select-Object Hash,Path
