# Step 0: back up all 8 MTD partitions

Do this before anything else, on every camera you flash. This is your only
way back if a flash goes wrong.

```
cat /proc/mtd
dev:    size   erasesize  name
mtd0: 00032000 00001000 "UBOOT"
mtd1: 00001000 00001000 "ENV"
mtd2: 00001000 00001000 "ENVBK"
mtd3: 00010000 00001000 "DTB"
mtd4: 00180000 00001000 "KERNEL"
mtd5: 000fc000 00001000 "ROOTFS"
mtd6: 00040000 00001000 "CONFIG"
mtd7: 00500000 00001000 "APP"
```

(8.25 MiB total, matching the 8 MiB SPI-NOR + bad-block/OOB overhead — sizes
will match exactly, this is a useful sanity check after dumping.)

## Over the network (no SD card needed for this part)

Once you have a root shell (telnet or UART), the camera's busybox includes
`nc`, so you can stream each partition straight to a listener on your own
machine — no SD card involved for the dump itself.

On your computer, run the included receiver:

```sh
python3 tools/backup_recv.py 9000 backup_mydump
```

It listens on the given port and, for each of the 8 partitions in turn,
accepts one connection and saves it to `backup_mydump/mtdblockN.bin`,
printing the next command to run before moving on.

On the camera (telnet), for `i` in `0` through `7`:

```sh
nc <your-computer-ip> 9000 < /dev/mtdblock$i
```

Run them **one at a time**, waiting for the receiver to print `OK` for each
before sending the next — a busybox `nc` client exits once its one
connection closes, so there's no need to background anything, just don't
race two transfers into the same listening socket.

## Verify

Check each file's size matches `/proc/mtd` exactly (e.g. `mtd7` / APP should
be exactly 5,242,880 bytes). A short or oversized file means a dropped
connection — redo that one partition.

**`mtdblock7.bin` (APP) is what the rest of this guide works from.** Keep
all 8, though — `restore_full_firmware.sh`-style full recovery (in
FluxAlchemist's `tools/flash_scripts/`) needs all of them if things go badly
wrong.
