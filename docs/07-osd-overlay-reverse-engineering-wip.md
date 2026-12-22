# On-screen date/time overlay — reverse-engineering notes (work in progress, not working yet)

> **Status: does not work.** The code in
> [`patches/0003-osd-overlay-wip-not-working.patch`](../patches/0003-osd-overlay-wip-not-working.patch)
> is **not applied by `build_firmware.sh`** and is **not enabled** even if you
> apply it — `osd_start()` exists in `osd.c` but is never called from
> `main.c`. This doc exists so that whoever picks this up next (possibly me)
> doesn't have to repeat the reverse-engineering from scratch.

## Goal

Burn a `YYYY-MM-DD HH:MM:SS` text overlay into the RTSP video stream itself —
i.e. using the camera's own hardware OSD/VPSS compositor, the same mechanism
the stock Tuya `anyka_ipc` binary uses, rather than overlaying text
client-side in a viewer.

## What's confirmed (verified against public sources or direct inspection, not just decompiled guesses)

All of this was reverse-engineered from the stock `anyka_ipc` binary (not
redistributed here — it's the vendor's proprietary Tuya client, deleted by
`build_firmware.sh`'s own de-Tuyafication step; you need your own dump to
repeat this analysis).

- **Timestamp format**: plain `time()` / `localtime()` / `sprintf`, nothing
  device-specific. Reproduced verbatim in `osd_format_now()`.
- **Font format**: `/usr/local/ak_font_16.bin` is an unmodified standard VGA
  8×16 1bpp CP437 console font (confirmed by decoding glyph bytes for several
  characters directly and checking they render as expected ASCII glyphs) —
  not a proprietary format.
- **ISP ioctl tunnel mechanism**: the OSD path reuses the *exact same*
  `isp_tunnel()` / `ISP_IOCTL_CMD` (`0xc0cc5616`) / `struct isp_cmd_wrapper`
  mechanism already used throughout this project's `isp.c` for everything
  else. `ISP_INNER_OSD_USER_PARAMS` (`0x4004496d`) is the OSD entry point.
- **DMA allocator**: standard Linux **ION** (`/dev/ion`, `ION_IOC_ALLOC`,
  `ION_IOC_SHARE`, `mmap()`), confirmed against the real Anyka-family GPL
  kernel source on
  [OpenIPC/linux](https://github.com/OpenIPC/linux) (branch
  `anyka-ak3918ev300`), not Anyka-proprietary. The vendor's `ion_allocation_data`
  is extended by 2 trailing words versus upstream.
- **VPSS region-attr struct layout** (first ~0x28 bytes of the 0x84-byte
  struct passed to the ISP ioctl), decompiled from `ak_osd_create_canvas`:

  ```c
  struct osd_region_attr {
      uint32_t op;            // +0x00
      uint32_t chan_bit0;     // +0x04 channel & 1
      uint32_t region_id;     // +0x08
      uint32_t enable;        // +0x0c always 1
      uint32_t stride_hint;   // +0x10 -- actually the FULL triple-buffer size, not a row stride (see below)
      uint16_t x, y;          // +0x14, +0x16
      uint16_t width, height; // +0x18, +0x1a
      uint32_t pixel_format;  // +0x1c
      uint16_t color_mode;    // +0x20
      // +0x22 padding
      uint32_t paddr;         // +0x24
      uint32_t vaddr_hint;    // +0x28 (kernel-side, only meaningful in-process)
      // +0x2c..+0x84 unconfirmed / reserved
  };
  ```

  `ak_vpss_osd_set_param()` reads a small caller-facing op number (1–5) from
  offset `+0x00` and **rewrites it in place** to one of 5 raw ioctl codes
  before forwarding to `Ak_ISP_Set_OSD_Params`/`isp_tunnel()`:

  | op | raw code     | meaning (inferred from call sites)        |
  |----|--------------|--------------------------------------------|
  | 1  | `0x4005490a` | not used by any traced call path            |
  | 2  | `0x40045003` | "set region attr" (geometry + buffer paddr) |
  | 3  | `0x80045006` | not used by any traced call path            |
  | 4  | `0x80045005` | "get dma mem buf"                           |
  | 5  | `0x40045004` | "set other" (used on the per-frame refresh path) |

  Since this project calls `isp_tunnel()` directly (there is no
  `ak_vpss_osd_set_param` here), **the raw code must be put in the struct by
  hand** — using the small op number directly is a no-op/wrong-op bug (an
  early version of this patch did exactly that).

## What's NOT confirmed — and where it's actually stuck

The allocation size revealed something important: `ak_osd_create_canvas`
allocates **3× the plain `width * height * bpp / 8` size** in one DMA
allocation, and `stride_hint` (`+0x10`) is set to that **full tripled size**,
not a per-row stride. This is a triple-buffer scheme internal to the VPSS
driver.

Worse, the **per-frame refresh path is not a simple "write pixels, done"**.
Decompiling `ak_osd_set_region_to_vi` → `FUN_00122d88` (called after *every*
`ak_osd_ex_draw_str`, i.e. on every on-screen content change) shows it does,
every single time:

1. Calls `ak_vpss_osd_set_param` with **op=5** ("set other"), passing
   basically the same geometry/format fields as op=2.
2. Immediately calls `ak_vpss_osd_set_param` again with **op=4**
   ("get dma mem buf"), with a mostly-zeroed struct — this call **returns** a
   vaddr pointer (and presumably a paddr) written back into the same struct
   fields.
3. `memcpy()`s the *userspace-rendered* pixel data into **that
   just-returned vaddr**, not into the buffer address that was registered at
   creation time.

In other words, the driver appears to own a rotating pool of buffer slots
(the 3× allocation) and hands back "the one to write into now" via the op=4
response on every refresh; op=2/5 alone do not make new pixel writes visible.

### What was tried on real hardware (all confirmed NOT sufficient, each its own flash cycle)

1. Using the small op number literally (`2`) instead of the rewritten raw
   ioctl code — **wrong immediately**, fixed in this patch.
2. Adding standard Linux `DMA_BUF_IOCTL_SYNC` cache-coherency calls around
   the CPU pixel writes, in case the issue was stale cached data never
   reaching physical RAM — **no change**.
3. Calling op=4 once at startup (right after the first op=2), to see if the
   region simply needed one "commit" handshake to activate — **no change**.

In every case the OSD **region itself activates correctly** — it appears at
the configured position/size, confirming the ioctl plumbing and struct
offsets up to `+0x28` are right — but renders as a **solid black rectangle**,
never the actual glyph pixels. This is consistent with the per-frame
op=5/op=4/`memcpy`-into-returned-buffer theory above: our code always writes
into (and only ever registers) our own single ION buffer, which the driver
is very possibly ignoring after the first frame.

## How to resume this

1. Decompile `ak_vpss_osd_set_param`'s op=3 branch (`0x80045006`,
   "GET_DMA_BUF_A" in this codebase's naming) — never traced. It may be what
   actually hands the 3 buffer fds/addresses to userspace once, with op=4
   being the lightweight "which slot is current" query thereafter.
2. Implement the full per-refresh sequence: op=5 (or the already-implemented
   op=2) → op=4 → read back its vaddr/paddr output fields → `memcpy` your
   rendered glyph buffer into *that* address, every time the text changes.
3. Flash-test incrementally. `osd_push_canvas()`/`osd_commit_canvas()` in
   `osd.c` already log `strerror(errno)` on ioctl failure — but note that
   `anyka_ipc`'s own stdout/stderr (and this project's, via the same
   `ak_rtsp_wrapper.sh` launch path) go to `/dev/console`, **not** anything
   visible over telnet. To see those messages, either redirect
   `ak_rtsp`'s output to a tmpfs file in a locally-modified wrapper copy
   (the shipped `ak_rtsp_wrapper.sh`/`_ht_process.ini` live on the read-only
   squashfs APP partition, so this redirect can't be baked in without a
   rebuild) or capture over the UART serial console if you've wired one up.
4. A pragmatic sanity check before writing more code: grab a single frame
   from the stream with `ffmpeg -rtsp_transport tcp -i rtsp://user:pass@<ip>/
   -frames:v 1 -update 1 frame.jpg` after each change. A solid black box in
   the right place but no visible text is the known symptom described here.

## Why this wasn't pursued further (for now)

The alternative of keeping `anyka_ipc` running (reusing its own working OSD
code) and only neutering its Tuya cloud networking was also investigated and
rejected: `anyka_ipc` statically links the *entire* Tuya IoT SDK (hundreds of
`tuya_*`/`tuya_ipc_*`/`tuya_p2p_*` symbols — MQTT, P2P, BLE, cloud storage,
activation...), not a single togglable "cloud" feature, and several of these
camera families only unlock their *local* RTSP endpoint after successful
cloud activation (local credentials are derived during pairing). Patching
that safely would likely be at least as much work as finishing the native
OSD path above, with its own set of real-hardware test cycles.
