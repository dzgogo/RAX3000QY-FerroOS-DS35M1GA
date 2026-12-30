# RAX3000QY-FerroOS-DS35M1GA

GitHub Actions build of **FerroOS 6.1.5** for the **CMCC RAX3000Q / RAX3000QY**
(IPQ5018 + QCN6122, 256 MiB RAM, 128 MiB DS35M1GA SPI-NAND, 48 MiB SMEM system
slot).

FerroOS is the base: the workflow checks out `Heroicus/FerroOS` at a pinned
commit and builds that tree. The only things this repository adds are the board
pieces FerroOS does not have — DTS, image profile, calibration blobs, caldata
hooks and two driver patches — kept in [`port/`](port/README.md) and applied by
`port/apply.py`. The shipped image carries no other distribution name and no
third-party project name: it is `FerroOS` with `RAX3000QY` as the machine name.

## What gets built

| Artifact | Meaning |
| --- | --- |
| `FerroOS-qualcommax-ipq50xx-cmcc_rax3000q-squashfs-sysupgrade.bin` | sysupgrade from an existing FerroOS/OpenWrt install on this board |
| `…-squashfs-factory.ubi` | factory image for the vendor U-Boot / UBI layout |
| `…-initramfs.itb` | RAM-only image, for recovery and diagnosis |
| `…manifest`, `config.full`, `ferroos-commit.txt` | package list and provenance |

The Action artifact is named `RAX3000QY-FerroOS-YYYYMMDDHH` (Beijing time), and
the run fails if the sysupgrade image exceeds the 48 MiB slot.

## User space

ForgeUI (`ferro-web`) is the only UI — there is no LuCI. `zte-core` supplies the
Rust multi-call binary (ferro-apid, ferro-ops, zte-ota …), and `mihomo`
(Clash Meta) is pre-baked into the read-only squashfs because FerroOS' runtime
installer refuses to unpack a 60 MiB core into a 48 MiB overlay.

Board-specific additions in `packages/rax-support`:

* `/etc/config/system` — hostname `RAX3000QY`, `Asia/Shanghai`, NTP servers,
  64 KiB ring buffers (the build drops the distro settings package that
  normally provides this);
* `/etc/zwrt_version` — `6.1.5`, so every FerroOS version surface agrees;
* `rax-diag` + `/usr/bin/rax-diag-loop` — 30 s memory/route/process sampling to
  tmpfs, flushed to `/etc/rax-diag` on a 10 min timer or immediately when the
  default route disappears, a daemon dies, or `MemAvailable` drops below 12 MiB;
* `/etc/uci-defaults/98-rax-support` — first boot: disable the `mihomo` and
  `swanctl` init scripts (both are installed but must not autostart on 256 MiB),
  enable the diagnostic recorder.

## Running a build

Actions → **FerroOS-RAX3000QY** → *Run workflow*:

| Input | Default | Notes |
| --- | --- | --- |
| `ferroos_ref` | pinned commit `5ab08bd…` | branch/tag/SHA is accepted; the pinned default is what is verified |
| `jobs` | `4` | parallel make jobs |
| `bake_mihomo` | `true` | pre-bake the Mihomo core (~14.6 MiB in `root.squashfs`) |

Feeds are pinned in `configs/feeds.pinned.conf`. Nothing is flashed and no
Release is published by the workflow.

## Known limits

1. **48 MiB slot.** Everything lives in one SMEM system slot; the build aborts
   if the sysupgrade image crosses 48 MiB. New packages must be paid for.
2. **256 MiB RAM.** Two ath11k radios plus Rust daemons are tight; that is why
   the ath11k rings are shrunk, `zram` is enabled, and `mihomo`/`swanctl` stay
   installed-but-stopped until you start them.
3. **No USB, no SD.** The board has neither, so the target defaults that only
   serve removable media are stripped.
4. **Board identity.** The image profile keeps `DEVICE_MODEL := RAX3000Q`
   because the running board reports the compatible `cmcc,rax3000q`; renaming it
   would break `sysupgrade` matching. The QY name is in the DTS model,
   `CONFIG_VERSION_PRODUCT` and the hostname.
