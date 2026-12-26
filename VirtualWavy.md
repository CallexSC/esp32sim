# Virtual Wavy on Windows

Use Windows PowerShell 5.1 or PowerShell 7, Python 3.12 or newer and current Firefox.
Use a trusted checkout prepared with web/wasm/esp32sim.wasm and
web/wasm/fw/esp32s3_rev0_rom.elf. Ask for the prepared files if missing.
The build and image assembly commands are in [.docs/DEVNOTES.md](.docs/DEVNOTES.md#round-3a--interactive-virtual-wavy).
Keep personal files outside web.

From the repository folder run

~~~powershell
.\VirtualWavy.ps1
~~~

If scripts are restricted or you prefer opening Firefox yourself, run

~~~powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\VirtualWavy.ps1 -NoBrowser
~~~

This applies only to this PowerShell process. Open http://127.0.0.1:8790/run.html?wasm
once Ready appears. Keep the terminal open. Add -Port 8791 if busy, or
-Python "C:\path\to\python.exe" to choose an interpreter.

In Configure select Waveshare Touch LCD 3.49 Rev1.1. Choose a trusted assembled
16 MiB flash.bin (including bootloader at zero, never a ZIP or app alone).
Click Boot. Wait for the clock, then drag up from the bottom for settings or
swipe sideways for other screens. Use BOOT and PWR like the device keys.
End session discards volatile changes. Stop the server with Ctrl+C.

Speed depends on your computer and the screen. USB here is guest console output.
Audio playback, real battery behaviour and SD storage are unavailable.
