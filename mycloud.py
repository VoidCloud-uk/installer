"""Lays out a drive for a first-generation WD My Cloud, in a file:   python3 mycloud.py FOLDER IMAGE
FOLDER holds rootfs.img, uImage and boot.scr. The data partition is small, and grows to the end of the drive at the first start.
The numbers and places of the partitions are those of the drive it was sold with, because its start program looks there."""
import binascii, os, struct, subprocess, sys, time, uuid
M, DATA_MIB = 1 << 20, 256; SIZE = (4632 + DATA_MIB + 1) * M; END4 = SIZE // M - 1; MD_KIB = 1999808
RAID, SWAP, LINUX = "A19D880F-05FC-4D3B-A006-743F0F84911E", "0657FD6D-A4AB-43C4-84E5-0933C84B4F4F", "0FC63DAF-8483-4772-8E79-3D69D8477DE4"
# number: (name, type, start MiB, end MiB) - same numbering and order as the stock WD layout
PARTS = {1: ("root-a", RAID, 528, 2481), 2: ("root-b", RAID, 2481, 4434), 3: ("swap", SWAP, 16, 528),
         4: ("data", LINUX, 4632, END4), 5: ("kernel-a", LINUX, 4434, 4530), 6: ("kernel-b", LINUX, 4530, 4626),
         7: ("config-a", LINUX, 4626, 4628), 8: ("config-b", LINUX, 4628, 4630)}
crc = lambda b: binascii.crc32(b) & 0xffffffff

def gpt():
    n = SIZE // 512; ents = bytearray(128 * 128); g = uuid.uuid4().bytes_le
    for i, (name, typ, a, b) in PARTS.items():
        struct.pack_into("<16s16sQQQ72s", ents, (i - 1) * 128, uuid.UUID(typ).bytes_le, uuid.uuid4().bytes_le,
                         a * 2048, b * 2048 - 1, 0, name.encode("utf-16-le"))
    def hdr(me, other, lba):
        f = lambda c: struct.pack("<8sIIIIQQQQ16sQIII", b"EFI PART", 0x10000, 92, c, 0, me, other, 34, n - 34, g, lba, 128, 128, crc(bytes(ents)))
        return f(crc(f(0))).ljust(512, b"\0")
    mbr = bytearray(512)
    struct.pack_into("<B3sB3sII", mbr, 446, 0, b"\0\2\0", 0xEE, b"\xff\xff\xff", 1, min(n - 1, 0xffffffff)); mbr[510:] = b"\x55\xaa"
    head = (bytes(mbr) + hdr(1, n - 1, 2) + bytes(ents)).ljust(M, b"\0")
    tail = (bytes(ents) + hdr(n - 1, 1, n - 33)).rjust(M, b"\0")
    return head, tail

def md_sb(dev, ids, now):
    """md 0.90 superblock for sda1/sda2; dev is 0 or 1."""
    w = [0] * 1024
    w[0:16] = [0xa92b4efc, 0, 90, 0, 0, ids[0], now, 1, MD_KIB, 2, 2, 0, 0, ids[1], ids[2], ids[3]]
    w[32:44] = [now, 1, 2, 2, 0, 0, 0, 1, 0, 1, 0, 0]
    for d in (0, 1): w[128 + d * 32: 133 + d * 32] = [d, 8, d + 1, d, 6]
    w[992:997] = [dev, 8, dev + 1, dev, 6]
    s = sum(w); w[38] = ((s & 0xffffffff) + (s >> 32)) & 0xffffffff
    return struct.pack("<1024I", *w)

def swap_hdr():
    p = bytearray(4096); struct.pack_into("<III16s", p, 1024, 1, 512 * 256 - 1, 0, uuid.uuid4().bytes); p[4086:] = b"SWAPSPACE2"
    return bytes(p)

def main():
    at, out = sys.argv[1:]; pad = lambda b: b + b"\0" * (-len(b) % M); read = lambda n: open(os.path.join(at, n), "rb").read(); root = read("rootfs.img"); assert len(root) == MD_KIB * 1024, "rootfs size"
    ids, now = struct.unpack("<4I", uuid.uuid4().bytes), int(time.time()); kern, scr = pad(read("uImage")), pad(read("boot.scr")); head, tail = gpt(); start = lambda i: PARTS[i][2] * M
    jobs = [(0, head), (SIZE - M, tail), (start(3), swap_hdr()), (start(5), kern), (start(6), kern), (start(7), scr), (start(8), scr)]
    for d in (0, 1): jobs += [(start(d + 1), root), (start(d + 1) + len(root), md_sb(d, ids, now))]  # the system is there twice, as a mirror. Its mark sits right behind the files
    with open(out, "wb") as f:
        f.truncate(SIZE)
        for place, b in jobs: f.seek(place); f.write(b)
    subprocess.run(["mkfs.ext4", "-q", "-F", "-b", "4096", "-m", "0", "-L", "data", "-i", "65536", "-J", "size=64", "-O", "^orphan_file,^metadata_csum_seed", "-E", f"offset={start(4)},resize=2000000000", out, str(DATA_MIB * 256)], check=True)
if __name__ == "__main__": main()
