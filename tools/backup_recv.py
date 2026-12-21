#!/usr/bin/env python3
"""
Receiver for backing up the camera's MTD partitions over the network.

Usage:
    python3 backup_recv.py [port] [output_dir]

Defaults: port 9000, ./backup_<timestamp>/

For each partition (mtdblock0 .. mtdblock7), waits for ONE incoming
connection, saves everything it receives to <output>/mtdblockN.bin, then
moves on to the next. Start this script BEFORE running the matching
commands on the camera (see the printed instructions below).
"""
import socket
import sys
import os
import time

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 9000
OUTDIR = sys.argv[2] if len(sys.argv) > 2 else f"backup_{time.strftime('%Y%m%d_%H%M%S')}"

os.makedirs(OUTDIR, exist_ok=True)

srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(("0.0.0.0", PORT))
srv.listen(1)

print(f"Listening on port {PORT}, output in: {OUTDIR}/")
print()
print("On the camera (over telnet), run ONE line at a time, waiting for this")
print("script to print 'OK' before running the next:")
print()
for i in range(8):
    print(f"  nc <YOUR_COMPUTER_IP> {PORT} < /dev/mtdblock{i}")
print()

for i in range(8):
    fname = os.path.join(OUTDIR, f"mtdblock{i}.bin")
    print(f"[{i+1}/8] Waiting for connection for mtdblock{i} ...")
    conn, addr = srv.accept()
    total = 0
    with open(fname, "wb") as f:
        while True:
            chunk = conn.recv(65536)
            if not chunk:
                break
            f.write(chunk)
            total += len(chunk)
    conn.close()
    print(f"      OK: {fname} ({total} bytes)")

srv.close()
print()
print("Backup complete. Files saved in:", os.path.abspath(OUTDIR))
