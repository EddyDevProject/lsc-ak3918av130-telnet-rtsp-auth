# Permanent telnet access, independent of the SD card

Patch: [`../patches/0001-permanent-telnet-and-known-password.patch`](../patches/0001-permanent-telnet-and-known-password.patch)

## The problem

Once `ak_rtsp` is flashed in, you no longer need the SD card for video
streaming or WiFi (see below) — but telnet access still depends on it. Two
facts, found by reading the stock scripts inside the unsquashed APP
partition:

1. **`service.sh`'s `system_run_init()` unconditionally deletes
   `/etc/config/shadow` on every single boot**, before any custom process
   starts:
   ```sh
   if test -f "/etc/config/shadow" ;then
       rm /etc/config/shadow
   fi
   ```
2. **Every call site of `telnetd` in the stock boot scripts is commented
   out**:
   ```
   sbin/main.sh:    #/usr/sbin/telnetd &
   sbin/service.sh: #telnetd
   ```

The community SD-hijack's `hack.sh` works around both of these every boot,
but only while the SD card (with its `_ht_ap_mode.conf` trigger) is present.
Pull the card, and on the next boot: no shadow override, no telnetd.

## The fix

`ak_rtsp_wrapper.sh` — our own custom `process_0`, launched by the stock
`watchdog` — runs **after** `system_run_init()`'s delete-shadow step has
already happened for that boot. So writing `/etc/config/shadow` and
starting `telnetd` from inside our own wrapper, instead of relying on the
SD-hijack to do it, makes both permanent and **completely independent of
the SD card**:

```sh
echo 'root:$1$LSCcam1$VM4CtkPjcgxXQyjRO8bMc1:18943:0:99999:7:::' > /etc/config/shadow
chmod 600 /etc/config/shadow
pidof telnetd >/dev/null 2>&1 || telnetd
```

`/etc/config` is the `CONFIG` MTD partition (`mtd6`), a writable JFFS2
filesystem that persists across reboots — unlike `/usr` (the `APP`
partition, read-only squashfs) or `/tmp`/`/mnt` (tmpfs, wiped every boot).

The password hash is for `anyka` — the same public community default these
upstream projects already document for the SD-card method. **Change it** if
you want a different password: generate a new SHA-crypt hash with
`mkpasswd -m sha-256` (or `-m md5` to match the `$1$` format used here) or
`openssl passwd`.

## Verifying it actually works without the SD card

We confirmed this live: after flashing, with the SD card unmounted
(`mount | grep mnt` showing only `tmpfs on /mnt`, i.e. nothing from
`/dev/mmcblk0p1` mounted there), `telnetd` was still running and
`/etc/config/shadow` still held our hash — proving neither depends on
`hack.sh`/`hostapd` from the SD card at all anymore.

## A note on WiFi persistence (why this doesn't also need a WiFi patch)

As a side effect of how `ak_rtsp_wrapper.sh` already works (see the
"Manual WiFi bring-up" comment in FluxAlchemist's own wrapper template),
the WiFi credentials used by the factory-mode SD-hijack get written once by
stock scripts to `/etc/config/wpa_supplicant.conf` — **also** on the
persistent `CONFIG` partition. Our wrapper already starts
`wpa_supplicant`/`udhcpc` itself whenever that file exists, regardless of
whether `/tmp/_ak39_factory.ini` (copied from the SD card at boot) is
present. So once that config file has been written once (by having the SD
card in for at least one boot while running the factory-mode WiFi setup),
WiFi connectivity also survives removing the card — no separate patch
needed for that part.
