# Waveshare ESP32-S3-Touch-LCD-3.49 Rev1.1

The [Waveshare V2 pin table](https://docs.waveshare.com/ESP32-S3-Touch-LCD-3.49) is the wiring reference. The earlier V1 table on the same page shows GPIO21 reset and GPIO8 light. The firmware calls Rev1.1 V2. RC1 firmware.json identifies Rev1.1, ESP32-S3 revision 0.2 and 16 MiB flash. The established PSRAM configuration is 8 MiB OPI. The S3 model exposes that capacity through its existing mode registers. Flash uses the normal quad-capable part, ROM boot in DIO.

Firmware paths below refer to Phosphor 7134d858b3adf13ff285afb1412578ae2b5eb2f9 under firmware/src/boards/touch349 unless qualified. Inspect with `git -C ../phosphor show 7134d85:firmware/src/boards/touch349/Touch349Board.cpp`.

| Circuit | RC1 wiring and behavior | Implementation boundary |
|---|---|---|
| AXS15231B | SPI3 mode 3, 40 MHz, QSPI CS9 CLK10 D0..3 GPIO11..14, TE21, reset EXIO5 | Host 3 selects the only panel. No pin validation or analog timing. |
| Light | EXIO1 enable, GPIO42 active-low LEDC low-speed channel 1, timer 3, 8 bits, RC_FAST, requested 50 kHz | Backlight.h maps 0% to 256 and 100% to 0. Inspect high duty with --pwm 42. Framebuffer omits brightness and rail gating. |
| Main I2C0 | SDA47 SCL48, TCA9554 0x20, PCF85063 0x51, QMI8658 0x6B | Existing register models. Unconnected expander inputs pulled high. RTC starts with OS set unless seeded, BCD calendar advances on virtual cycles. |
| Expander | EXIO0 touch IRQ, 2/3 IMU IRQ, 4 RTC IRQ, 5 LCD reset, 6 SYS_EN, 7 amplifier | IRQ inputs inactive. Active-low reset sampled on board advance or SPI, including short assertions. Output/config/polarity readback. exio_high reports driven highs. Latch and amplifier have no electrical effect. |
| Touch I2C1 | SDA17 SCL18, AXS 0x3B | One polled contact. Bus and address select devices. No gesture or IRQ synthesis. |
| Keys | BOOT0, PWR16 idle high, press low | Named pins boot and pwr, also PowerInput::Key on GPIO16. BootButton.h handles debouncing in firmware. |
| BAT_ADC | GPIO4 | Existing SAR ADC. Unstimulated raw zero. --adc-raw 4=N supplies a synthetic 12-bit input. No battery curve or charger inference. |
| Storage | gadget/MediaCard.cpp uses native one-bit SDMMC CLK41 CMD39 D0 40, no CD/WP | Empty slot for first boot. GPIO38 SPI CS unused. |
| Audio | gadget/Radio.cpp uses ES8311 0x18 on I2C0, MCLK7 BCLK15 LRCK46 DOUT45. GPIO6 input per V2 table. | Existing I2S0 frame counters only. ES8311 and ES7210 absent, no pretend codec ACK or host playback. |

Touch349Board.h/.cpp establishes the buses and orientation. firmware/src/hw/i2c_bsp.cpp passes the port through and uses i2c_master_transmit_receive. The generic i2c_equipment.cpp and core/Audio.cpp do not define this board's wiring. gadget/Motion.cpp probes ID 05, resets with B0 at 60 then writes CTRL1/2/5/7 = 40/03/00/01 hex. A synthetic stationary face-up fixture supplies +1 g Z, zero angular velocity and 25 C, using the existing 250 Hz sample timestamps regardless of requested 1 kHz. Physical mounting and sensor noise are unverified.

## Display transactions

ExternLib/axs15231b/esp_lcd_axs15231b.c sends a big-endian four-byte prefix with the DCS command in byte 2. Opcode 02 selects parameter writes, 32 selects RAMWR/RAMWRC, 0B reads leave the bus at FF (no read register emulation). The CO5300 framing is similar but its command pages, offsets, brightness and scan model are controller-specific. AXS reuses DcsPanel address counters and GRAM with an explicit continuation entry point.

The SPI3 trace shows zero hardware header bytes. esp_lcd submits the prefix as a four-byte DMA transaction followed by a separate parameter or color transaction. esp32s3/src/bus/dma.rs delivers one concatenated GDMA chain to the board. The model accepts inline data too. Fixed-size parameters can span calls. A color payload consumes the entire following chain, including apparent headers, and a partial pixel survives RAMWRC. There is no CS-continuation flag in BoardModel::spi_transfer. Arbitrary splits inside a prefix, additional unprefixed color chains or missing parameter phases are outside this contract. See docs/evidence/s3-spi3 and docs/evidence/s3-gpspi-service for service and completion limitations.

The observed commands are 11, 36 00, 3A 55, then the **board-supplied** vendor list 11, 29, 35 00. This replaces the library fallback. No analog settings, unlock pages or gamma behavior are inferred. Fallback registers BB, A0, A2, D0, A3, C1, C3..C7, C9, CF, D5..D9, DD, DF and E0..E5 have no modeled effects. Normal-mode 13 is inert, fallback 02/2C priming and 22 all-pixels-off unsupported. Other unknown commands are ignored. Use RGB565 only. Sleep or display-off blanks the view while retaining GRAM. MADCTL uses DCS MX/MY/MV and BGR. Inversion is a synthetic bitwise complement. Reset preserves GRAM, cancels TE and returns to sleep/display-off.

CASET and RASET bounds are inclusive. RC1 repeats CASET 0..171 and omits RASET in QSPI mode. First RAMWR starts at the origin, then 19 RAMWRC writes retain row position. Each chunk has 32 native rows or 11,008 bytes. SWAP_BYTES=true on little-endian S3 makes RGB565 high-byte first. Landscape (x,y) maps to native (171-y,x). GRAM is 172 by 640. Display and input use 640 by 172. A frame has 110,080 pixels or 220,160 bytes.

35 enables a synthetic 60 Hz square wave on GPIO21. 34 and reset disable it. Only vertical mode is modeled. At 240 MHz a half-cycle lasts 2,000,000 cycles. detectRevision polls for 150 ms and accepts 6..80 transitions. No revision flag is injected.

## RTC retention

The board retains its PCF85063 across SoC resets. Native runs can share a separate `--rtc-file PATH` for the register bank and divider phase, alongside `--flash-file IMAGE` for guest storage. A missing clock file starts with OS set. Virtual time pauses between processes. Use either an RTC file or a one-run `--rtc-epoch` seed. Neither option creates guest NVS records. See [Round 2C](DEVNOTES.md#round-2c--persistent-flash-littlefs-nvs-and-rtc) for the restart procedure and limits.

## Backlight clock

RC1 calibrates RC_FAST via TIMG0 selector 1 (RC_FAST divided by 256). The S3 model counts 58,514 crystal cycles per 100 divided cycles using a fixed 17.5 MHz oscillator and 40 MHz crystal. Timer 3's Q10.8 divider of 350/256 gives 50 kHz at 8 bits. GPIO42 high duty of 54/256 means 202/256 active low. See [Round 2B](DEVNOTES.md#round-2b--gpio42-frequency) for registers, IDF references and limits.

## Touch transactions

An eleven-byte B5 AB A5 5A 00 00 00 0E 00 00 00 request followed by a repeated START snapshots 32 bytes. Byte 1 is 0 or 1. Bytes 2..3 and 4..5 are big-endian 639-x and 171-y, with the upper nibble zero. Remaining bytes are synthetic zeros. Unsupported requests NACK. Reads never consume a held finger. RC1 polls every 30 ms and recognizes gestures itself.
