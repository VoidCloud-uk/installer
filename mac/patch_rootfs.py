"""Apply the VoidCloud fixes to an unpacked rootfs.img, using debugfs (no root needed)."""
import json, os, re, subprocess, sys, tempfile
img, tree = sys.argv[1], json.load(open(sys.argv[2]))
DBG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bin", "debugfs")
def dbg(cmds, write=False):
    with tempfile.NamedTemporaryFile("w", suffix=".cmd", delete=False) as f: f.write("\n".join(cmds) + "\n")
    r = subprocess.run([DBG] + (["-w"] if write else []) + ["-f", f.name, img], capture_output=True, text=True)
    os.unlink(f.name); return r.stdout + r.stderr
FILES = {
 # upstream runs `sshd -t` before the host keys exist, so ssh fails on first boot
 "/etc/systemd/system/ssh.service.d/hostkeys.conf":
  "[Service]\nExecStartPre=\nExecStartPre=/usr/bin/ssh-keygen -A\nExecStartPre=/usr/sbin/sshd -t\n",
 # nofail: a data/swap problem must not stop the box from reaching SSH
 "/etc/fstab":
  "/dev/md0   /          ext3  defaults,noatime         0 1\n"
  "/dev/sda3  none       swap  sw,nofail                0 0\n"
  "/dev/sda4  /srv/data  ext4  defaults,noatime,nofail,x-systemd.device-timeout=30s  0 2\n"
  "proc       /proc      proc  defaults                 0 0\n",
}
for path, text in FILES.items():
    with tempfile.NamedTemporaryFile("w", delete=False) as f: f.write(text)
    dbg([f"rm {path}", f"write {f.name} {path}", f"sif {path} mode 0100644", f"sif {path} uid 0", f"sif {path} gid 0"], True)
    os.unlink(f.name)
    assert text in dbg([f"cat {path}"]), path
# overlay paths kept the build user's uid 1001 and group-writable modes
pre = "rootfs/overlay"
paths = [t["path"][len(pre):] for t in tree["tree"] if t["path"].startswith(pre + "/")]
def owners():
    out = {}
    for p in paths:
        s = dbg([f"stat {p}"]); m = re.search(r"Type: (\w+)\s+Mode:\s+0?(\d+).*?User:\s+(\d+)\s+Group:\s+(\d+)", s, re.S)
        assert m, (p, s); out[p] = (m[1], int(m[2], 8), int(m[3]), int(m[4]))
    return out
cmds = []
for p, (t, mode, u, g) in owners().items():
    full = (0o040000 if t == "directory" else 0o100000) | (mode & ~0o022)
    cmds += [f"sif {p} uid 0", f"sif {p} gid 0", f"sif {p} mode 0{full:o}"]
dbg(cmds, True)
bad = {p: v for p, v in owners().items() if v[2] or v[3] or v[1] & 0o022}
assert not bad, bad
print("patched", len(FILES), "files; fixed ownership on", len(paths), "paths")
