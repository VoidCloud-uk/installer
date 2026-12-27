"""Write VoidCloud (Debian 13, WD My Cloud Gen1) to a disk, or to a file for testing.
ERASES THE TARGET.  usage: flash.py /dev/diskN | auto | --test FILE"""
import binascii, os, plistlib, struct, subprocess, sys, time, uuid
P = os.path.dirname(os.path.abspath(__file__))
DL, MK = P + "/downloads/debian13-gen1-v0.1", P + "/bin/mke2fs"
ROOT, M = P + "/build/rootfs.img", 1 << 20
WANT_SIZE, WANT_NAME = 3000590401536, "Ext HDD 1021"
RAID, SWAP, LINUX = "A19D880F-05FC-4D3B-A006-743F0F84911E", "0657FD6D-A4AB-43C4-84E5-0933C84B4F4F", "0FC63DAF-8483-4772-8E79-3D69D8477DE4"
MD_KIB = 1999808
END4 = WANT_SIZE // M - 1
# number: (name, type, start MiB, end MiB) - same numbering and order as the stock WD layout
PARTS = {1: ("root-a", RAID, 528, 2481), 2: ("root-b", RAID, 2481, 4434), 3: ("swap", SWAP, 16, 528),
         4: ("data", LINUX, 4632, END4), 5: ("kernel-a", LINUX, 4434, 4530), 6: ("kernel-b", LINUX, 4530, 4626),
         7: ("config-a", LINUX, 4626, 4628), 8: ("config-b", LINUX, 4628, 4630)}
crc = lambda b: binascii.crc32(b) & 0xffffffff

def gpt():
    n = WANT_SIZE // 512; ents = bytearray(128 * 128); g = uuid.uuid4().bytes_le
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

def find_disk():
    """The newest attached disk that matches; an unplugged disk is no longer listed."""
    l = plistlib.loads(subprocess.check_output(["diskutil", "list", "-plist", "external", "physical"], timeout=30))["WholeDisks"]
    hits = [d for d in l if matches("/dev/" + d)]
    if len(hits) != 1: sys.exit(f"Expected exactly one matching 3 TB USB drive, found {len(hits)}. Nothing was written.")
    return "/dev/" + hits[0]

def mounted(blk):
    out = subprocess.check_output(["/sbin/mount"], text=True, timeout=30)
    return [l for l in out.splitlines() if l.startswith((blk + "s", blk + " "))]

def unmount(blk):
    if not mounted(blk): return  # diskutil can hang even with nothing to do, so ask the kernel's mount table first
    for extra in ([], ["force"]):
        try:
            if subprocess.run(["diskutil", "unmountDisk", *extra, blk], timeout=30).returncode == 0: return
        except subprocess.TimeoutExpired: print("unmount is not responding", flush=True)
    sys.exit("macOS will not release the drive. Unplug it, plug it back in and try again. Nothing was written.")

def matches(dev):
    i = plistlib.loads(subprocess.check_output(["diskutil", "info", "-plist", dev], timeout=30))
    return (i.get("WholeDisk") and not i.get("Internal") and i.get("BusProtocol") == "USB" and i.get("VirtualOrPhysical") != "Virtual"
          and i.get("TotalSize", i.get("Size")) == WANT_SIZE and i.get("MediaName") == WANT_NAME)

def check_disk(dev):
    if not matches(dev): sys.exit(f"REFUSED: {dev} is not the expected 3 TB USB drive. Nothing was written.")

class Progress:
    """Live bar per step: overall percent, speed and time left."""
    def __init__(self, total, steps): self.total, self.steps, self.done, self.n, self.t0, self.last = total, steps, 0, 0, time.time(), 0
    def step(self, label): self.label, self.n, self.s0, self.d0 = label, self.n + 1, time.time(), self.done; self.draw(True)
    def add(self, n): self.done += n; self.draw()
    def draw(self, force=False, end=""):
        now = time.time()
        if not force and now - self.last < 0.2: return
        self.last = now; f = self.done / self.total; el = now - self.t0
        speed = (self.done - self.d0) / max(now - self.s0, .001) / 1e6; left = el / f - el if f > .01 else 0
        bar = "#" * int(f * 24) + "-" * (24 - int(f * 24))
        print(f"\r\033[K[{bar}] {f:4.0%}  {self.n:>2}/{self.steps} {self.label:<31} {speed:5.0f} MB/s  {int(left) // 60}:{int(left) % 60:02} left", end=end, flush=True)
    def finish(self): self.draw(True, "\n")

def main():
    test = len(sys.argv) == 3 and sys.argv[1] == "--test"
    if not test and len(sys.argv) != 2: sys.exit(__doc__)
    if test:
        blk = raw = sys.argv[2]
        if blk.startswith("/dev/"): sys.exit("--test is for files only")
        with open(blk, "wb") as f: f.truncate(WANT_SIZE)
    else:
        blk = find_disk() if sys.argv[1] == "auto" else sys.argv[1]
        if not blk.startswith("/dev/disk") or not blk[9:].isdigit(): sys.exit("target must look like /dev/disk4")
        raw = blk.replace("/dev/disk", "/dev/rdisk"); check_disk(blk)
        if os.geteuid(): sys.exit("run with sudo")
        subprocess.run(["diskutil", "list", blk], timeout=30)
        if input(f"\nThis permanently ERASES everything on {blk}. Type ERASE to continue: ") != "ERASE": sys.exit("Cancelled. Nothing was written.")
        unmount(blk); check_disk(blk)
    pad = lambda b: b + b"\0" * (-len(b) % M)
    root = open(ROOT, "rb").read(); assert len(root) == MD_KIB * 1024, "rootfs size"
    ids, now = struct.unpack("<4I", uuid.uuid4().bytes), int(time.time())
    kern, scr = pad(open(DL + "/uImage", "rb").read()), pad(open(DL + "/boot.scr", "rb").read())
    head, tail = gpt()
    at = lambda i: PARTS[i][2] * M
    jobs = [("swap", at(3), pad(swap_hdr()))]
    for d in (0, 1):  # 0.90 superblock sits directly after the filesystem, 64 KiB before the partition end
        jobs.append((f"system copy {d + 1}/2", at(d + 1), (root + md_sb(d, ids, now)).ljust((PARTS[d + 1][3] - PARTS[d + 1][2]) * M, b"\0")))
    jobs += [("kernel", at(5), kern), ("kernel backup", at(6), kern), ("boot script", at(7), scr), ("boot script backup", at(8), scr)]
    tab = [("backup partition table", WANT_SIZE - M, tail), ("partition table", 0, head)]
    wipe = [("clear old partition table", 0, bytes(M)), ("clear old backup table", WANT_SIZE - M, bytes(M))]
    print("\nWorking. Do not unplug the drive.\n", flush=True)
    bar = Progress(sum(len(d) for _, _, d in wipe + (jobs + tab) * 2), len(wipe) + 2 * len(jobs + tab))
    try: fd = os.open(raw, os.O_RDWR)
    except OSError as e: sys.exit(f"macOS refused to open {raw}: {e.strerror}. Nothing was written.")
    def put(label, off, data):
        bar.step("writing " + label)
        for o in range(0, len(data), 4 * M):
            c = data[o:o + 4 * M]
            if os.pwrite(fd, c, off + o) != len(c): sys.exit("\nSHORT WRITE - do not use this disk yet")
            bar.add(len(c))
        bar.finish()
    for j in wipe + jobs: put(*j)
    os.fsync(fd)
    print("formatting the data partition (no bar for this step)...", flush=True)
    subprocess.run([MK, "-q", "-F", "-t", "ext4", "-b", "4096", "-m", "0", "-L", "data", "-O", "^orphan_file,^metadata_csum_seed",
                    "-E", f"offset={at(4)},lazy_itable_init=1,lazy_journal_init=1", blk, str((PARTS[4][3] - PARTS[4][2]) * 256)],
                   check=True, env={**os.environ, "MKE2FS_CONFIG": P + "/bin/mke2fs.conf"})
    for j in tab: put(*j)
    os.fsync(fd)
    for label, off, data in jobs + tab:
        bar.step("checking " + label)
        for o in range(0, len(data), 4 * M):
            c = data[o:o + 4 * M]
            if os.pread(fd, len(c), off + o) != c: sys.exit(f"\nVERIFY FAILED in {label} - do not boot this disk")
            bar.add(len(c))
        bar.finish()
    os.close(fd)
    print("\nDONE: everything was written and verified. You can unplug the drive.")
if __name__ == "__main__": main()
