# VoidCloud installer

Writes the system [VoidCloud](https://github.com/VoidCloud-uk/VoidCloud) runs on, Debian 13, to the drive of a first-generation WD My Cloud. For a Mac with Apple silicon.

**It erases the whole drive.** It only accepts a drive with the exact size and name set at the top of `flash.py` (`WANT_SIZE`, `WANT_NAME`). Change those to yours, and look twice.

    sudo python3 flash.py auto           find the drive and write to it
    python3 flash.py --test FILE         write to a file instead, to try it

| Path | What |
|---|---|
| `flash.py` | Makes the partitions and writes the system |
| `patch_rootfs.py` | Fixes in the image, so that it starts and answers over SSH |
| `nomount.swift` | Keeps macOS away from the drive meanwhile. `bin/nomount` is made from it |
| `bin/` | `mke2fs`, `debugfs` and `e2fsck` from [e2fsprogs](https://e2fsprogs.sourceforge.net) 1.47.4, under the GPL version 2 |

The image is not in here. It is [release v0.1 of sq6emm/wdmycloud-gen1-debian](https://github.com/sq6emm/wdmycloud-gen1-debian/releases/tag/v0.1). `flash.py` expects its files in `downloads/debian13-gen1-v0.1/`, and the unpacked and fixed image as `build/rootfs.img`.

Then put VoidCloud on the box: `./void setup IP`.
