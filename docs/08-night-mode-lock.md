# Day/night switching stuck after the first automatic change

Patch: [`../patches/0004-night-mode-lock.patch`](../patches/0004-night-mode-lock.patch)

## Symptom
The IR LEDs stay on with the room light on. The tuning port (8091) reports `night.state=night`
and an exposure value well below `night.day_hw_exp`, yet nothing changes.

## Cause
After an automatic switch `night.c` holds an anti-flap lock of `night.lock_ms`, measured with
`clock_gettime(CLOCK_MONOTONIC)`. On the unit tested, with this zig/musl build and kernel
4.4.302, the call did not fill the `timespec`. The stack slot it should have written was also
used for the brightness reading, so "now" was really the last brightness value times 1000.
Read from the live process: lock deadline `119000` (59 x 1000 + 60000), "now" frozen at `59000`.

Why the call returns nothing was not investigated. Other users of `clock_gettime` in the
project were not checked.

## Fix
Count the lock in poll iterations (100 ms each) instead of reading a clock.

## Check
With the default thresholds (1800 / 800), after flashing: room light off switched to night by
itself, light on switched back to day. Values seen on this unit (`hw_exp`):

| Light | Day mode | Night mode |
|---|---|---|
| on | 833-887 | 496-588 |
| off | 16384 | 2748-2774 |

## Apply
From the upstream checkout: `git apply 0004-night-mode-lock.patch`, then rebuild as in
[03](03-build-on-macos.md). `night.o` must be rebuilt.
