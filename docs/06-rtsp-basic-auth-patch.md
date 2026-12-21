# RTSP Basic Auth

Patch: [`../patches/0002-rtsp-basic-auth.patch`](../patches/0002-rtsp-basic-auth.patch)

FluxAlchemist's `ak_rtsp` has no authentication at all — anyone on the LAN
(or beyond, if the port is forwarded) can connect to the stream. This patch
adds HTTP-style RTSP Basic Auth, checked before every request.

## Design notes

- **No base64 decoder on-device.** Instead of decoding the client's
  `Authorization: Basic <base64>` header at runtime, the expected header
  value is precomputed once (base64 of `"user:pass"`) and baked in as a
  compile-time constant. The check is then just one `strcmp` against the raw
  header value — simpler and smaller than shipping a decoder on a
  resource-constrained ARM926EJ-S target, at the cost of needing to rebuild
  to change credentials.
- **Enforced in `Client_before`.** SmolRTSP's controller interface calls
  `before()` ahead of every method handler (`OPTIONS`, `DESCRIBE`, `SETUP`,
  `PLAY`, `TEARDOWN`). Returning `SmolRTSP_ControlFlow_Break` from `before()`
  skips the method handler entirely and jumps straight to `after()` — so a
  single check protects every method uniformly, including `OPTIONS` (which
  is also the first thing most RTSP clients send, triggering the initial
  401 that makes them retry with credentials).
- **Standard `401 Unauthorized` + `WWW-Authenticate: Basic`.** This is
  exactly what `ffmpeg`/`ffprobe`, VLC, Home Assistant's RTSP integration,
  go2rtc, and Frigate all already know how to respond to by resending the
  request with credentials from a `rtsp://user:pass@host/` URL — no
  Digest auth needed for LAN-only use.

## Set your own credentials

The patch ships with a placeholder:

```c
#define RTSP_AUTH_EXPECTED "Basic CHANGE_ME_base64_of_user_colon_pass"
```

Replace it before building:

```sh
printf '%s' "youruser:yourpass" | base64
```

and paste the result in place of `CHANGE_ME_base64_of_user_colon_pass`
(keep the `Basic ` prefix). **Never commit real credentials** — this repo's
own patch file intentionally ships only the placeholder.

## Using the stream afterward

```
rtsp://youruser:yourpass@<camera-ip>:554/
```

works directly in VLC, `ffplay`, `ffprobe`, Home Assistant, go2rtc, and
Frigate's RTSP source config.

## Verifying it actually rejects unauthenticated clients

```sh
ffprobe -rtsp_transport tcp -i rtsp://<camera-ip>:554/
# → [rtsp @ ...] method OPTIONS failed: 401 (Unauthorized)
#   Server returned 401 Unauthorized (authorization failed)

ffprobe -rtsp_transport tcp -i rtsp://youruser:yourpass@<camera-ip>:554/
# → succeeds, reports video (H.264, 1920x1080) and audio (PCM) streams
```
