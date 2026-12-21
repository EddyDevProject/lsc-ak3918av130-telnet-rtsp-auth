# Flashing

Use FluxAlchemist's `flash_tool` — a chunked (4 KiB), per-chunk
read-back-verified, retrying MTD writer. It is explicitly designed to be
safe to run live over telnet with WiFi/camera/ISP drivers active (unlike a
plain `dd`, which corrupts writes via DMA contention with the SPI-NOR
controller under those conditions).

## Transfer the built image and `flash_tool` to the camera

If you have an SD card inserted (e.g. still mounted at `/mnt` from the
telnet-access step), the simplest path is pushing both files there over the
network, since the camera's busybox `nc` can listen:

```sh
# on the camera:
mkdir -p /mnt/custom_firmware
nc -l -p 6000 > /mnt/custom_firmware/flash_tool &
```
```sh
# on your computer, in the same moment:
nc <camera-ip> 6000 < flash_tool
```

Repeat for the firmware image on a different port. **Verify both with
`md5sum` on both ends before touching the flash** — a transfer-corrupted
`flash_tool` or image is exactly the kind of mistake the chunked verify
can't protect you from (it would faithfully write and verify a corrupted
source file).

```sh
chmod +x /mnt/custom_firmware/flash_tool
```

## Flash

```sh
/mnt/custom_firmware/flash_tool /mnt/custom_firmware/ak_rtsp_firmware_YYYYMMDD_HHMMSS.squashfs /dev/mtd7
```

Watch the output all the way to the end. A clean run ends with something
like:

```
Write + per-chunk verification completed successfully.
VERIFICATION SUCCESSFUL: every chunk matched the source file on first read-back or after retry.
FAULT SUMMARY: 0/1280 chunks needed at least one retry (0 total failed verify attempts, 1280 successful chunks first-try).
```

**If you see any failed verify attempts or a non-zero exit code, do not
power-cycle.** Re-run the flash, or restore your APP partition backup
first, while still connected.

## Reboot

The software `reboot` command on this hardware is documented upstream as
**unreliable** — in our testing it sometimes worked (camera came back after
~15s of downtime) and sometimes needed a manual USB-C unplug/replug to
actually come back. If you can reach the camera physically, a manual power
cycle is the reliable option; if you're flashing remotely and can't get to
the hardware, trying `reboot` first is low-risk (the flash write is already
complete and verified at that point — worst case it just doesn't come back
and you wait for physical access).

## Verify

```sh
ps | grep -E "ak_rtsp|anyka_ipc"
```

You should see `ak_rtsp_wrapper.sh` and `/usr/bin/ak_rtsp` running, and
`anyka_ipc` should no longer exist at all (`ls /usr/bin/anyka_ipc` → "No
such file or directory").

```sh
ffprobe -rtsp_transport tcp -i rtsp://<camera-ip>:554/
```

should report an H.264 video stream (1920x1080) and a PCM audio stream
(check `TAG:title=ak_rtsp` in the format info to confirm you're talking to
the new server, not a stock fallback).
