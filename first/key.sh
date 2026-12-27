#!/bin/sh
# Forgot the password? Put the drive in any computer and make an empty file called voidcloud-login.txt on the small partition
# that opens there. At the next start VoidCloud writes a link into it that logs you in. Whoever holds the drive holds the box.
for d in /boot/firmware /boot/efi; do
	f=$d/voidcloud-login.txt; [ -f "$f" ] || continue
	i=0; until [ -n "$(hostname -I | tr -d ' ')" ] || [ $i -ge 60 ]; do i=$((i + 1)); sleep 1; done
	if [ -s "$f" ]; then rm -f "$f"; else /usr/local/bin/voidcloud link > "$f"; fi; sync
done
