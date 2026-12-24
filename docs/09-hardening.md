# Hardening: tuning port and telnet password

## Tuning port 8091
Upstream `ak_rtsp` listens on TCP 8091 with no authentication. Anyone on the network can change
day/night and image settings and read the live log.

[`../patches/0005-control-port-local-only.patch`](../patches/0005-control-port-local-only.patch)
binds it to `127.0.0.1`. It stays usable from a telnet session on the camera:

```sh
(echo list; sleep 3) | nc 127.0.0.1 8091
```

## Replace the `anyka` telnet password
The password set by [patch 0001](05-permanent-telnet-patch.md) is public: it is written in this
repository and used by other community projects. Use your own.

1. On your computer: `openssl passwd -1` (type the new password twice, copy the `$1$...` result).
2. In `tools/firmware_patch_templates/ak_rtsp_wrapper.sh`, replace the hash inside the
   `echo 'root:...' > /etc/config/shadow` line. Keep the single quotes.
3. **Update `app_patched/sbin/ak_rtsp_wrapper.sh` too.** `build_firmware.sh` reuses an existing
   `app_patched/` and only copies the new binary into it.
4. Before flashing, run that `echo` line on the camera and check that the new password logs in,
   keeping the current session open. A reboot restores the old one if it does not.
5. Rebuild and flash.

`passwd` on the camera is not enough: the wrapper rewrites `shadow` at every boot.
Do not publish your hash.
