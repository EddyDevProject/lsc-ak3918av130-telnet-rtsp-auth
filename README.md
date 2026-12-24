# LSC AK3918AV130 — Permanent Telnet + RTSP Auth

A field report and patch set for turning the **LSC Smart Connect Indoor IP Camera
1080p** (Action SKU `SI B26101`, model `3215672.2`, Anyka AK3918AV130 SoC) into a
fully local, cloud-free RTSP camera, with **network-only telnet access** (no
soldering), **permanent root access** (survives without an SD card), and
**RTSP Basic Auth** added to the stream. Build tooling is compatible with
native **macOS** as well as the upstream Windows+WSL path — no Windows or WSL
required.

This repo does not reinvent the core firmware work. It stands entirely on three
community projects (credited below) and documents, as patches and notes, the
parts that were missing for this exact path: a Mac-only build, and two small
C/shell patches for persistent access and stream auth.

> ⚠️ **Same disclaimer as every repo this builds on:** flashing SPI-NOR flash
> can permanently brick your camera. Always dump a full backup of all 8 MTD
> partitions before touching anything. This repo includes no stock firmware
> binaries — you must dump your own, as explained below.

## What this adds on top of the upstream projects

| Addition | Why | Where |
|---|---|---|
| Build on native macOS (Zig + Homebrew `squashfs`, no WSL) | Upstream guide is Windows+WSL only | [`docs/03-build-on-macos.md`](docs/03-build-on-macos.md) |
| Two macOS compatibility shims (`pwsh`, `stat`) | Upstream `Makefile`/`pad_build.sh` assume PowerShell / GNU coreutils | [`tools/macos-build-shims/`](tools/macos-build-shims/) |
| `LC_ALL=C` fix for the padding step | macOS `tr` mangles `\377` as UTF-8 under a UTF-8 locale, corrupting the padded image size | [`docs/03-build-on-macos.md`](docs/03-build-on-macos.md#the-padding-bug) |
| Python `nc` receiver for the 8-partition backup | No `netcat`-to-multiple-files tool was provided | [`tools/backup_recv.py`](tools/backup_recv.py) |
| Permanent root telnet, independent of the SD card | Stock `service.sh` deletes `/etc/config/shadow` and never starts `telnetd`; the community SD-hijack only re-does this for one boot | [`patches/0001-permanent-telnet-and-known-password.patch`](patches/0001-permanent-telnet-and-known-password.patch), [`docs/05-permanent-telnet-patch.md`](docs/05-permanent-telnet-patch.md) |
| RTSP Basic Auth on the stream | Upstream `ak_rtsp` has no authentication at all | [`patches/0002-rtsp-basic-auth.patch`](patches/0002-rtsp-basic-auth.patch), [`docs/06-rtsp-basic-auth-patch.md`](docs/06-rtsp-basic-auth-patch.md) |
| Day/night switching fix | The automatic switch stopped working after the first change, leaving the IR LEDs on | [`patches/0004-night-mode-lock.patch`](patches/0004-night-mode-lock.patch), [`docs/08-night-mode-lock.md`](docs/08-night-mode-lock.md) |
| Hardening | Tuning port 8091 has no authentication; the default telnet password is public | [`patches/0005-control-port-local-only.patch`](patches/0005-control-port-local-only.patch), [`docs/09-hardening.md`](docs/09-hardening.md) |
| ⚠️ On-screen date/time overlay — **not working, not applied** | Reverse-engineering notes on the camera's hardware OSD/VPSS path, kept for whoever resumes this | [`patches/0003-osd-overlay-wip-not-working.patch`](patches/0003-osd-overlay-wip-not-working.patch), [`docs/07-osd-overlay-reverse-engineering-wip.md`](docs/07-osd-overlay-reverse-engineering-wip.md) |

## Credits — the actual firmware work

This would not exist without:

- **[FluxAlchemist/LSC_AK3918AV130_cam_custom_firmware](https://github.com/FluxAlchemist/LSC_AK3918AV130_cam_custom_firmware)**
  (MIT) — the core de-Tuyafication project: the `ak_rtsp` RTSP server
  (built on [OpenIPC/smolrtsp](https://github.com/OpenIPC/smolrtsp)), the
  patch-and-rebuild pipeline (`build_firmware.sh`, `pad_build.sh`), and
  `flash_tool`, the chunked verified MTD flasher. **This repo's patches apply
  on top of a clone of that project** — clone it first, this repo does not
  bundle its source.
- **[Gluflex/lsc-smart-connect-local](https://github.com/Gluflex/lsc-smart-connect-local)**
  — the network-only (no UART/soldering) telnet access method via an SD-card
  boot-hijack (`_ht_ap_mode.conf` + `hostapd` stub + `hack.sh`), itself
  crediting the wider Anyka/LSC community (thingino, npcosta96-tech).
- **[AlmightyFrog/lsc-1080-indoor-local](https://github.com/AlmightyFrog/lsc-1080-indoor-local)**
  (MIT) — a parallel SD-card-based toolkit confirming the same boot-hijack
  mechanism and credential conventions on the same chip/model family,
  itself crediting
  [tasarren/lsc-tuya-toolkit](https://github.com/tasarren/lsc-tuya-toolkit) and
  [guino/LSCOutdoor1080P](https://github.com/guino/LSCOutdoor1080P).

**None of these projects' files are copied into this repo** (per the license
status of the SD-hijack files, and to keep this repo small and clearly
"ours"). Get the SD-hijack files directly from Gluflex's or AlmightyFrog's
repo; get the `ak_rtsp` / `flash_tool` source from FluxAlchemist's repo; apply
the patches here on top.

## Quick path

1. **Get telnet access** — follow Gluflex's or AlmightyFrog's SD-card
   boot-hijack method (link above). See [`docs/01-telnet-access-sd-hijack.md`](docs/01-telnet-access-sd-hijack.md)
   for the version of this we actually used and what we learned doing it
   (DHCP vs. the factory `ip=` field, a locally-administered MAC red herring,
   and so on).
2. **Back up all 8 MTD partitions** before anything else. See
   [`docs/02-backup.md`](docs/02-backup.md) and [`tools/backup_recv.py`](tools/backup_recv.py).
3. **Build on macOS.** See [`docs/03-build-on-macos.md`](docs/03-build-on-macos.md).
4. **Flash with `flash_tool`.** See [`docs/04-flash.md`](docs/04-flash.md).
5. **Apply the two patches** (permanent telnet, RTSP auth), rebuild, reflash.
   See [`docs/05-permanent-telnet-patch.md`](docs/05-permanent-telnet-patch.md)
   and [`docs/06-rtsp-basic-auth-patch.md`](docs/06-rtsp-basic-auth-patch.md).
6. **Fix day/night switching:** apply `0004`, rebuild, reflash. See
   [`docs/08-night-mode-lock.md`](docs/08-night-mode-lock.md).
7. **Harden it:** apply `0005` and replace the default telnet password. See
   [`docs/09-hardening.md`](docs/09-hardening.md).

## Hardware

Same as FluxAlchemist's repo: LSC Smart Connect Indoor IP Camera 1080p HD
(Action, `SI B26101` / `3215672.2`), **Revision 2 circular PCB**
(`IPC280KG2-GNA-MAIN-V1.0`), Anyka AK3918AV130 (ARM926EJ-S), GalaxyCore
GC20C3 sensor, 8 MiB SPI NOR (`XM25QH64D`). Confirmed working on this exact
model/revision via the network-only telnet method — see
[`docs/01-telnet-access-sd-hijack.md`](docs/01-telnet-access-sd-hijack.md) for
the caveat that the community SD-hijack repos primarily document the
`3215672.3` variant.

## License

Everything **in this repo** (patches, shims, scripts, docs) is MIT-licensed
— see [`LICENSE`](LICENSE). This does not relicense anything in the upstream
projects above; their own licenses apply to their own code.
