#!/bin/sh
# Runs once, when a drive with VoidCloud starts for the first time: uses the whole drive, then puts VoidCloud in place.
# Runs again at the next start if it did not get to its end.
set -u
cd /opt/voidcloud-first || exit 1
say() { echo "VoidCloud: $1"; [ ! -w /dev/tty1 ] || printf '  %s\n' "$1" > /dev/tty1; }
grow() {  # the last partition, up to the end of the drive
	part=$1; disk=/dev/$(lsblk -no PKNAME "$part"); n=$(cat "/sys/class/block/$(basename "$part")/partition")
	sfdisk --relocate gpt-bak-std "$disk" >/dev/null 2>&1; echo ', +' | sfdisk --no-reread --force -N "$n" "$disk" >/dev/null 2>&1; partx -u "$disk" 2>/dev/null; resize2fs "$part" >/dev/null 2>&1 || true
}
say "Getting ready for the first time. This takes a few minutes."
if [ -f /etc/wdmycloud-release ]; then
	at=$(findmnt -no SOURCE /srv/data) && { umount /srv/data; grow "$at"; e2fsck -fp "$at" >/dev/null 2>&1; resize2fs "$at" >/dev/null 2>&1; mount /srv/data; }
elif [ ! -f /etc/rpi-issue ]; then grow "$(findmnt -no SOURCE /)"; fi  # Raspberry Pi OS does it by itself
install -d -m 700 /etc/voidcloud; [ -d /srv/data/voidcloud/private/accounts ] || touch /etc/voidcloud/fresh  # the first person at home makes the first account
i=0; until [ -n "$(hostname -I | tr -d ' ')" ] || [ $i -ge 60 ]; do i=$((i + 1)); sleep 1; done
if (cd new && VOIDCLOUD_BY_HAND=1 sh install.sh); then
	rm -rf new; systemctl disable voidcloud-first.service >/dev/null 2>&1; rm -f /etc/systemd/system/voidcloud-first.service
	say "Ready. Open http://$(cat /etc/hostname).local or http://$(hostname -I | cut -d' ' -f1) on your phone or computer."
else say "That did not work. It tries again at the next start."; exit 1; fi
