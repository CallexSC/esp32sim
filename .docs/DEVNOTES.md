# Virtual Wavy — Round 1

## Checkout and inputs

Local branch waveshare-349 began clean at 7b6559d7c727f5fff016cb89bc402ec668623d4d, also local main, origin/main, origin/waveshare-349 and upstream/main at inspection. Origin is CallexSC/esp32sim, upstream mikroverk/esp32sim. Open PR list checked before adding the model. No competing AXS or Touch349 model identified. No push, device access or firmware changes. Read-only Phosphor christmas-2026 source inspected with git show at 7134d858b3adf13ff285afb1412578ae2b5eb2f9. Use git describe --tags for v2.0.3-126-g7134d85. RC1 itself prints that exact version. See [hardware contract](WAVESHARE_TOUCH349_HARDWARE.md).

Local milestones are ac93155b (Windows-only lint issue, gate two test helpers with their Unix callers), 8ae70a95 (AXS/DCS and tests), 729f8432 (board, stationary IMU fixture, CLI and tests). This note and tools capture the reproduction checkpoint. No bus, interrupt mapping, execution policy or shared per-tick change. No goldens updated.

Christmas-GM-RC1.zip is 3,549,912 bytes, SHA-256 DFF24E01F507D8CA2C0E6CAF2197D6A0A962EF58A11E7AE50B80F51ED1938117. The helper verifies firmware.json component sizes and hashes, the binary partition entries against the manifest and the resulting image digest. It does not authenticate signatures. No unit-specific data is needed.

| File | Offset | Bytes | SHA-256 |
|---|---|---:|---|
| firmware.ino.bootloader.bin | 0x0000 | 19968 | 84bb365666003b051f564d04380d0cf5d9d85c420ddafe9fc863071b49e49bfc |
| firmware.ino.partitions.bin | 0x8000 | 3072 | 37a892ce917cc09c676a2fe235f5cbe09ef7ced3eea2d8e8bfa922a49f54ee13 |
| boot_app0.bin | 0xe000 | 8192 | f94c5d786a7a8fab06ac5d10e33bf37711a6697636dc037559ea19cc410a17f0 |
| firmware.ino.bin | 0x10000 | 2268464 | 184d7f55f1dad413f4febe179162359d1d58ea86c13f03d6c0ad53baa60411e7 |
| firmware.ino.app1.bin (verified only) | 0x490000 | 2268464 | 184d7f55f1dad413f4febe179162359d1d58ea86c13f03d6c0ad53baa60411e7 |
| assets.bin | 0x910000 | 1275184 | 57e9069293dae441290ff25b9e95725df9502fb29d2bab60cc1dc9aee5c0f86b |

The fresh-v1 plan selects bootloader, table, selector, app0 and assets. firmware/partitions.csv matches the two 0x480000 slots and 0x600000 assets partition. Leave app1, nvs at 0x9000, ffat at 0xf10000 and secure_nvs at 0xff0000 erased. Image size 16,777,216, SHA-256 1034d3effb4076e515014450b1b9f2ddec1596ecaeb842d9be4449a8adabc7e1. S3 ROM esp32s3_rev0_rom.elf SHA-256 C0CE0F338D1DE1BDC6EFBEF1591779A2A42C1AB7D759D3C6AE8AE63A7DD34CFD.

## PowerShell 7 from esp32sim

Use the local package and the existing ROM. Python 3 standard library only. Pass -Python with an interpreter path if the py launcher is unavailable. Each run loads a fresh copy. The harness overwrites target/wavy captures. Keep firmware, raw traces and artwork local.

```powershell
rustup update stable
rustup target add wasm32-unknown-unknown
cargo build --release --bin esp32sim
if ($LASTEXITCODE) { throw 'build failed' }
./tools/wavy-boot.ps1 -Package ../phosphor/CHRISTMASMAGIC/Christmas-GM-RC1.zip
```

For just one boot after assembling the image, omit --script for the control. Use --max-seconds 1.2 for the notice, 2.5 with --debug spi for the transfer trace. Each wall duration depends on host load.

```powershell
New-Item -ItemType Directory -Force target/wavy | Out-Null
py -3 tools/wavy-flash.py ../phosphor/CHRISTMASMAGIC/Christmas-GM-RC1.zip target/wavy/flash.bin
if ($LASTEXITCODE) { throw 'image verification failed' }
./target/release/esp32sim.exe --board waveshare-touch-lcd-3.49 --boot rom --rom web/wasm/fw/esp32s3_rev0_rom.elf --flash-image target/wavy/flash.bin --max-seconds 10 --pwm 42 --pwm 8 --adc 4 --script tools/wavy-touch.txt --tft-png target/wavy/swipe.png *> target/wavy/swipe.log
Get-Content target/wavy/swipe.log
```

## Acceptance and evidence

All screenshots are unmodified native CLI PNG output. Local files in target/wavy use matching .log and .png stems. Early and startup are independent boots. Plain and swipe differ only in input and output filenames. No RTC seed or synthetic battery stimulus was required.

| Stem | Virtual seconds | RAMWR starts | Pixels | PNG SHA-256 |
|---|---:|---:|---:|---|
| early | 1.2 | 8 | 880640 | 2AF287163095170E304A2BE283492F06E9EFC94960766CA67FA79D6C190D8FF6 |
| startup | 2.5 | 24 | 2641920 | 942E5B17C7AD88BB55F9FEA62C5A72C8492624DE94FCA89A1EEF951B2744449E |
| plain | 10 | 54 | 5944320 | FCBAB571BCDCAE7501F1DF991817B0FC0BC88C038D75F2B067BC99FE99BFB0A1 |
| swipe | 10 | 82 | 9026560 | 8B450AE32471E5FB526F2DCE4E751FBB651B46BB7C87100F71BB009C54B55F8A |

| Check | Result | Observation |
|---|---|---|
| A1 Display | PASS | Window, partial pixels, opaque header-shaped data, sleep, inversion, channel order |
| A2 Touch | PASS | Repeated START, four corners, center, held movement and release |
| A3 Geometry | PASS | All 110080 positions compared across 20 chunks |
| A4 TE | PASS | 18 timestamped edges in 150 ms, disable and reset |
| A5 Existing devices and boards | PASS | Library tests compared with baseline, separate workspace limitations below |
| B1 Selectable | PASS | Native CLI and factory |
| B2 Memory | PASS | CLI test and guest allocation diagnostics |
| B3 Buses | PASS | RTC calendar rollover, IMU ID and stationary sample, expander and touch |
| B4 Panel and input | PASS | SPI3 and I2C1 in firmware run |
| B5 Physical inputs | PASS | Named BOOT/PWR levels and key edges at board interface. No physical hardware used |
| C1 Boot | PASS | ROM POWERON, entry 0x403c88b8, firmware reset_reason=1, 78 assets |
| C2 PSRAM | PASS | pstotal=8388608, phase 1 free 7390176, DMA free 86004 |
| C3 Display init | PASS | SPI3 trace, panel awake and on, pixels received |
| C4 Rev1.1 | PASS | touch349: board v2 te=18, GPIO42 duty 21.09%, no GPIO8 PWM |
| C5 Genuine frame | PASS | Phosphor Starting... at 1.2 s |
| C6 Startup progression | PASS | Notice gives way to clock with alarm hint at 2.5 s |
| C7 Setup | PASS | TIME UNSET – SETTINGS at 10 s, RTC valid=0 |
| C8 Touch | PASS | 8.10–8.40 s left swipe, 9 contact reports versus 0, Nightride FM stopped screen |

At 2.5 s the trace includes 24 RAMWR, 456 RAMWRC, 480 complete 11,008-byte transfers and 1,929 SPI3 transactions including nine initialization transactions. At 10 s the control has 4,329 transactions and the swipe 6,569. This is consistent with the guest reusing both DMA buffers and advancing through its completion waits. No flush timeout, stuck restart, watchdog or panic observed. The model commits SPI3 immediately. No claim about physical bus duration or individual ISR latency. The ROM banner and early errors occur twice in combined output. One application boot line per run. At 2,400,000,000 cycles the control reports 545144 exceptions and 56672 interrupts, swipe 558086 and 57176. These are aggregate emulator counters, not a count of crashes.

Local raw logs in capture order, standard release binary at 729f8432. Each PNG is 330505 bytes. Log hashes include host-dependent paths and run durations. Paths, register dumps and bus payloads omitted from Git. No measurement values edited.

| Log | Bytes | Core 0 + core 1 instructions | SHA-256 |
|---|---:|---|---|
| early.log | 3435 | 31120921 + 78764376 | 40998554CC3F7F80F8460DC55ED7E7D347C7CDE60458DD51D3BB66D5FEA27C85 |
| startup.log | 1156308 | 49829999 + 116396012 | 8E4ABF4B05BFB8FFBEEE9C559F656897CF1554C8462F51A918E5218B187F3D79 |
| plain.log | 4938 | 119712038 + 195783426 | 906BECBC2915E8EB05221705F484EE829E0CCA1609B58FB96941C0DFE5FAD65B |
| swipe.log | 5099 | 119764542 + 251096310 | 6C12EA03956E2BD06AB9E1F34F2453502D8D36087251B3FA328C9050642615D9 |

Selected plain.log lines in order

```text
rst:0x1 (POWERON),boot:0xf (SPI_FAST_FLASH_BOOT)
entry 0x403c88b8
touch349: board v2 te=18
assets: 78 items, 1275184 bytes, version v2.0.3-126-g7134
E (759) esp_littlefs: mount failed,  (-84)
motion: QMI8658 on
E (1927) vfs_fat_sdmmc: sdmmc_card_init failed (0x107).
[913][ERROR][AUD] radio codec unavailable
[931][INFO][SYS] boot reset_reason=1 v2=1 firmware=v2.0.3-126-g7134d85
[931][DEBUG][MEM] phase=1 inttotal=279928 pstotal=8388608 pslargest=7340020 dmamin=86004
[1289][DEBUG][RTC] valid=0 stored_offset=0
[1289][INFO][AUD] audio init ready=0
[1317][INFO][NET] profiles=0 active=-1
```

Fresh LittleFS first mount reports -84 on erased ffat. gadget/Settings.cpp has a blank-partition format path. Persistent remount is untested. SD init reports 0x107 with no card. Codec unavailable and audio ready=0 are expected with no codec. I2S0 still counts 436113 frames at 48 kHz by 10 s. EXIO driven highs settle at 0x42. ADC4 reads raw zero. LEDC reports 22786.458 Hz despite a requested 50 kHz. Only pin selection and duty observation are verified. No Wi-Fi credentials or full device backups were used.

## Additional input check

firmware/src/hw/adc_bsp.cpp and .h select ADC1 channel 3, 12 bits, 12 dB and a 3:1 divider. An explicitly synthetic raw value of 1600 produced 4458 mV and 100% in RC1. After two button inputs the captured screen said SWIPE TO UNLOCK. This combined test cannot establish each button's separate UI effect. The seeded RTC still produced valid=0. firmware/src/hw/RtcCalendar.h requires its marker and shifted weekday, and firmware/src/core/net.cpp requires a stored rtcV2 witness. Erased NVS has no such witness. Leave both checks intact.

```powershell
'3.0 press boot 150','4.0 press pwr 150' | Set-Content -Encoding ascii target/wavy/keys.txt
./target/release/esp32sim.exe --board waveshare-touch-lcd-3.49 --boot rom --rom web/wasm/fw/esp32s3_rev0_rom.elf --flash-image target/wavy/flash.bin --max-seconds 5 --rtc-epoch 1798113600 --pwm 42 --adc-raw 4=1600 --adc 4 --script target/wavy/keys.txt --tft-png target/wavy/keys.png *> target/wavy/keys.log
```

## Verification record

Windows x86_64 MSVC. Rust updated from 1.97.1 to stable 1.101.0 (4fe83d837). Initial baseline build overlapped the update and lost its old libstd. The first test invocation overlapped source edits and was discarded. Baseline rerun on an isolated git archive of 7b6559d7 with release LTO disabled passed the CLI build and all 194 S3 library tests. The sandbox produced 33 esp-soc failures including socket and filesystem access. With normal host access baseline esp-soc passed 699 and failed only nat::tests::udp_datagrams_over_the_mtu_are_dropped_both_ways at nat/tests.rs:956, actual (1,1) expected (1,2).

```powershell
$env:ESP32SIM_ROM_DIR="$PWD/web/wasm/fw"
cargo build --release --bin esp32sim
cargo clippy --workspace --all-targets -- -D warnings
cargo clippy --release --target wasm32-unknown-unknown -p esp32sim-wasm --features jit-tests -- -D warnings
node tools/check-evidence-privacy.mjs
git diff --check 7b6559d7
```

Standard release CLI and both Clippy checks passed. Cargo emits an existing manifest warning about esp32sim-wasm-jit. Windows Clippy initially rejected two unused Unix test helpers. Their cfg now matches their callers. Privacy scan passed. No firmware assets or raw evidence committed.

The original full-LTO workspace invocation was stopped during compilation after the board changed. Reproduction of the final tests below uses a separate build directory and disables LTO to reduce Windows linking time. This differs from full CI. Initially only the local S3 ROM was available. The first socket run passed nine tests and lacked the classic ROM for the tenth. The retry used the Espressif 20260528 archive verified against tools/fetch-rom-elfs.sh. No complete multi-target CI pass claimed.

```powershell
$env:ESP32SIM_ROM_DIR="$PWD/web/wasm/fw"
$env:CARGO_TARGET_DIR="$PWD/target/wavy/native"
$env:CARGO_PROFILE_RELEASE_LTO='false'
cargo test --release --workspace -- --include-ignored --skip external_
cargo test --release --no-fail-fast -p esp-soc -p esp32s3 --lib -- --include-ignored --skip external_
cargo test --release -p esp32s3 --test waveshare_amoled175 --test stopwatch --test bare_board_clock -- --include-ignored --skip external_
$ErrorActionPreference='Stop'
$env:ESP32SIM_ROM_DIR="$PWD/target/wavy/roms"
New-Item -ItemType Directory -Force $env:ESP32SIM_ROM_DIR | Out-Null
Invoke-WebRequest https://github.com/espressif/esp-rom-elfs/releases/download/20260528/esp-rom-elfs-20260528.tar.gz -OutFile target/wavy/rom.tar.gz
if ((Get-FileHash target/wavy/rom.tar.gz).Hash -ne 'caa463d3cbef2430a5a35847c1d9f2f152403b17a802050927ff60c8da54fe46') { throw 'ROM archive mismatch' }
tar -xf target/wavy/rom.tar.gz -C $env:ESP32SIM_ROM_DIR
cargo test --release --no-fail-fast -p esp32sim --lib --test socket_board -- --include-ignored --skip external_
$env:CARGO_TARGET_DIR=$null
$env:CARGO_PROFILE_RELEASE_LTO=$null
```

Workspace stopped on the same UDP assertion. esp-soc passed 702 including all three new panel tests. S3 passed 196 including both board tests. The existing Waveshare AMOLED, Stopwatch and bare board suites passed 30, 6 and 1 respectively. The new CLI memory/RTC test passed independently. The CLI library and socket retry passed 67 and 10 tests respectively.

## Continuation

Start Round 2 from the four-run script and compare the PNG hashes before changing anything. First isolate the GPIO42 LEDC clock discrepancy using timer source and divider readback. Test persistent virtual flash across format and restart. Then consider a board-specific codec register model, SD image integration and browser board selection. Check the RTC marker path through ordinary guest setup. Keep the CPU, Wi-Fi, media and physical power work separate. The Windows UDP assertion remains a baseline issue for independent triage.

## Round 2A — Windows tooling and package verification

These instructions supersede the Round 1 harness paths, dependencies and redirection examples above. Baseline eb313232, loader bb22c9d0, harness and tests 916308f6. No firmware, hardware or emulator changes. Reused the Round 1 release executable (SHA-256 17104BA330AA07C6162581420859DB457B774D4174460876BAA2D16BA6AFA8D1), ROM and unchanged ZIP identified above.

### Supported input

Run from the repository root. The standalone loader uses Python 3 standard library only. Supply a trusted ZIP containing firmware.json, kind firmware, schemaVersion 1, with a hardware entry for ESP32-S3-Touch-LCD-3.49, ESP32-S3 and flashBytes 16777216. Exactly one full fresh-v1 plan selects bootloader, table, selector, app0 and assets. Six distinct components including app1 each specify role, filename, byte offset, size and lowercase sha256. All are checked, including the unused app1. No signature authentication or verification of executable semantics. Keep images and logs local.

The board format fixes bootloader at zero below the table and a 3072-byte table at 0x8000. tableSha256 must agree. Each ordered layout record (name, type, subtype, offset, size, flags) must match its binary entry, followed by the MD5 record and erased padding. Partitions begin at or above 0x9000, sector aligned, ordered, disjoint and in flash. Apps begin on 64 KiB boundaries. Required unflagged partitions are otadata (1/0, selector), app0 (0/16), app1 (0/17) and assets (1/64). Their entries determine component starts and capacities. Other partitions and app1 remain erased. Use the first command below for a different compatible package. The separate regression harness defaults to tools/wavy-rc1.json, pinning package ID, version, ZIP and flash hashes. A different -Fixture must supply those four fields and meet the same boot, display and swipe contract.

~~~powershell
$python = (Get-Command python.exe).Source  # or supply a full Python executable path
$zip = '../phosphor/CHRISTMASMAGIC/Christmas-GM-RC1.zip'
New-Item -ItemType Directory -Force target/wavy | Out-Null
& $python tools/wavy-flash.py $zip target/wavy/standalone.bin
if ($LASTEXITCODE) { throw 'Package validation failed' }
# Harness and Python tests also need Pillow (tested with Python 3.14 and Pillow 13).
& $python -c "import PIL"
if ($LASTEXITCODE) { throw 'Install Pillow in the selected Python environment' }
foreach ($shell in 'powershell.exe','pwsh.exe') {
    & $shell -NoProfile -ExecutionPolicy Bypass -File tools/wavy-boot.ps1 -Package $zip -Python $python
    if ($LASTEXITCODE) { throw "$shell verification failed" }
}
# Intentional negative test. Python rejects the simulator switch --board with code 2.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/wavy-boot.ps1 -Package $zip -Python $python -Simulator $python
if ($LASTEXITCODE -eq 0) { throw 'Missed native failure' }
$env:TEMP = $env:TMP = "$PWD\target\wavy"
& $python tools/test-wavy.py -v
if ($LASTEXITCODE) { throw 'Tool tests failed' }
$env:CARGO_TARGET_DIR="$PWD/target/wavy/native"
$env:CARGO_PROFILE_RELEASE_LTO='false'
$env:ESP32SIM_ROM_DIR="$PWD/target/wavy/roms"
cargo test --release -p esp-soc -p esp32s3 -p esp32sim --lib -- touch349 axs15231b --include-ignored --skip external_
~~~

### Findings and results

The prior early.log was empty alongside an existing PNG. Native stderr redirection through PowerShell could terminate the script before checking the exit code. Start-Process now redirects each stream to a separate file and waits for exit. Each invocation prints absolute paths under a newly created target/wavy/<GUID> directory. Guest output is in NAME.log and emulator diagnostics in NAME.stderr.log. Empty stderr is normal for successful Python steps. Keep the two streams separate when diagnosing failures. Old directories are retained and can consume disk space.

The S3 console drain in esp32s3/src/soc.rs exposes USB and UART0 separately. Repeating the following probe with the Round 1 image showed one ROM banner and one LittleFS corrupted-pair message on each port. USB also carried the application diagnostics. The combined console explained the duplicate messages. The harness selects USB explicitly, preserving repeated messages within that stream. Other CLI uses retain their existing defaults.

~~~powershell
foreach ($port in 'usb','uart0') {
    ./target/release/esp32sim.exe --board waveshare-touch-lcd-3.49 --boot rom --rom web/wasm/fw/esp32s3_rev0_rom.elf --flash-image target/wavy/standalone.bin --console $port --max-seconds 3
    if ($LASTEXITCODE) { throw "$port probe failed" }
}
~~~

Windows PowerShell 5.1 and PowerShell 7.7.0 each passed all four runs. Each reproduced the 16 MiB image hash above, a single ROM banner per boot, firmware board v2 te=18 (Rev1.1 detected by guest), the pinned version, and pstotal=8388608 on the longer runs. Startup had 480 transfers of 11008 bytes. Pillow verified and decoded all eight 640×172 PNGs. Both sets matched the corresponding Round 1 hashes. Visual inspection of the 7.7 control and swipe showed TIME UNSET – SETTINGS and Nightride FM respectively, with zero and nine contact reports. Both negative simulator runs reported native code 2 and preserved the diagnostic. The 5.1 wrapper exited 1.

Eight Python tests passed including a synthetic non-bootable package with changed identity, bytes and relocated partitions, malformed inputs, missing, truncated and wrong-size captures. Initial sandbox temporary-file access failed, resolved by setting both TEMP and TMP as above. Six filtered release tests passed (three AXS, two S3 board, one CLI). No full CI rerun. Initial erased LittleFS, unavailable SD and codec messages remain visible. No persistence, LEDC or other Round 2B work.

## Round 2B — GPIO42 frequency

Baseline b3535dbf, regression 2df7e440. Same RC1 ZIP, flash and S3 ROM hashes as Round 1. The app descriptor at flash 0x10090 reads v5.5.5. At Phosphor 7134d85, firmware/src/boards/touch349/Touch349Board.cpp, initBacklight and setDuty select low-speed channel 1, timer 3, 8 bits, RC_FAST, 50,000 Hz and active-low brightness. The calls do not check for success. The following evidence comes from guest register readback.

### Calibration and divider

The [S3 LEDC guide](https://docs.espressif.com/projects/esp-idf/en/v5.5.5/esp32s3/api-reference/peripherals/ledc.html) lists 80 MHz APB, 40 MHz XTAL and approximately 20 MHz RC_FAST with internal calibration. The more specific v5.5.5 [S3 clock definitions](https://github.com/espressif/esp-idf/blob/v5.5.5/components/soc/esp32s3/include/soc/clk_tree_defs.h) give SOC_CLK_RC_FAST_FREQ_APPROX = 17,500,000, the fixed oscillator already used by the simulator. The actual oscillator varies on silicon. Classic ESP32 has separate high/low banks, different timer fields and a nominal 8.5 MHz RC source (esp32/src/ledc.rs). Its selection rules do not apply here.

- In esp-periph/src/timg.rs, TimerGroup::read always divided by RTC_SLOW_HZ (150 kHz), even for RTC_CAL_8MD256 = 1. See IDF v5.5.5 [rtc.h](https://github.com/espressif/esp-idf/blob/v5.5.5/components/esp_hw_support/port/esp32s3/include/soc/rtc.h) and [timer_group_reg.h](https://github.com/espressif/esp-idf/blob/v5.5.5/components/soc/esp32s3/register/soc/timer_group_reg.h). TIMG0 0x6001f068 = 0x0064a000, MAX[30:16] = 100, ready, CLK_SEL[14:13] = 1. At 0x6001f06c, VALUE[31:7] was floor(100 × 40 MHz / 150 kHz) = 26,666. Interpreted as a measurement of RC_FAST/256 this implies about 38.4 MHz.
- Only S3 groups opt into the corrected selector 1. Count floor(100 × 40,000,000 × 256 / 17,500,000) = 58,514. Keep the 256 in the numerator to avoid truncating the source. This implies about 17,500,085 Hz before software rounding. Instant ready, other selectors, clock gates and scheduler behavior are unchanged. No new oscillator drift, calibration latency or timeout model.
- [ledc_calculate_divisor](https://github.com/espressif/esp-idf/blob/v5.5.5/components/esp_driver_ledc/src/ledc.c) rounds source × 256 / (request × 2^resolution) to nearest. With 8 bits the raw Q10.8 divider goes from 768 to 350 (3 to 1.3671875). Expected effective frequency = 17,500,000 × 256 / (350 × 256) = 50,000 Hz exactly in this model. Adjacent codes are approximately 50,143 and 49,858 Hz. The exact match need not hold on hardware.
- [ledc_reg.h](https://github.com/espressif/esp-idf/blob/v5.5.5/components/soc/esp32s3/register/soc/ledc_reg.h) and [ledc_ll.h](https://github.com/espressif/esp-idf/blob/v5.5.5/components/hal/esp32s3/include/hal/ledc_ll.h) define the source, timer and duty fields. GPIO42 routes channel 1, CONF0 = 7 enables output and selects timer 3. Duty 0x360 / 16 = 54 high counts of 256 (21.09375%). The CLI reads latched state via esp32s3/src/soc.rs pwm_output and esp-periph/src/ledc.rs channel_wave, independent of host timing. A test checks the first wrap after 1,600 APB ticks. This is a register-derived observation, not an edge capture or a light measurement.

### Observed 10-second swipe

| Register or observation | Before | After |
|---|---|---|
| TIMG0 0x6001f06c | 0x00341500 | 0x00724900 |
| LEDC clock 0x600190d0 | 2 | 2 |
| Timer 3 0x600190b8, divider [21:4], resolution [3:0] | 0x3008 | 0x15e8 |
| Channel 1 0x60019014 / 1c / 24 | 7 / 0x360 / 0x360 | unchanged |
| GPIO42 | 22,786.458 Hz, 21.09% | 50,000.000 Hz, 21.09% |
| Instructions core 0 / 1 | 119764542 / 251096310 | unchanged |

Round 2A harness passed on unchanged RC1. All four fresh boots identified board v2 te=18, reported 50,000.000 Hz and 21.09% on GPIO42 and no supported PWM on GPIO8. Longer runs reported 8,388,608 bytes PSRAM. All four decoded 640×172 PNG hashes matched the Round 1 table above. Startup had 480 transfers of 11,008 bytes. Plain and swipe reproduced the control and navigation screens with 0 and 9 contact reports. No observed regression within this coverage.

### Checkpoint and reproduction

Correction 0503e67b. For the failing checkpoint use 2df7e440 with the test environment below and `cargo test --release --no-fail-fast -p esp-periph -p esp32s3 --lib -- ledc_rc_fast_calibration s3_timer_three`. The S3 calibration assertion failed with 26,666 vs 58,514. The independent PWM test already passed for APB, XTAL and RC_FAST with integer and fractional dividers, 8/10-bit resolution and wrap-boundary duty checks. After correction all 43 filtered library tests passed (21 esp-periph, 3 esp-soc, 13 classic, 4 S3, 2 CLI), plus 12 PWM integration tests (2 C3, 5 C6, 5 S3). Used separate no-LTO release tests, then standard native fat-LTO release build (2m38s, SHA-256 DEC64ECD6530464659FCEF4DFF4495BE1DA529EE0A632D1CB9D7175BAEF4B980). No full CI or hardware run.

PowerShell 7 from the repository root with the local Python 3.14 and Pillow 13 installation. Use the same probe on the baseline executable for comparison. The original before.log requested extra adjacent words. Local evidence under target/wavy/r2b includes red.log, green.log, pwm.log, build.log, before.log, after.log and harness.log. The captures and per-run logs are in the harness output directory. No raw captures committed.

~~~powershell
$env:ESP32SIM_ROM_DIR="$PWD/target/wavy/roms"
$env:CARGO_TARGET_DIR="$PWD/target/wavy/native"
$env:CARGO_PROFILE_RELEASE_LTO='false'
cargo test --release --no-fail-fast -p esp-periph -p esp32s3 -p esp32 -p esp32sim -p esp-soc --lib -- ledc pwm timg use_xtal touch349 axs15231b --include-ignored --skip external_
if ($LASTEXITCODE) { throw 'Library tests failed' }
cargo test --release --no-fail-fast -p esp32s3 -p esp32c3 -p esp32c6 --test pwm -- --include-ignored --skip external_
if ($LASTEXITCODE) { throw 'PWM integration failed' }
$env:CARGO_TARGET_DIR=$null
$env:CARGO_PROFILE_RELEASE_LTO=$null
cargo build --release --bin esp32sim
if ($LASTEXITCODE) { throw 'Build failed' }
$python="$HOME/AppData/Local/Python/pythoncore-3.14-64/python.exe"
$lines = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/wavy-boot.ps1 -Package ../phosphor/CHRISTMASMAGIC/Christmas-GM-RC1.zip -Python $python
if ($LASTEXITCODE -ne 0 -or $lines[0] -notmatch '^Artifacts ') { throw 'Boot harness failed' }
$run = $lines[0] -replace '^Artifacts ', ''
. ./tools/wavy-process.ps1
Invoke-WavyProcess $run probe 'target/release/esp32sim.exe' @('--board','waveshare-touch-lcd-3.49','--boot','rom','--rom','web/wasm/fw/esp32s3_rev0_rom.elf','--flash-image',"$run/flash.bin",'--console','usb','--max-seconds','10','--script','tools/wavy-touch.txt','--pwm','42','--pwm','8','--peek','0x60019014,5','--peek','0x600190b8,1','--peek','0x600190d0,1','--peek','0x6001f068,2')
Select-String -Path "$run/probe.stderr.log" -Pattern '^60019|^6001f|^\[pwm\]'
$expected=Get-Content -Raw tools/wavy-rc1.json | ConvertFrom-Json
foreach ($name in 'early','startup','plain','swipe') {
    $sha=(Get-FileHash "$run/$name.png").Hash
    if ($sha -ne $expected.screenshots.$name) { throw "$name differs" }
    "$name $sha"
    Select-String -Path "$run/$name.stderr.log" -Pattern '^\[pwm\]|^\[touch349\]' | ForEach-Object { $_.Line }
}
~~~

### Round 2A backlog only

Move remaining firmware-specific verification expectations into regression fixtures. Tighten deterministic touch-count assertions. Pin Python tooling dependencies. Introduce optional evidence retention and cleanup. Avoid repeated package reads.

### Round 2B review backlog (deferred)

- R2B-F01 — Add explicit TIMG1 calibration regression coverage alongside TIMG0.
- R2B-F02 — Replace unrestricted DEVNOTES screenshot hash searches with explicit scenario-to-baseline comparisons.
- R2B-F03 — Explicitly check the acceptance harness exit status before subsequent register probes in the reproduction procedure.

## Round 2C — persistent flash, LittleFS, NVS and RTC

Clean waveshare-349 at 5f3edad7. Round One Assessment R1-F03 and R1-F04 called for a real format, write, restart and remount, then manual clock setup and retention through the guest's own checks. Same package, ROM and fresh image as Round 1. No browser integration, firmware changes, hardware or network provisioning.

### What survives a restart

EX236 already supplies atomic native flash persistence. Seed an absent --flash-file once from --flash-image. Reuse just the file on later boots. A pre-change 14 s touch run with the Round 2B executable and --flash-out produced setup.bin. A 10 s restart on a copy (cold.bin) displayed 12 HOUR but logged valid=0 despite the NVS witness. The virtual PCF85063 survives an SoC reset, but a new process constructs a fresh chip. Flash does not hold its register bank. Seeding an epoch alone also leaves out the guest's RAM marker and weekday convention.

2495e0d7 adds a PCF85063 snapshot and board access on the two existing S3 boards with that part. 01b9ae34 adds native --rtc-file. An absent file starts at power-on. At exit the existing atomic writer saves 42 bytes (ASCII PCF85063, little-endian u64 clock Hz and cycles to next tick, then 18 register bytes). Zero remaining cycles denotes STOP. A running clock advances with virtual cycles only. Restore checks size, type, rate, masks, divider and calendar before mutation. The file holds committed device state, excluding in-flight I2C traffic. Keep flash and RTC paths distinct and dedicated to one writer. Each replacement is atomic independently. Preserve matched copies of both files between runs. There is no two-file transaction, checksum, wall-time catch-up or browser file storage.

At Phosphor 7134d85, gadget/Settings.cpp rescueOldSettings tries a read-only legacy volume at 0x610000 while fsmove/done is absent. This explains the -84 on erased legacy media. mountSettings checks the actual ffat range (0xF10000, 0xE0000 bytes) for all FF before formatting. begin returns before setting done when no settings exist to load. After a successful save, loading that file on the second boot allows the marker commit. The old Round 1 attribution of -84 to the current volume was incorrect. No flash model fix or suppression of diagnostics was needed.

The touch fixture opens Settings from the bottom edge, selects Date & Time, toggles the clock format, opens Set Time, increments minutes, reviews and applies. hw/RtcCalendar.h requires the marker 0x5A and a weekday shifted by three. core/net.cpp also requires rlcd/rtcV2 = 0x55544332. No marker, witness or calendar is injected by the emulator.

### Final implementation and evidence

Final executable sources at 01b9ae34, restart fixture at 0d6be6cd. The documentation-only checkpoint immediately following 0d6be6cd closes Round 2C. Use `git log -1 --format=%H --grep="^Record Round 2C retention"` for its ID. No changes to the Round 2A harness or goldens.

- 69 library tests passed (21 peripheral, 27 SoC, 13 classic, 4 S3, 4 CLI), 12 PWM and 8 flash_file integrations passed. This includes the prior 55. The 16 PCF85063 tests also passed separately. Malformed input, epoch conflict, flash alias and unsupported board each exited 2. Malformed input remained unchanged.
- Standard native release 2m16s, SHA-256 18FDD747F98D3A4E9F8F3A249FB7908A6A1BD7F7376D94834D69ED4686B9BA93. Wasm release with jit-tests 1m23s, SHA-256 C2545097A0CA8D4E557030CD67AF610DFF7F23C56A8C9C5A047F262B670868CD. Compile coverage only for Wasm. No workspace CI or Clippy.
- Unchanged RC1 harness passed. v2.0.3-126-g7134d85, v2 te=18, 8,388,608 bytes PSRAM on longer runs. All four GPIO42 observations 50,000.000 Hz at 21.09% high (54/256 = 21.09375% per Round 2B, active low), GPIO8 without supported PWM. All four 640×172 PNG files byte-identical to Round 2B. Startup 480 transfers, plain/swipe 0/9 reports. Swipe instructions 119764542 + 251096310.
- Local target/wavy/r2c contains rtc, lib, pwm, flash, build, wasm, harness, persistence and measured logs, measure.py and acceptance/ copies. Original harness directory target/wavy/b3428d3f-6c5f-47a4-bc2e-0c1ad5414f00. Restart directory target/wavy/r2c/d4da8832-ae10-48b0-a33b-aa74b217a661. Generated files stay local.

| Process | Guest observation | Saved RTC UTC on 2026-01-01 | Non-FF NVS bytes |
|---|---|---|---:|
| set, 14 s | valid=0, RTC synchronized at guest 11933 ms | 12:01:02 | 2355 |
| resume, 10 s | valid=1, 12 HOUR visible, done key appears | 12:01:12 | 2379 |
| again, 10 s | valid=1, RTC source visible, no LittleFS errors | 12:01:22 | 2379 |
| flashOnly, 5 s | valid=0 without battery state | fresh chip | — |
| rtcOnly, 5 s | valid=0 without saved NVS | copy of set.rtc at start | — |

The first two boots reported the legacy -84. Current ffat held 3436 non-FF bytes including littlefs, settings.txt and h24=0. Its SHA-256 stayed 3f8bab6027f5c5e90496a4137198275c8116dabca4abef203cbe15ba09b39193. NVS contained rtcV2 with little-endian 32 43 54 55. All bytes outside NVS and ffat matched fresh flash. set.bin matched the pre-change setup.bin exactly (fe82d51ed81ba05a5040191906da1efb92db8ac4188f0110e455c2a1fe40a209). resume.bin and final flash.bin were identical (20306e8a54da62f9a5eec2392a70ed87d2312daa813f8c95e905ff07657b263a).

### PowerShell 7 reproduction

Use the existing local ROMs and Python with Pillow. The restart fixture checks guest logs. Inspect resume.png and again.png for format and source. Compare set.bin, resume.bin and flash.bin across the ranges above and inspect register bytes 3..10 starting at file offset 27 in set.rtc, resume.rtc and battery.rtc. For the flash-only baseline use the Round 2B executable, common arguments from tools/wavy-persistence.ps1, --flash-image on the fresh file, --flash-out setup.bin, --script tools/wavy-set-time.txt and --max-seconds 14. Boot a copy via --flash-file for 10 seconds with the first six script lines.

~~~powershell
Set-Location "$HOME/repos/esp32sim"
$ErrorActionPreference = 'Stop'
$env:ESP32SIM_ROM_DIR="$PWD/target/wavy/roms"
$env:CARGO_TARGET_DIR="$PWD/target/wavy/native"
$env:CARGO_PROFILE_RELEASE_LTO='false'
New-Item -ItemType Directory -Force target/tmp | Out-Null
$env:TEMP=$env:TMP="$PWD/target/tmp"
cargo test --release --no-fail-fast -p esp-periph -p esp32s3 -p esp32 -p esp32sim -p esp-soc --lib -- ledc pwm timg use_xtal touch349 axs15231b pcf85063 rtc_file rtc_epoch flash:: --include-ignored --skip external_
if ($LASTEXITCODE) { throw 'Library tests failed' }
cargo test --release --no-fail-fast -p esp32s3 -p esp32c3 -p esp32c6 --test pwm -- --include-ignored --skip external_
if ($LASTEXITCODE) { throw 'PWM tests failed' }
cargo test --release -p esp32sim --test flash_file -- --include-ignored --skip external_
if ($LASTEXITCODE) { throw 'Flash tests failed' }
$env:CARGO_TARGET_DIR=$null
$env:CARGO_PROFILE_RELEASE_LTO=$null
cargo build --release --bin esp32sim
if ($LASTEXITCODE) { throw 'Native build failed' }
cargo build --release --target wasm32-unknown-unknown -p esp32sim-wasm --features jit-tests
if ($LASTEXITCODE) { throw 'Wasm build failed' }
$python="$HOME/AppData/Local/Python/pythoncore-3.14-64/python.exe"
$lines = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/wavy-boot.ps1 -Package ../phosphor/CHRISTMASMAGIC/Christmas-GM-RC1.zip -Python $python
if ($LASTEXITCODE -ne 0 -or $lines[0] -notmatch '^Artifacts ') { throw 'Boot harness failed' }
$run=$lines[0] -replace '^Artifacts ',''
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/wavy-persistence.ps1 -Flash "$run/flash.bin" -Python $python
if ($LASTEXITCODE) { throw 'Persistence failed' }
~~~

### Round 2C — independent acceptance and review (2026-12-24)

Accepted with deferred review findings at c7ed310f2e23a9e69f8ba4f3a9a48c91ce447c42. Branch waveshare-349 was clean and 14 commits ahead of origin at independent checkout verification. Round 2C comprises 2495e0d7, 01b9ae34, 0d6be6cd and c7ed310f (10 files, 264 insertions, 4 deletions). No firmware changes, hardware access or remote pushes reported. No Round 2D implementation started.

Independent Windows PowerShell 5.1.26100.9711 reproduction confirmed all 89 focused tests (69 library, 12 PWM, 8 flash_file), both release build commands and both executable/Wasm hashes above. All four fresh RC1 screenshot hashes matched their established scenario baselines. Wasm coverage remains compilation-only; full workspace CI and Clippy were not rerun. The build commands reused existing build artifacts.

Independent fresh acceptance evidence: `target/wavy/01c4f764-362c-44eb-ad20-7d02aebc5a70`. Independent successful persistence evidence: `target/wavy/r2c/0e3e8904-2879-465a-91a1-e869bbedc82a`.

| Scenario | Independent result |
|---|---|
| set | PASS: valid=0, then RTC synchronized at guest 11933 ms |
| resume | PASS: valid=1 |
| again | PASS: valid=1, no LittleFS mount error |
| flashOnly | PASS: valid=0 |
| rtcOnly | PASS: valid=0 |

Legacy LittleFS -84 appeared on set, resume and both negative controls, as expected. The independent hash output included FE82D51ED81BA05A5040191906DA1EFB92DB8AC4188F0110E455C2A1FE40A209 once and 20306E8A54DA62F9A5EEC2392A70ED87D2312DAA813F8C95E905FF07657B263A twice, matching the original setup and retained flash evidence. Paths were truncated in the console table, so individual file attribution and partition-level measurements were not independently repeated. Restored clock-format and RTC-source screenshots were not independently visually inspected in this review.

### Windows PowerShell 5.1 reproduction workaround (verified)

The Round 2C script explicitly requires PowerShell 7. On the independent host, pwsh was unavailable through PATH. The script resets ErrorActionPreference to Stop, so changing the caller preference alone does not help. Native stderr redirection via `*>` raised NativeCommandError on the informational ROM-loaded message and interrupted the persistence harness and manual reproduction. This is a tooling failure, not evidence of an emulator regression. The same class of issue was addressed in Round 2A using Start-Process and separate streams.

Historical workaround retired in Round 2D. See b064db62 for the original reproduction. Use the checked-in harness below with either PowerShell version.

### Round 2C review backlog (deferred)

- **R2C-F01 — Low, confirmed:** Windows PowerShell 5.1 reproduction compatibility. Apply the established Round 2A native process handling pattern to tools/wavy-persistence.ps1 and documented manual/probe commands. Preserve exit-code checks, guest diagnostics and artifact validation. Verify on both PowerShell versions. The temporary workaround above is not a permanent source fix.
- **R2C-F02 — Medium, potential file-safety defect:** Review RTC persistence path collision protection in cli/src/lib.rs. Existing checks cover flash_file and flash_out; review flash_image and other input/output paths. Canonical path comparisons alone may miss hard-link identity. Check existing-file identity where practical, reject unsafe aliases before mutation and add regression tests, including malformed inputs and preservation of original files. No actual corruption reproduced; prioritize this finding before wider distribution.
- **R2C-F03 — Low, coverage gap:** Add firmware-independent native RTC integration tests for creation, restoration, malformed snapshot rejection without mutation, argument/path conflicts, RTC-only persistence and graceful termination. Existing device and CLI unit tests plus RC1 harness are useful but do not replace generic executable lifecycle coverage.
- **R2C-F04 — Low, acceptance automation:** Strengthen tools/wavy-persistence.ps1 to assert expected artifact existence, flash hash relationships, unchanged regions outside NVS/ffat, retained settings, RTC progression and migration completion. Verify the restored format and RTC source where deterministic evidence permits. Keep checks tied to the selected fixture, not emulator runtime hardcoding.

The three deferred Round 2B findings remain open: R2B-F01 (explicit TIMG1 calibration regression), R2B-F02 (scenario-specific baseline hash comparisons), R2B-F03 (explicit harness exit-status check). Address the seven findings together in a later corrective round, prioritizing file safety. Existing Round 2A backlog remains intact.

### Disposition and continuation

No blocking failure observed within demonstrated acceptance coverage. Independent source-review findings are not claims of reproduced edge-case failures. Keep the 42-byte snapshot format, guest-controlled validation and generic board integration intact unless a demonstrated correction requires change. Retain the documented limitations: virtual time pauses between launches; no host wall-clock catch-up, snapshot checksum, combined flash/RTC transaction, concurrent writer coordination or in-flight I2C retention; persistence is native-only. Consider optional wall-clock catch-up for interactive use while retaining deterministic virtual-time mode for tests. Browser integration, SD storage, codec/audio, battery and motion work remain separate backlog items.

Last reported five-hour allowance was 8% (25% user-reported start, 17 percentage points consumed, 2% mandatory reserve). Independent reproduction used local commands without further Codex implementation. Stop at this checkpoint pending the next explicitly authorized round.

## Round 2D — native persistence safety and acceptance

Start b064db62 after independent acceptance. Tests 871e03c8, PowerShell 60d4b8be, storage 623d130d, acceptance 12eb3a11, final executable sources 08ca6895. The following documentation commit closes the round.

- R2C-F02. The old check missed an RTC hard link to a flash input (the original executable failed the distinct-file diagnostic test). No original-file corruption reproduced. Canonical existing names and Windows volume/index or Unix device/inode identify files. For absent names compare canonical parent and leaf, folding case and trailing spaces/dots on Windows. Reject unresolved links. Check RTC, flash file and flash output against each other, firmware and auxiliary files including ROMs, scripts, SD, traces and captures. Protect flash input from output aliases even without persistence. Exclusive temp creation prevents preflight or save from truncating or cleaning up a pre-existing temp. No multi-file transaction, concurrent path-change defense or general checker for arbitrary pairs of unrelated diagnostics. Local ordinary files are the tested scope.
- R2C-F03. Synthetic S3 app loops in SRAM. Check new 42-byte PCF85063 state, restoration by identical virtual divider deltas, instruction limit, unmatched exit condition, timeout, malformed lengths/header and alias preservation before output. Translated blocks can overshoot an instruction limit, so compare two equal runs. Windows sandbox denied hard-link creation, then tests ran outside it. Unix link and SIGTERM tests were not run here. Windows has no handled signal save. No wall-clock catch-up or injected markers.
- R2C-F01/F04. Shared Start-Process helper checks exit codes, retains separate streams and unique directories. Python checks complete flash digests, unchanged ranges outside NVS [0x9000,0xe000) and ffat [0xf10000,0xff0000), settings, guest witness, migration and RTC calendar/phase. The fixture pins actual Round 2C PNGs from b3428d3f-6c5f-47a4-bc2e-0c1ad5414f00 and d4da8832-ae10-48b0-a33b-aa74b217a661, including both negative controls. Manual semantic review remains necessary for any intentional baseline change.
- R2B-F01/F02/F03. Both S3 TIMGs count 58,514 for 100 divided RC_FAST cycles. No timing change. Scenario-specific SHA-256 checks in tools/wavy-rc1.json replace document searches. The checked shell exit precedes path extraction and probes. Negative tests rejected Python as simulator (native code 2) and the startup baseline substituted for early.
- Deferred power work requires firmware-independent activity counters for virtual CPU cycles, idle/sleep and power states, memory, display updates/bytes, active-low PWM, peripheral, audio and network activity. Host CPU usage cannot establish electrical consumption. Require physical calibration and a documented model before estimating mW, mAh or runtime. Other hardware limits and later rounds remain as above.

### Reproduce Round 2D

Use existing local ROMs, stable Rust 1.101.0, Python with Pillow and the two shells. Supply the actual pwsh.exe path when absent from PATH. Run in PowerShell 7 from the repository root. Create target/wavy/r2d for local logs. See the corrected Round 2B block for the optional probe after a successful harness.

~~~powershell
New-Item -ItemType Directory -Force target/tmp,target/wavy/r2d | Out-Null
$env:TEMP=$env:TMP="$PWD/target/tmp"
$env:ESP32SIM_ROM_DIR="$PWD/target/wavy/roms"
$env:CARGO_TARGET_DIR="$PWD/target/wavy/native"
$env:CARGO_PROFILE_RELEASE_LTO='false'
cargo test --release --no-fail-fast -p esp-periph -p esp32s3 -p esp32 -p esp32sim -p esp-soc --lib -- ledc pwm timg use_xtal touch349 axs15231b pcf85063 rtc_file rtc_epoch flash:: --include-ignored --skip external_ *> target/wavy/r2d/lib.log
if ($LASTEXITCODE) {throw 'lib'}
cargo test --release --no-fail-fast -p esp32s3 -p esp32c3 -p esp32c6 --test pwm -- --include-ignored --skip external_ *> target/wavy/r2d/pwm.log
if ($LASTEXITCODE) {throw 'pwm'}
cargo test --release -p esp32sim --test rtc_file --test flash_file --no-fail-fast -- --include-ignored --skip external_ *> target/wavy/r2d/files3.log
if ($LASTEXITCODE) {throw 'files'}
$env:CARGO_TARGET_DIR=$env:CARGO_PROFILE_RELEASE_LTO=$null
cargo clippy --workspace --all-targets -- -D warnings
if ($LASTEXITCODE) {throw 'native lint'}
cargo clippy --release --target wasm32-unknown-unknown -p esp32sim-wasm --features jit-tests -- -D warnings
if ($LASTEXITCODE) {throw 'wasm lint'}
cargo build --release --bin esp32sim
if ($LASTEXITCODE) {throw 'release'}
node tools/check-evidence-privacy.mjs
if ($LASTEXITCODE) {throw 'privacy'}
$ErrorActionPreference='Stop'
$python="$HOME/AppData/Local/Python/pythoncore-3.14-64/python.exe"
$zip='../phosphor/CHRISTMASMAGIC/Christmas-GM-RC1.zip'
$lines = & pwsh.exe -NoProfile -ExecutionPolicy Bypass -File tools/wavy-boot.ps1 -Package $zip -Python $python
if ($LASTEXITCODE -ne 0 -or $lines[0] -notmatch '^Artifacts ') { throw 'Boot harness failed' }
$lines | Set-Content target/wavy/r2d/final-boot.log
$run=$lines[0].Substring(10)
foreach ($shell in 'powershell.exe','pwsh.exe') {
    & $shell -NoProfile -ExecutionPolicy Bypass -File tools/wavy-persistence.ps1 -Flash "$run/flash.bin" -Python $python > "target/wavy/r2d/final-$shell.log"
    if ($LASTEXITCODE) { throw "$shell persistence failed" }
}
& $python tools/test-wavy.py -v
if ($LASTEXITCODE) {throw 'python'}
~~~

### Verification record

Windows x64, Windows PowerShell 5.1.26100.9711 and pwsh 7.7.0. Under target/wavy/r2d, lib.log (69), pwm.log (12), files3.log (8 flash + 5 RTC including common helpers), python.log (8) passed. Local anonymous Windows junction to a real subdirectory with clock/CLOCK absent was rejected before creation. Windows file symlink creation needed unavailable administrator privileges. Both Clippy commands passed (existing unused esp32sim-wasm-jit manifest warning). Privacy scan passed 2550 evidence files including 22 gzip. Reviewed the diff from b064db62. No full workspace CI, no UDP investigation. Earlier local failures in before.log and files.log include sandbox hard-link denial, a mismatched phase-test budget, a missing flag in an error and a --pcap prerequisite. Fixed the tests and restored flag context without changing existing assertions.

Windows PowerShell 5.1 four-run evidence under target/wavy/70a08974-8583-4810-aa6f-4c599c13dea2, persistence/7554254a-d37c-43c6-80a1-903b17593038 (5.1) and persistence/741a1fbf-1836-4cef-a2a3-ef4835662900 (7) passed before the additional flash-input protection. Inspected resume.png (12 HOUR) and again.png (RTC). The final release rebuild encountered a Windows file lock while acceptance was active, then retried after exit.

Final native release SHA-256 080CCE038C41E03658F2379318AEE77BC27F595DB76CAA0A8812169E6D53CE0D (retry.log). PowerShell 7 four-run harness target/wavy/cbb2d0cb-5b13-4da8-87de-0829863185ef passed before probe. Unchanged RC1 version, package and flash, four exact PNGs, v2 te=18, 8,388,608 bytes PSRAM on longer boots, 480 startup transfers, 0/9 plain/swipe contacts, swipe 119764542 + 251096310 instructions. Probe TIMG0 result 00724900, timer 000015e8, GPIO42 50000.000 Hz at 21.09% high and no supported GPIO8 PWM.

Both final five-run sequences passed under target/wavy/persistence/6e6dc082-7be7-49f8-9d2a-d51f400116c3 (5.1) and 1d24cafd-ffc4-4f22-a7c2-1271885d194c (7). Same Round 2C set, resume and final hashes, outside regions unchanged, h24=0, migration done on resume, no third-boot mount error, RTC 12:01:02 / :12 / :22 and isolated RTC :07. Guest valid 0/1/1/0/0. Visual hashes match individually. Offline negative checks on disposable copies rejected one-bit changes to set.bin at 0xe000, resume.bin at 0x9010 and battery.rtc at byte 28.

## Round 3A — interactive Virtual Wavy

Start 722dc565 (Round 2D verified checkpoint). Browser implementation 4d73235b, regression tests 96596962, followed by this documentation checkpoint. Live account readings at the start of 2D and the 3A gate were respectively 99/100 and 69/95 percent remaining (five hours/week).

The existing S3 Wasm factory calls esp32s3::board::make_board. Reuse its SPI panel, touch, RTC and peripheral state. web/emu.js offers local whole-flash load kind 5, locked 16/8 MiB choices, optional local ROM ELF or the existing site S3 ROM and USB console. File size and bootloader header checks (Arduino 3.3.12 S3 libs, IDF 5.5.5 bootloader_support/include/esp_app_format.h) catch obvious mistakes. They do not authenticate files or validate all partitions. Use trusted inputs. Keep the existing loader for ZIP assembly and validation, avoiding a second package implementation. No bundled firmware, uploads or new ROM distribution.

web/run.html uses existing RGB565 frames, rotation and pointer mapping. The bezel is outside the interactive rectangle. BOOT drives the active-low GPIO0 input, PWR uses PowerInput::Key on GPIO16. Buttons accept pointer holds, Enter or Space and clear on exit/cancel/blur. Pause parks the current worker loop, resume adjusts its wall-time origin. Reset uses the existing ROM restart message and current in-memory flash. End session deletes the machine. Boot creates another from chosen files. Browser state is volatile. Power-key delivery does not model a power cut. No timing experiment, hardware contract change, SD, codec playback, provisioning, battery model or browser persistence.

### Reproduce locally

PowerShell from the checkout with existing dependencies. These settings follow tools/wasm-build.sh and tools/wasm-rustflags.sh. Scope them to this shell. Use a fresh shell for native builds. The S3 ELF must be supplied locally in web/wasm/fw or selected in Configure. Use the Round 2D fresh image or assemble another as below.

~~~powershell
$ErrorActionPreference='Stop'
New-Item -ItemType Directory -Force target/tmp,target/wavy/r3a | Out-Null
$python="$HOME/AppData/Local/Python/pythoncore-3.14-64/python.exe"
& $python tools/wavy-flash.py ../phosphor/CHRISTMASMAGIC/Christmas-GM-RC1.zip target/wavy/r3a/flash.bin --fixture tools/wavy-rc1.json
if ($LASTEXITCODE) {throw 'fixture'}
$env:TEMP=$env:TMP="$PWD/target/tmp"
$env:RUSTFLAGS='-Cllvm-args=-inline-threshold=2000'
$env:CARGO_PROFILE_RELEASE_DEBUG='0'
$env:CARGO_PROFILE_RELEASE_STRIP='debuginfo'
cargo build --release --target wasm32-unknown-unknown -p esp32sim-wasm
if ($LASTEXITCODE) {throw 'Wasm build failed'}
Copy-Item target/wasm32-unknown-unknown/release/esp32sim_wasm.wasm web/wasm/esp32sim.wasm
node tools/check-wasm-sections.mjs web/wasm/esp32sim.wasm
if ($LASTEXITCODE) {throw 'sections'}
node --test tools/wavy-ui-test.mjs tools/cardputer-input-test.mjs tools/touch-input-test.mjs tools/stopwatch-ui-test.mjs tools/amoled175-ui-test.mjs tools/wroom32-ui-test.mjs tools/webble-adapter.test.mjs tools/webble-worker.test.mjs tools/gpio-trace-ui-test.mjs tools/display-state-ui-test.mjs tools/display-rotate-ui-test.mjs
if ($LASTEXITCODE) {throw 'UI'}
node wasm/tests/timing-api.mjs web/wasm/esp32sim.wasm
if ($LASTEXITCODE) {throw 'timing ABI'}
$node="$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe"
& $node tools/wasm-test.mjs hello
if ($LASTEXITCODE) {throw 'hello'}
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\VirtualWavy.ps1 -NoBrowser
~~~

Open http://127.0.0.1:8790/run.html?wasm&touchTrace and choose Waveshare Touch LCD 3.49 Rev1.1. Confirm a short file fails, then select the assembled flash and Boot. Watch USB for ESP-ROM, board v2 te=18, firmware and pstotal=8388608. At about 8 guest seconds drag left across the middle from x=515 through 320 to 105, with roughly 250 ms between points. Release. Narrow the viewport to 480 px and reverse the drag with touch. In GPIO trace record pins 0 and 16 and hold each key. Confirm low/high pairs. Pause, check virtual time stays fixed, resume, reset, check a second guest banner and end the session. Smoke test /run.html?wasm&fw=hello. Stop the loopback server with Ctrl+C.

### Local results

- Production Wasm 5,763,946 bytes SHA-256 CEDFCB6DE555D0AFBF75747391179C405775DC0E3FC62ECDD612D87A3EA86B0C. Section check passed (no DWARF, name retained). Timing ABI passed. JIT handoff and hello (127 console lines) passed with installed Node 24.24.0. PATH Node 24.18.0 printed both successes but exited -1073740791 with a libuv UV_HANDLE_CLOSING assertion. No Node installation or upstream harness shutdown change. Windows CRLF prevented the BLE worker test from stripping imports, fixed its fixture regex. All 72 UI tests passed including key cancellation, pending touch release, invalid headers, local loading and upstream controls. Evidence privacy passed (2550 files). No full CI claim.
- Real headless Edge 159.0.4402.78, loopback HTTP, isolated profile, CDP file selection and actual mouse, keyboard and emulated touch events. Local script target/wavy/r3a/browser.mjs (node target/wavy/r3a/browser.mjs on this checkout) and final evidence target/wavy/r3a/1798279263059/results.txt and PNGs. Keep profiles and raw evidence local. Earlier runs exposed a session-end scope error and label encoding issue, both corrected and rerun. No physical touchscreen validation.
- Invalid short file rejected. Unchanged RC1 flash from cbb2d0cb-5b13-4da8-87de-0829863185ef booted via esp32s3-20210327. Observed v2 te=18, v2.0.3-126-g7134d85, 8 MiB PSRAM, RTC valid=0. Native 640×172 guest-clock.png showed TIME UNSET, guest-swipe.png showed Nightride FM, after-touch.png returned to TIME UNSET. Mouse x=515/320/105 and scaled touch x=105/320/515 at y=86, including releases. Scaled rectangle 436.96875 × 117.4375. Repacking each browser and matching native plain/swipe/plain capture with (r>>3)<<11 | (g>>2)<<5 | (b>>3) gave zero differing pixels. RGB888 expansion differs by at most one per channel due to rounding.
- Trace low/high durations in virtual time were 301.1 ms BOOT, 312.2 ms PWR and 326.133 ms keyboard BOOT. Pause held 17.82 s for a 600 ms wall check, resume advanced to 18.42 s, reset increased firmware banner count 1 to 2, End session reported session ended. Upstream S3 hello booted in Edge. Native four-scenario rerun (Round 2D pwsh command) target/wavy/87f182c6-c064-4aa7-8544-472264c2fa58 passed unchanged. Next proposed round is 3B, pending separate authorization.

## Round 3A-F

Start 86292152. [Quick start](../VirtualWavy.md). Windows Python 3.14.6 served experiments.mjs as text/plain and Firefox refused the import. User verified explicit MIME mappings. The launcher owns these mappings locally and binds only IPv4 loopback.

User acceptance on Windows Firefox at 3A covered unchanged v2.0.3-126-g7134d85 boot, navigation, manual clock, startup presentation, screensaver settings/rendering, BOOT/PWR and diagnostics (16 MiB flash, 8 MiB PSRAM, 640 x 172). Beyond 13 billion instructions, roughly 50-100% real time depending on workload. Virtual vs physical LAB internal RAM 85.5% vs 89%, PSRAM 15.7% vs 14%. Physical Agenda deletion worked and reported PSRAM usage rose about one point. LAB had Wi-Fi, appointments, night dim and possibly different display/saver settings. Uncontrolled observations establish neither equivalence nor a leak.

Automated here with the exact Windows PowerShell -NoBrowser command above, Python 3.14.6. HTTP 200 for wasm/experiments.mjs and emu.js (application/javascript), wasm/esp32sim.wasm (application/wasm). PowerShell 7 duplicate bind rejected with port advice. Local Node Firefox BiDi driver target/wavy/fire.mjs, isolated profile, Round 3A flash.bin. RC1 guest banner and pstotal=8388608, 640 x 172 TIME UNSET to Nightride FM via mouse drag, End session and upstream hello restart countdown. Ctrl+C ended the launcher and port stopped responding. Default browser association not exercised.

## Round 3B

Storage and Wasm d6e47cf6, workbench and integrity checks 1adbcffc. [Quick start](../VirtualWavy.md). Use the 3A build above once to update old Wasm. On the prepared checkout run

~~~powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\VirtualWavy.ps1 -NoBrowser
~~~

Open the complete private URL printed at Ready. The bare URL in the historical 3A procedure still supports volatile Boot. Without -NoBrowser the launcher requests the default browser. A fresh random fragment authorizes storage for this process. The page removes it from the address bar. Keep terminal output private. The server requires matching Host, Origin and bearer on device POSTs, exposes only web for static files and disables request logging. Use trusted firmware, checkout, browser and a private local NTFS directory outside the repository. No protection against a hostile local account with filesystem access or concurrent external manipulation of the directory. Device files may contain secrets. Never publish them.

### Persistence and recovery

- web/wavy-devices.mjs separates asynchronous storage operations from engine controls. Only named devices use the adapter. The worker snapshots native guest_image (including patch reversal) and the existing 42-byte PCF85063 between turns. Save sends RTC, SHA-256 and changed 4 KiB sectors relative to the acknowledged image. Retry resends an outstanding checkpoint first. Autosave targets 30 seconds with ten-second polling. Background throttling or a crash can extend the loss window. Use End session for a paused final checkpoint and lease release. Reset uses the existing ROM restart. Power cycle saves, releases and constructs a new machine. No RAM snapshot.
- Under the selected root, Firmware/<SHA256> holds immutable flash.bin and manifest.json. Creation checks size, S3 boot header and table signature. These are structural checks only. Version comes from a known fixture hash when available. VirtualWavy/<name>/device.json contains schema 1, identity, board capacities, firmware reference, Unix seconds and hashes including a metadata checksum. lastBoot records the opening time on successful save. Persistent/<hash>.flash.bin and <hash>.rtc.bin are immutable within each device. Backups/previous.json refers to the previous blobs. Logs and Exports are reserved. No examples auto-created.
- File sync precedes publication via same-volume rename (Windows MoveFileExW with write-through). The current manifest is replaced last. Superseded backup blobs can then be removed. Interrupted writes can leave unused files. Stop the launcher, copy the entire root to a separate private folder and work on the copy. If the current generation is damaged, preserve device.json separately and copy Backups/previous.json over device.json. Relaunch with -StorageRoot pointing to the copy and check the guest. Corrupt references need restoration from trusted originals. Missing or damaged blobs fail closed. No automatic rollback or guarantee against media failure.
- One OS lock per root releases on process exit. Device leases use opaque tokens, monotonic expiry after 120 seconds without contact and rejection of replaced writers. If disconnected, keep the same launcher alive. A displaced or restarted session cannot commit outstanding changes. No unload save. Link checks assume the owner controls directory access.
- Running RTC uses guest cycles. On reopen add whole elapsed host seconds from last successful checkpoint, retaining divider phase and independent weekday. STOP and OS-invalid images do not advance offline. Backward host time, gaps above 366 days for running clocks and dates beyond 2099 block open. Check the host clock. Long absences beyond this limit require separate recovery. Native behavior unchanged.
- Deferred portable import/export, deletion, factory reset and firmware replacement. No browser database. No physical acceptance or full CI claim.

### Focused acceptance

Windows PowerShell 5.1 launcher command above with -StorageRoot pointing to disposable local temporary folders. Python 3.14.6. Wasm release 5,768,016 bytes SHA-256 752c5ae06d0fc1952d8398fa6f5157f5a93dae2b6ea889be5faaf406a0a2451e. Section and timing ABI passed. All 72 UI tests in the 3A command passed. Run the storage tests with the Python variable from 3A.

~~~powershell
& $python -B tools/test-wavy-store.py
~~~

Seven passed including simulated disk full at publication, stale lease, duplicate launcher lock, malformed metadata, corruption, hard link and deterministic calendar/clock cases. During development, injected permission failure at RC1 manifest publish preserved the previous tuple and a truncated RTC was rejected. Final launcher HTTP probes returned 403 without credentials and with foreign Origin, 409 for a second writer. No actual disk exhaustion, sudden power loss or junction fault injection.

Firefox headless WebDriver BiDi with fresh profiles, real file selection and pointer actions. Local drivers target/wavy/dev.mjs and fire.mjs and uncommitted PNG evidence only. Reproduce with the pinned 3A assembled image. Create First, Open, replay tools/wavy-set-time.txt coordinates, select Display, advance theme once, enable Snow at five minutes, select Personal then Startup and advance style once. Save and End session. Close browser and launcher. Relaunch with the same root. Open First. Final run showed RTC valid=1 and 03:01, C64-STYLE, Snow ON, PHOSPHOR SYSTEM with animation and greeting ON. Reset and Power cycle each produced another RC1 banner with valid=1 and C64 clock at 03:02. Second from same image showed TIME UNSET and valid=0. Distinct final flash hashes began 4589f141 and c8fccfdc, RTC hashes 22d69132 and 3778d576. Source and shared reference both retained the full 1034d3ef hash recorded above. Volatile Firefox RC1 boot, swipe, end and upstream S3 hello restart countdown rerun. Automated evidence only. No native baseline regeneration.


### Round 3B — independent manual acceptance (2026-12-26)

Reviewed checkpoint `00e15e38b0316483e0b674d89add512a7db29269` on `waveshare-349`. Implementation report recorded a clean working tree, 13 commits ahead of origin, before this documentation amendment. Manual testing used Windows and Firefox with the assembled Christmas Magic 2026 RC1 image. The following observations are independent of the automated acceptance results above.

| Check | Manual result | Observation |
|---|---|---|
| PowerShell launcher | PASS | Virtual Wavy starts via VirtualWavy.ps1. |
| Storage initialization | PASS | `%USERPROFILE%/Wavy` created with Firmware, VirtualWavy, Exports and .wavy.lock. Initially no device files existed. |
| Temporary boot | PASS | Guest boots and accepts settings; no persistent Save control is exposed. |
| Named device creation | PASS | LABWAVY created using Create from image and opened as a persistent device. |
| On-disk persistence | PASS | User confirmed stored virtual device files exist. |
| Save and reopen | PASS | Reopened LABWAVY retained its selected startup presentation, clock and other configured settings. |
| Browser refresh | FAIL (UX) | Reloading the page removes the persistent-device controls. |
| Visual consistency and discoverability | NEEDS WORK | Persistent controls are poorly styled and the distinction between Boot and Create/Open is not self-explanatory. |

Initial manual testing used the yellow Boot action rather than a named device. The missing Save control and empty storage subdirectories were consistent with volatile operation, not evidence of failed disk writes. Opening the complete private launcher URL and creating/opening LABWAVY resolved the immediate problem. Reloading the page independently reproduced the loss of persistence controls. The documented removal of the authorization fragment is consistent with this behavior; no additional security or session-lifecycle investigation was performed. Do not treat refresh as a supported way to resume a persistent session at this checkpoint.

Functional manual acceptance passed for the named-device save/reopen workflow. Product-level acceptance remains pending. Exact RTC elapsed-time accuracy, individual retained setting values, autosave timing, interrupted writes, simultaneous writers and recovery were not independently measured in this manual session. The automated results above remain separate evidence. No physical hardware or firmware changes were required for this acceptance.

### Round 3B review backlog — usability and session lifecycle (deferred)

- **R3B-F01 — High, confirmed UX defect:** Preserve or securely re-establish authorized local storage access on browser refresh. Define behavior for active leases, unsaved changes and launcher restart. Do not weaken loopback, Host, Origin or bearer validation, expose credentials in logs, or silently fall back to a volatile session. Add real-browser refresh and reconnect regression coverage.
- **R3B-F02 — Medium, confirmed usability defect:** Separate temporary firmware boot from persistent-device creation and opening. Provide an obvious device-management entry point, clear instructions, selected device identity and explicit session mode. Avoid requiring users to discover the workflow through trial and error.
- **R3B-F03 — Medium, confirmed visual defect:** Integrate device controls into the existing visual system. Normalize button, input and dropdown styling, spacing, alignment, hierarchy and responsive layout. Keep the existing emulator controls accessible by keyboard and pointer.
- **R3B-F04 — Medium, proposed improvement:** Display the active device name and save state (saved, unsaved, saving, failed or disconnected) in the running workbench. Distinguish manual save from autosave and communicate errors without claiming a successful checkpoint before acknowledgment.
- **R3B-F05 — Medium, proposed improvement:** Make session replacement and termination behavior explicit. Warn before discarding unsaved changes, preserve recoverable state where possible and test cancellation, failed saves and lease release. Do not promise unload saves or crash-proof persistence.

Prioritize these findings in the next authorized round before adding peripherals or expanding firmware functionality. Preserve the existing storage format, transactional guarantees, unchanged RC1 fixture and native screenshot baselines unless a demonstrated correction requires otherwise. Portable import/export, deletion, factory reset and firmware replacement remain deferred; no new implementation is implied by this review.

### Disposition and usage checkpoint

Implementation report: five-hour allowance 30% to 5% remaining (25 percentage points consumed); weekly allowance 89% to 85% remaining. Both mandatory reserves preserved. User confirmed 5% five-hour remaining after manual acceptance. Stop implementation at this checkpoint. Documentation amendment only; commit and remote push remain user-controlled. Keep private launcher URLs, device state, firmware images and raw local evidence out of Git.
