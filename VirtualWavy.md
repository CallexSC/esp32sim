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

This applies only to this PowerShell process. Open the full private link printed by the launcher (including #wavy=...)
once Ready appears. Keep it private. After a reload use that link again. Keep the terminal open. Add -Port 8791 if busy, or
-Python "C:\path\to\python.exe" to choose an interpreter.

In Configure select Waveshare Touch LCD 3.49 Rev1.1. Choose a trusted assembled
16 MiB flash.bin (including bootloader at zero, never a ZIP or app alone).
For a saved device, type a new name (for example My Wavy), click **Create from image**
and then **Open**. Next time launch again, select the same board, choose the
device and press **Open** without selecting firmware. Use Refresh if needed.
For a temporary session just click **Boot**.

Wait for the clock, then drag up from the bottom for settings or
swipe sideways for other screens. Use BOOT and PWR like the device keys.
On a named device, **Save** records flash and the battery clock. Wait for
Saved. **Reset device** restarts through ROM. **Power cycle** saves and starts
a new machine. Use **End session** and wait for Saved and closed before
closing the tab or stopping PowerShell with Ctrl+C. Temporary sessions lose
all changes. Never rely on closing the browser to save. Keep the tab open
on a save error, fix the storage issue and retry. A crash can lose changes
since the last save. After a crash wait two minutes or restart the launcher.

Private storage defaults to %USERPROFILE%\Wavy. To use another private local
folder, append -StorageRoot "D:\Wavy" on every launch. Back up the entire
folder with the server stopped. See [storage and recovery](.docs/DEVNOTES.md#round-3b).

Speed depends on your computer and the screen. USB here is guest console output.
Audio playback, real battery behaviour and SD storage are unavailable.
