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
