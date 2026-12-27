#!/usr/bin/env python3
"""Starts an image the way its computer would, and does what its owner does first:   sudo python3 try.py pc | pi | mycloud IMAGE
Works on a copy, so the image stays as it is. A PC is started twice, the old way (BIOS) and the new way (UEFI)."""
import json, os, shutil, signal, subprocess, sys, tempfile, time, urllib.error, urllib.request
kind, image = sys.argv[1:]
def sh(c, **k): return subprocess.run(c, shell=True, capture_output=True, text=True, **k)
def ask(base, path, body=None, token=""):
    r = urllib.request.Request(base + path, None if body is None else json.dumps(body).encode(), {"Authorization": "Bearer " + token} if token else {})
    with urllib.request.urlopen(r, timeout=20) as x: return json.loads(x.read())
def until(f, seconds):
    end = time.time() + seconds
    while time.time() < end:
        try:
            if r := f(): return r
        except (OSError, ValueError): pass
        time.sleep(3)
def owner(base, seconds, big, log):
    began = time.time(); h = until(lambda: ask(base, "/health"), seconds)
    if not h: print(log()[-6000:]); sys.exit(f"{kind}: VoidCloud did not come up")
    print(f"up after {int(time.time() - began)} s", h); assert h.get("open"), "it does not offer the first account"
    t = ask(base, "/setup", {"name": "ann", "password": "not-a-real-one"})["token"]; s = ask(base, "/system", token=t); d = ask(base, "/disks", token=t); print(json.dumps(s)[:600]); print(json.dumps(d)[:900])
    try: ask(base, "/setup", {"name": "bob", "password": "not-a-real-one"}); sys.exit("a second person could take over")
    except urllib.error.HTTPError as e: print("a second first account is refused:", e.code)
    if big: size = max(p["size"] for x in d["disks"] for p in x["parts"]); assert size > big, f"the system does not use the whole drive: {size}"
    print("works", flush=True)
def pc(uefi):
    with tempfile.TemporaryDirectory(dir=".") as t:
        disk = t + "/disk.img"; sh(f"cp --sparse=always {image} {disk}; truncate -s 12G {disk}"); port = 8101 + uefi; out = open(t + "/screen", "wb"); firmware = []
        if uefi: shutil.copyfile("/usr/share/OVMF/OVMF_VARS_4M.fd", t + "/vars"); firmware = ["-drive", "if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd", "-drive", f"if=pflash,format=raw,file={t}/vars"]
        p = subprocess.Popen(["qemu-system-x86_64", "-machine", "q35", *(["-enable-kvm", "-cpu", "host"] if os.path.exists("/dev/kvm") else []), "-smp", "2", "-m", "2048", *firmware, "-drive", f"file={disk},format=raw,if=none,id=d", "-device", "ahci,id=a", "-device", "ide-hd,drive=d,bus=a.0", "-netdev", f"user,id=n,hostfwd=tcp::{port}-:80", "-device", "e1000e,netdev=n", "-display", "none", "-serial", "stdio"], stdin=subprocess.DEVNULL, stdout=out, stderr=out)
        try: print("--", "UEFI" if uefi else "BIOS"); owner(f"http://127.0.0.1:{port}", 420, 9 << 30, lambda: open(t + "/screen", errors="replace").read())
        finally: p.terminate(); p.wait()
def pi():
    """Its own kernel needs a real Raspberry Pi. Everything after the kernel is started here."""
    with tempfile.TemporaryDirectory(dir=".") as t:
        disk = t + "/disk.img"; sh(f"cp --sparse=always {image} {disk}"); loop = sh(f"losetup -Pf --show {disk}").stdout.strip(); root = t + "/root"; os.mkdir(root); sh("udevadm settle"); r = sh(f"mount {loop}p2 {root}"); print(r.stderr)
        assert os.path.exists(root + "/opt/voidcloud-first/new/install.sh") or sh(f"umount -R {root}") and 0, "VoidCloud is not on it"; boot = sh(f"mount {loop}p1 {root}/boot/firmware; ls {root}/boot/firmware").stdout; assert "kernel8.img" in boot and "config.txt" in boot, boot
        out = open(t + "/screen", "wb"); p = subprocess.Popen(["systemd-nspawn", "-q", "-D", root, "--boot", "--machine", "trypi", "--private-users=no", "--capability=all", "--system-call-filter=@known"], stdin=subprocess.DEVNULL, stdout=out, stderr=out)
        try: owner("http://127.0.0.1", 420, 0, lambda: open(t + "/screen", errors="replace").read() + sh(f"journalctl -D {root}/var/log/journal -u voidcloud-first -n 80 --no-pager").stdout)
        finally: sh("machinectl terminate trypi"); p.send_signal(signal.SIGTERM); time.sleep(4); p.poll() is None and p.kill(); sh(f"umount -R {root}; losetup -d {loop}")
def mycloud():
    """There is no way to start this one without the box. So: is every part where its start program looks, and whole?"""
    import mycloud as m
    r = sh(f"sfdisk --verify {image}; sfdisk -J {image}"); print(r.stdout[-3000:]); loop = sh(f"losetup -Prf --show {image}").stdout.strip(); sh("udevadm settle")
    try:
        for n in m.PARTS: assert os.path.exists(f"{loop}p{n}"), f"part {n} is missing"
        x = sh(f"e2fsck -fn {loop}p4"); assert x.returncode == 0, x.stdout; a, b = (open(f"{loop}p{n}", "rb").read() for n in (1, 2)); assert a[:m.MD_KIB * 1024] == b[:m.MD_KIB * 1024], "the two copies of the system differ"
        for n in (5, 6): assert open(f"{loop}p{n}", "rb").read(4) == bytes.fromhex("27051956"), "no kernel"
        with tempfile.TemporaryDirectory() as t:
            x = sh(f"mount -o ro,noload,sizelimit={m.MD_KIB * 1024} {loop}p1 {t}"); assert x.returncode == 0, x.stderr; assert os.path.exists(t + "/opt/voidcloud-first/new/install.sh") and os.path.islink(t + "/etc/systemd/system/multi-user.target.wants/voidcloud-first.service"); print(open(t + "/etc/fstab").read()); sh(f"umount {t}")
    finally: sh(f"losetup -d {loop}")
    print("every part is in its place. Not started: that needs the real box")
if kind == "pc": pc(0); pc(1)
else: {"pi": pi, "mycloud": mycloud}[kind]()
