# Telnet access via SD-card boot-hijack

No soldering, no UART adapter needed. This uses a factory/production-test
boot path that the stock Tuya firmware checks for on every boot, documented
and packaged by the Anyka/LSC modding community.

**We did not write these files — get them from the community repos, don't
copy them from here:**

- [Gluflex/lsc-smart-connect-local → `sd-hijack/`](https://github.com/Gluflex/lsc-smart-connect-local/tree/main/sd-hijack)
- [AlmightyFrog/lsc-1080-indoor-local → `card/`](https://github.com/AlmightyFrog/lsc-1080-indoor-local)

Both derive from [tasarren/lsc-tuya-toolkit](https://github.com/tasarren/lsc-tuya-toolkit)
and ultimately [guino/LSCOutdoor1080P](https://github.com/guino/LSCOutdoor1080P).

## How it works, briefly

The stock firmware's `service.sh` (`system_run_init()`) looks for specific
marker files on a FAT32 SD card at boot:

- `_ht_ap_mode.conf` — triggers the AP/factory-mode boot path. If present,
  the firmware copies it to `/etc/config/hostapd.conf` and copies
  `/mnt/hostapd` to `/tmp/`, then later launches `/tmp/hostapd`.
- `_ak39_factory.ini` — factory-test config: Wi-Fi SSID/password and a
  **static** IP (`ip=`/`netmask=`/`gateway=`). In practice (see caveats
  below), the `ip=` field was **not** honored on our unit — the camera still
  took a DHCP lease.

The SD-hijack packages replace the real `hostapd` binary with a one-line
shell stub that the firmware unwittingly executes as root:

```sh
#!/bin/sh
/bin/sh /mnt/hack.sh
```

`hack.sh` then:
1. Bind-mounts a known `shadow` file over `/etc/config/shadow`, giving you a
   known root password (`root` / `anyka` in both community repos — this is a
   public, documented default, not a secret).
2. Makes sure `telnetd` is running (with a couple of delayed fallback
   attempts, since stock boot timing varies).

No flash writes happen at this stage — everything is a tmpfs bind-mount,
reversible by just removing the card and rebooting.

## What we actually saw, on `3215672.2`

Both community repos target (or were tested on) the **`3215672.3`** article
number. We ran this on a **`3215672.2`** unit (same PCB revision, same
AK3918AV130 chip, same kernel 4.4.302-cip94 branding) and it worked
identically — telnet came up, `root`/`anyka` worked. Your mileage may vary
on other firmware builds; always check your own article number and be ready
to fall back to UART if the SD-hijack doesn't trigger.

## Caveats we ran into

- **The static `ip=` field in `_ak39_factory.ini` was not honored.** The
  camera always took a DHCP lease instead. Don't assume the IP you wrote in
  the factory ini is the IP you'll find the camera at — scan your subnet
  (ARP table, or `nmap -sn`) and look for a **non-randomized** MAC OUI (a
  locally-administered/randomized MAC, e.g. starting `02:`, `06:`, `0a:`,
  `0e:`, `12:`... with the second-least-significant bit of the first octet
  set, like `fe:15:c8:...` in our case) belongs to some *other* device on
  your LAN (phones/laptops with MAC privacy features), not the camera.
- **A plain `nc -z` port-scan over `nmap`'s default SYN-less TCP connect
  scan can report misleading "filtered" results** for all hosts uniformly
  when something security-related intercepts the scan traffic. If every
  host on your LAN shows the same "filtered" ports, trust a direct `nc -vz`
  to a specific host over the aggregate nmap sweep.
- **`/mnt` (the SD card) can get unmounted mid-session** by the stock
  `tf_umount.sh` (called once during `system_run_init()`, or by other stock
  logic later). If a later `nc`/file-transfer command to `/mnt/...` fails
  with "nonexistent directory", just `mount -t vfat /dev/mmcblk0p1 /mnt`
  again — the card and its contents are still there.
