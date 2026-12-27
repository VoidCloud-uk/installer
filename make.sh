#!/bin/sh
# Makes a drive image with VoidCloud on it, ready to start:   sudo sh make.sh pc | pi | mycloud
# For Debian or Ubuntu, on the kind of processor the image is for (mycloud: any). GitHub does this, see .github/workflows/build.yml.
set -eu
KIND=$1; HERE=$(cd "$(dirname "$0")" && pwd); OUT=$HERE/out; W=$(mktemp -d); R=$W/root; mkdir -p "$OUT" "$R"; LOOP=
NEED="python3 nftables iproute2 openssh-client openssl smartmontools util-linux fdisk e2fsprogs ca-certificates dbus curl"
end() {  # nothing is deleted while a drive is still attached below it
	sync; i=0; while mountpoint -q "$R"; do umount -R "$R" 2>/dev/null && continue; i=$((i + 1)); [ $i -lt 20 ] || { echo "$R can't be taken off, so it is left as it is" >&2; findmnt -R "$R" >&2; exit 1; }; sleep 1; done
	[ -z "$LOOP" ] || losetup -d "$LOOP"; LOOP=; rm -rf --one-file-system "$W"
}
trap end EXIT
inside() { chroot "$R" env DEBIAN_FRONTEND=noninteractive LC_ALL=C PATH=/usr/sbin:/usr/bin:/sbin:/bin "$@"; }
binds() { mount -t proc proc "$R/proc"; mount -t sysfs sysfs "$R/sys"; mount --bind /dev "$R/dev"; mount -t devpts devpts "$R/dev/pts" -o newinstance,ptmxmode=0666 2>/dev/null || mount --bind /dev/pts "$R/dev/pts"; }
get() { curl -fsSL --retry 5 -o "$2" "$1"; }

voidcloud() {  # the newest signed version goes along, and is put in place at the first start
	mkdir -p "$W/v" "$R/opt/voidcloud-first/new"
	if [ -n "${VOIDCLOUD_TREE:-}" ]; then cp -R "$VOIDCLOUD_TREE/." "$R/opt/voidcloud-first/new/"  # a server folder, to try things
	else
		get https://codeload.github.com/VoidCloud-uk/VoidCloud/tar.gz/refs/heads/release "$W/all"; tar -xzf "$W/all" -C "$W/v" --strip-components=1
		ssh-keygen -Y verify -f "$HERE/release.pub" -I voidcloud -n voidcloud-update -s "$W/v/voidcloud.sig" < "$W/v/voidcloud.tar.gz"
		tar -xzf "$W/v/voidcloud.tar.gz" -C "$R/opt/voidcloud-first/new" --no-same-owner
	fi
	[ ! -d "$R/etc/cloud/cloud.cfg.d" ] || echo 'preserve_hostname: true' > "$R/etc/cloud/cloud.cfg.d/99-voidcloud.cfg"
	chown -R 0:0 "$R/opt/voidcloud-first"
	install -m 755 "$HERE/first/start.sh" "$HERE/first/key.sh" "$R/opt/voidcloud-first/"; install -m 644 "$HERE"/first/*.service "$R/etc/systemd/system/"
	mkdir -p "$R/etc/systemd/system/multi-user.target.wants"; for u in first key; do ln -sf /etc/systemd/system/voidcloud-$u.service "$R/etc/systemd/system/multi-user.target.wants/"; done
	echo voidcloud > "$R/etc/hostname"; sed -i '/^127\.0\.1\.1/d' "$R/etc/hosts"; printf '127.0.1.1\tvoidcloud\n' >> "$R/etc/hosts"
	printf 'VoidCloud\n\n  Open http://voidcloud.local or http://\\4 on your phone or computer.\n\n' > "$R/etc/issue"; : > "$R/etc/machine-id"; rm -f "$R"/etc/ssh/ssh_host_*
	sed -i 's/^root:[^:]*:/root:!*:/' "$R/etc/shadow"  # nobody logs in to the system itself with a password others know
}

pc() {
	IMG=$OUT/voidcloud-pc.img; rm -f "$IMG"; truncate -s 3400M "$IMG"
	printf 'label: gpt\nstart=1MiB, size=1MiB, type=21686148-6449-6E6F-744E-656564454649\nsize=200MiB, type=C12A7328-F81F-11D2-BA4B-00A0C93EC93B\ntype=0FC63DAF-8483-4772-8E79-3D69D8477DE4\n' | sfdisk -q "$IMG"
	LOOP=$(losetup -Pf --show "$IMG"); udevadm settle; mkfs.vfat -F 32 -n VOIDBOOT "${LOOP}p2" >/dev/null; mkfs.ext4 -q -L voidcloud "${LOOP}p3"
	mount "${LOOP}p3" "$R"; mkdir -p "$R/boot/efi"; mount "${LOOP}p2" "$R/boot/efi"
	debootstrap --variant=minbase --components=main,non-free-firmware --include=systemd,systemd-sysv,udev,kmod,ca-certificates trixie "$R" https://deb.debian.org/debian
	printf 'deb https://deb.debian.org/debian trixie main contrib non-free-firmware\ndeb https://deb.debian.org/debian trixie-updates main contrib non-free-firmware\ndeb https://security.debian.org/debian-security trixie-security main contrib non-free-firmware\n' > "$R/etc/apt/sources.list"
	printf 'UUID=%s / ext4 defaults,noatime 0 1\nUUID=%s /boot/efi vfat umask=0077 0 2\n' "$(blkid -s UUID -o value "${LOOP}p3")" "$(blkid -s UUID -o value "${LOOP}p2")" > "$R/etc/fstab"
	binds; cp /etc/resolv.conf "$R/etc/resolv.conf.new"; rm -f "$R/etc/resolv.conf"; mv "$R/etc/resolv.conf.new" "$R/etc/resolv.conf"
	inside apt-get -q update; inside apt-get -qy --no-install-recommends install $NEED linux-image-amd64 initramfs-tools grub-efi-amd64-bin grub-pc-bin grub2-common grub-efi-amd64-signed shim-signed firmware-linux-nonfree firmware-realtek firmware-misc-nonfree firmware-bnx2 firmware-bnx2x intel-microcode amd64-microcode iputils-ping less nano
	inside apt-get -qy upgrade; inside apt-get -qy --no-install-recommends install libpam-systemd systemd-timesyncd
	inside apt-get -qy --no-install-recommends install systemd-resolved || true; inside dpkg --configure -a  # last, because names can't be looked up in here after it
	printf 'GRUB_DEFAULT=0\nGRUB_TIMEOUT=2\nGRUB_DISTRIBUTOR=VoidCloud\nGRUB_CMDLINE_LINUX_DEFAULT="quiet"\nGRUB_CMDLINE_LINUX="console=ttyS0 console=tty0 panic=30"\n' > "$R/etc/default/grub"
	inside grub-install --target=i386-pc "$LOOP"; inside grub-install --target=x86_64-efi --efi-directory=/boot/efi --removable --uefi-secure-boot --no-nvram; inside update-grub
	mkdir -p "$R/etc/systemd/network"; printf '[Match]\nType=ether\nName=en* eth*\n\n[Network]\nDHCP=yes\n' > "$R/etc/systemd/network/20-cable.network"
	inside systemctl enable systemd-networkd systemd-resolved systemd-timesyncd nftables; voidcloud
	inside apt-get clean; rm -rf "$R"/var/lib/apt/lists/*; rm -f "$R/etc/resolv.conf"; ln -s ../run/systemd/resolve/stub-resolv.conf "$R/etc/resolv.conf"; fstrim "$R" || true
}

pi() {
	IMG=$OUT/voidcloud-raspberry-pi.img; rm -f "$IMG"; get https://downloads.raspberrypi.com/raspios_lite_arm64_latest "$W/pi.xz"; get https://downloads.raspberrypi.com/raspios_lite_arm64_latest.sha256 "$W/sum" && [ "$(cut -d' ' -f1 "$W/sum")" = "$(sha256sum "$W/pi.xz" | cut -d' ' -f1)" ]
	xz -dc "$W/pi.xz" > "$IMG"; rm "$W/pi.xz"; truncate -s +600M "$IMG"; echo ', +' | sfdisk -q -N 2 "$IMG"
	LOOP=$(losetup -Pf --show "$IMG"); udevadm settle; e2fsck -fp "${LOOP}p2" || [ $? -le 2 ]; resize2fs "${LOOP}p2"; mount "${LOOP}p2" "$R"; mkdir -p "$R/boot/firmware"; mount "${LOOP}p1" "$R/boot/firmware"
	binds; mv "$R/etc/resolv.conf" "$R/etc/resolv.conf.was" 2>/dev/null || true; cp /etc/resolv.conf "$R/etc/resolv.conf"
	inside apt-get -q update; inside apt-get -qy --no-install-recommends install $NEED; inside apt-get clean; rm -rf "$R"/var/lib/apt/lists/*; rm "$R/etc/resolv.conf"; mv "$R/etc/resolv.conf.was" "$R/etc/resolv.conf" 2>/dev/null || true
	for u in userconfig.service; do ln -sf /dev/null "$R/etc/systemd/system/$u"; done  # it would ask for a name on a screen that nobody has
	voidcloud
}

mycloud() {  # see mycloud.py for how the drive is laid out
	FROM=https://github.com/sq6emm/wdmycloud-gen1-debian/releases/download/v0.1; for f in uImage boot.scr rootfs.img.xz; do get $FROM/$f "$W/$f"; done; (cd "$W" && grep -E ' (uImage|boot.scr|rootfs.img.xz)$' "$HERE/mycloud.sums" | sha256sum -c -)
	xz -dc "$W/rootfs.img.xz" > "$W/rootfs.img"; mount -o loop "$W/rootfs.img" "$R"
	mkdir -p "$R/etc/systemd/system/ssh.service.d"; printf '[Service]\nExecStartPre=\nExecStartPre=/usr/bin/ssh-keygen -A\nExecStartPre=/usr/sbin/sshd -t\n' > "$R/etc/systemd/system/ssh.service.d/hostkeys.conf"
	printf '/dev/md0   /          ext3  defaults,noatime         0 1\n/dev/sda3  none       swap  sw,nofail                0 0\n/dev/sda4  /srv/data  ext4  defaults,noatime,nofail,x-systemd.device-timeout=30s  0 2\nproc       /proc      proc  defaults                 0 0\n' > "$R/etc/fstab"
	find "$R" -xdev -uid 1001 -exec chown -h 0:0 {} + ; find "$R/etc" "$R/usr/local" -xdev -type f -perm /022 -exec chmod go-w {} +
	voidcloud; sync; umount "$R"; python3 -I "$HERE/mycloud.py" "$W" "$OUT/voidcloud-mycloud-gen1.img"; IMG=$OUT/voidcloud-mycloud-gen1.img
}
"$KIND"; end; trap - EXIT; LOOP=
ls -lh "$IMG"
