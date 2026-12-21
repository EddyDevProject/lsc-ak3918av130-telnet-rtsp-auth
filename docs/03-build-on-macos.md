# Building on native macOS (no Windows, no WSL)

FluxAlchemist's own guide is Windows 11 + WSL only, explicitly untested
elsewhere. This is the full set of changes needed to build the same firmware
natively on macOS (tested on Apple Silicon, should apply to Intel macOS too).

## 1. Clone the upstream project and SmolRTSP

```sh
git clone https://github.com/FluxAlchemist/LSC_AK3918AV130_cam_custom_firmware.git
cd LSC_AK3918AV130_cam_custom_firmware/src
git clone https://github.com/OpenIPC/smolrtsp.git
cd smolrtsp
cmake -S . -B build   # populates build/_deps/{slice99,datatype99,interface99,metalang99}-src
```

`cmake` just needs to run the configure step (no `make` needed) to populate
SmolRTSP's own header-only dependencies via `FetchContent`.

## 2. Install the two missing tools via Homebrew

```sh
brew install zig squashfs
```

`squashfs` gives you `mksquashfs`/`unsquashfs` natively — the whole reason
the upstream guide needed WSL (Windows has neither). `zig` is the
cross-compiler, same as on Windows.

## 3. Two shims for scripts that assume non-macOS tools

Put both of these on your `PATH` before the real system binaries (e.g.
`export PATH="$(pwd)/tools/macos-build-shims:$PATH"` from wherever you keep
this repo checked out) while building:

- **[`pwsh`](../tools/macos-build-shims/pwsh)** — the upstream `Makefile`
  calls real PowerShell (`gen_version.ps1`) to stamp a build number and git
  hash into `version_info.h`, and again (a `-Command` invocation) for `make
  clean`. This shim reimplements both in a few lines of POSIX shell —
  `version_info.h` comes out byte-identical in spirit (same `#define`s), just
  generated differently.
- **[`stat`](../tools/macos-build-shims/stat)** — `pad_build.sh` calls
  `stat -c%s` (GNU coreutils syntax) to get a file's size. BSD/macOS `stat`
  uses `-f%z` instead. This shim translates the one flag combination that
  script needs and falls through to real `stat` for anything else.

Without `pwsh`, the build fails outright (`pwsh: command not found`).
Without the `stat` shim, `pad_build.sh` either errors out or (worse,
depending on your shell's error handling) silently computes a wrong pad
size.

## 4. The padding bug — read this before you flash anything

`pad_build.sh` pads the squashfs image to the exact partition size using:

```sh
head -c "$PAD" /dev/zero | tr '\0' '\377' > pad.bin
```

**On macOS, under a UTF-8 locale, this corrupts the padding.** BSD `tr` in a
UTF-8 locale treats `\377` (octal for `0xFF`) as a Unicode *codepoint*
(U+00FF, `ÿ`) and re-encodes it as its 2-byte UTF-8 sequence (`0xC3 0xBF`)
for every input byte, roughly doubling the size of the padding and silently
producing a firmware image of the **wrong total size** (we saw 7,000,064
bytes instead of the required 5,242,880) with garbage `0xC3 0xBF ...`
bytes where the expected `0xFF`-filled (erased-NOR-convention) padding
should be.

**Fix:** force the C locale for the whole build:

```sh
export LC_ALL=C
export LANG=C
```

With that set, `tr '\0' '\377'` writes raw `0xFF` bytes as intended, and the
final image comes out at exactly the target size (verify with
`ls -la *.squashfs` — it must match the partition size reported by
`cat /proc/mtd` exactly, e.g. `5242880` for `APP`).

## 5. Build

```sh
cd src/ak_rtsp
export PATH="/path/to/this/repo/tools/macos-build-shims:$PATH"
make CC="zig cc -target arm-linux-musleabi -mcpu=arm926ej_s -static"
```

This produces `ak_rtsp`, `isp_dump`, `isp_hook.so`, `flash_tool`, and
`patch_div0` — all ARM EABI5 static binaries (`file ak_rtsp` should report
`ELF 32-bit LSB executable, ARM, EABI5 version 1 (SYSV), statically linked`).

## 6. Patch + repack the APP partition

Unsquash your own APP dump (see [`02-backup.md`](02-backup.md)) first:

```sh
unsquashfs -d app_extracted mtdblock7.bin
```

Then, with the same `PATH`, `LC_ALL`, and `LANG` still exported:

```sh
cd src/ak_rtsp
APP_EXTRACTED=/path/to/app_extracted \
FW_DIR=/path/to/output \
bash build_firmware.sh
```

Watch for:
- `Round-trip verify OK.` — every file in the repacked tree matched the
  patched source tree byte-for-byte. Never skip past a failure here.
- The final `ls -la` line showing **exactly** the partition's byte size
  (e.g. `5242880`), and the `--- tail bytes ---` dump showing `ff ff ff
  ff ...` (not `c3 bf c3 bf ...` — see the padding bug above).

If `app_patched/` already exists from a previous run (e.g. you're
re-applying one of this repo's patches — see
[`05-permanent-telnet-patch.md`](05-permanent-telnet-patch.md) /
[`06-rtsp-basic-auth-patch.md`](06-rtsp-basic-auth-patch.md)), the script
reuses it and only re-copies the freshly built `ak_rtsp` binary. Edit the
materialized `app_patched/sbin/ak_rtsp_wrapper.sh` directly if you need to
change something besides the binary itself.
