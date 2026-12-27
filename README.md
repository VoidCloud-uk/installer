# VoidCloud installer

A drive with [VoidCloud](https://github.com/VoidCloud-uk/VoidCloud) ready on it. Write it, put it in, switch on, open the page.

## 1. Get the file for your computer

They are under [Releases](https://github.com/VoidCloud-uk/installer/releases/latest).

| File | For |
|---|---|
| `voidcloud-pc.img.xz` | Ordinary PCs, mini PCs and old laptops, 64-bit |
| `voidcloud-raspberry-pi.img.xz` | Raspberry Pi 3, 4 and 5 |
| `voidcloud-mycloud-gen1.img.xz` | The first WD My Cloud, with one drive |

## 2. Write it to a drive

**This erases that drive.** Use a program such as [balenaEtcher](https://etcher.balena.io) or Raspberry Pi Imager ("Use custom"), choose the file and the drive, and look twice at the drive's name and size. A PC can start from an SSD, a hard drive or a good USB stick. For a My Cloud, take its drive out and connect it over USB or SATA.

## 3. Switch it on

Put the drive in, connect the network cable, and switch on. The first start takes a few minutes. Then open **http://voidcloud.local** on your phone or computer and make your account. The first person at home who opens it does that, so don't leave it waiting.

It uses the whole drive by itself, and VoidCloud keeps itself up to date from then on.

- **The page doesn't open?** Look in your router for a device called `voidcloud` and open its address.
- **Forgot your password?** Put the drive in any computer, make an empty file called `voidcloud-login.txt` on the small partition that shows up, and start from the drive again. After that there is a link in that file. Not on a My Cloud.
- **Wi-Fi** is not set up. Use a cable.
- **Already have Debian, Ubuntu or Raspberry Pi OS?** You don't need any of this, see [VoidCloud](https://github.com/VoidCloud-uk/VoidCloud).

## What is tested

GitHub starts the PC image after every change, both the old way (BIOS) and the new way (UEFI), makes an account and checks that it uses the whole drive. The Raspberry Pi image is started without its own kernel, which needs a real Pi. The My Cloud image is only checked for having everything in the right place.

## Making them yourself

| Path | What |
|---|---|
| `make.sh` | Makes an image: `sudo sh make.sh pc`, on Debian or Ubuntu |
| `first/` | What runs at the first start |
| `mycloud.py` | Where everything goes on the drive of a My Cloud |
| `try.py` | Starts an image and tries it |
| `mac/` | The older way for a My Cloud, from a Mac. It writes one exact drive, set at the top of `flash.py` |

The PC image is Debian 13, the one for the Pi is Raspberry Pi OS Lite. The system for the My Cloud is [release v0.1 of sq6emm/wdmycloud-gen1-debian](https://github.com/sq6emm/wdmycloud-gen1-debian/releases/tag/v0.1). `mac/bin/` has programs from [e2fsprogs](https://e2fsprogs.sourceforge.net) 1.47.4, under the GPL version 2.

## Licence

[MIT](LICENSE), for everything here except `e2fsck`, `debugfs` and `mke2fs` in `mac/bin/`, which are from e2fsprogs and stay under the GPL version 2. The systems inside the images keep their own licences.
