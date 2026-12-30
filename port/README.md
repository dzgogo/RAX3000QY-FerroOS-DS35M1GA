# RAX3000QY board port for FerroOS

FerroOS (`https://github.com/Heroicus/FerroOS`) is an OpenWrt 25.12 derivative
with its own Rust control plane (`package/zte/*`) and its own UI (ForgeUI,
`ferro-web`). It already targets `qualcommax`/`ipq50xx` and already ships the
`ath11k` + `QCN6122` firmware packages, the NSS datapath and `wpad` variants.

What it does **not** ship is the CMCC RAX3000Q / RAX3000QY board itself. That is
all this directory contains — no distro changes, no third-party tree, no
re-implementation:

| Piece | Path in the target tree | Why the board needs it |
| --- | --- | --- |
| Board DTS | `target/linux/qualcommax/files/arch/arm64/boot/dts/qcom/ipq5018-rax3000q.dts` | IPQ5018 + QCN6122 radios, 3×LAN + 1×WAN conduit ports, LEDs, buttons, 48 MiB SMEM system slot |
| Image profile | `target/linux/qualcommax/image/ipq50xx.mk` (`Device/cmcc_rax3000q`) | FIT/UbiFit image with `NAND_SIZE := 48m`, `IMAGE_SIZE := 49152k` |
| Wi-Fi calibration | `package/firmware/ipq-wifi/src/board-cmcc_rax3000q.{ipq5018,qcn6122}` | board-2.bin for both radios (the generic blob cannot drive this FEM layout) |
| Network map | `.../ipq50xx/base-files/etc/board.d/02_network` | `lan1-3 → eth1`, `wan → eth0` |
| Caldata / MAC | `.../base-files/etc/hotplug.d/firmware/11-ath11k-caldata`, `.../lib/functions/rax-qy.sh` | factory calibration and MACs live in `tzparam`, not in the generic offsets |
| Sysupgrade | `.../base-files/lib/upgrade/platform.sh` | write only the mapped `rootfs` slot, never `BOOTCONFIG` |
| NAND ID | `target/linux/qualcommax/patches-6.12/2500-mtd-spinand-ds35m1ga-qpic.patch` | DS35M1GA (0xE5/0x21) uses QPIC cache ops; without the ID the kernel cannot attach the flash |
| Low-RAM Wi-Fi | `package/kernel/mac80211/patches/ath11k/949-ath11k-low-ram-rings.patch` | shrink ath11k DP rings (TX-comp 32768→2048, RX-DMA 4096→1024, monitor rings) so two radios fit in 256 MiB |
| MAC audit | `.../ipq50xx/base-files/etc/init.d/rax-mac-audit` | records whether eth0/eth1 match the factory mapping; diagnostic only |

`apply.py` performs every edit with exact-match anchors and aborts on any drift,
so a partial port cannot silently ship. The image profile deliberately keeps
`DEVICE_MODEL := RAX3000Q` (the running board's compatible string is
`cmcc,rax3000q`, and sysupgrade matches on it); the QY suffix is carried by the
DTS model string and by `CONFIG_VERSION_PRODUCT`.

Vendor/brand strings in the shipped image are `FerroOS` (distribution) and
`RAX3000QY` (machine name); the build fails if anything else leaks into the
rootfs.
