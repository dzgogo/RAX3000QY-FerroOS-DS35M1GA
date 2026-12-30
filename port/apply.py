#!/usr/bin/env python3
"""Graft CMCC RAX3000QY (IPQ5018 + QCN6122, DS35M1GA NAND) support onto a
FerroOS tree.

FerroOS already carries everything else this board needs: the qualcommax /
ipq50xx target, the ath11k + QCN6122 firmware packages, NSS datapath, and its
own Rust user space (package/zte). What it does not carry is the board itself,
so this script adds exactly that:

  * the board DTS and the two ipq-wifi calibration blobs,
  * one ipq50xx image profile (48 MiB SMEM slot, FIT/UbiFit),
  * board hooks: 02_network, 11-ath11k-caldata, upgrade/platform.sh,
  * two kernel/driver patches: DS35M1GA SPI-NAND ID and low-RAM ath11k rings,
  * the tree prerequisites that only make sense for this target (zte-core
    target whitelist, no USB/removable media in the target defaults).

Every edit is anchored on an exact snippet and fails loudly when FerroOS moves
under us, so a silent half-port can never ship. Nothing here is board-agnostic:
run it once, on a clean checkout.

Usage: apply.py <openwrt-tree> [port-dir]
"""

import pathlib
import shutil
import stat
import sys

BOARD = "cmcc_rax3000q"
COMPAT = "cmcc,rax3000q"

DEVICE_BLOCK = """
# CMCC RAX3000Q / RAX3000QY (IPQ5018 + QCN6122, 256 MiB RAM, 128 MiB SPI-NAND).
# Keeps the vendor 48 MiB SMEM system slot and the FIT/UbiFit identity; the
# board reports the compatible "cmcc,rax3000q", so the image stem follows it.
define Device/cmcc_rax3000q
\t$(call Device/FitImage)
\t$(call Device/UbiFit)
\tDEVICE_VENDOR := CMCC
\tDEVICE_MODEL := RAX3000Q
\tDEVICE_DTS_CONFIG := config@mp02.1
\tSOC := ipq5018
\tBLOCKSIZE := 128k
\tPAGESIZE := 2048
\tNAND_SIZE := 48m
\tIMAGE_SIZE := 49152k
\tDEVICE_PACKAGES := ath11k-firmware-ipq5018-qcn6122 ipq-wifi-cmcc_rax3000q
endef
TARGET_DEVICES += cmcc_rax3000q
"""

NETWORK_CASE = """\t%s)
\t\tucidef_set_interfaces_lan_wan "lan1 lan2 lan3" "wan"
\t\tucidef_set_network_device_conduit "lan1" "eth1"
\t\tucidef_set_network_device_conduit "lan2" "eth1"
\t\tucidef_set_network_device_conduit "lan3" "eth1"
\t\tucidef_set_network_device_conduit "wan" "eth0"
\t\t;;
""" % COMPAT

UPGRADE_CASE = """\t%s)
\t\t# Only rewrite the currently mapped system slot; never touch BOOTCONFIG.
\t\tCI_UBIPART="rootfs"
\t\tnand_do_upgrade "$1"
\t\t;;
""" % COMPAT

CAL_IPQ5018 = """\t%s)
\t\tcaldata_extract "0:art" 0x1000 0x20000
\t\twlan_mac=$(rax_qy_mac 2)
\t\tif [ -n "$wlan_mac" ]; then
\t\t\tath11k_patch_mac "$wlan_mac" 0
\t\t\tath11k_set_macflag
\t\tfi
\t\t;;
""" % COMPAT

CAL_QCN6122 = """\t%s)
\t\tcaldata_extract "0:art" 0x26800 0x20000
\t\twlan_mac=$(rax_qy_mac 3)
\t\tif [ -n "$wlan_mac" ]; then
\t\t\tath11k_patch_mac "$wlan_mac" 0
\t\t\tath11k_set_macflag
\t\tfi
\t\t;;
""" % COMPAT

DEFAULTS_OLD = (
    "\tkmod-usb3 kmod-usb-dwc3 kmod-usb-dwc3-qcom \\\n"
    "\tkmod-leds-gpio kmod-gpio-button-hotplug \\\n"
    "\tkmod-qca-nss-dp kmod-ath11k-ahb \\\n"
    "\twpad-basic-mbedtls uboot-envtools \\\n"
    "\te2fsprogs kmod-fs-ext4 losetup\n"
)
# No USB host, no SD slot, no removable media on this board: every default that
# only exists to serve them is dead weight in a 48 MiB slot.
DEFAULTS_NEW = (
    "\tkmod-leds-gpio kmod-gpio-button-hotplug \\\n"
    "\tkmod-qca-nss-dp kmod-ath11k-ahb \\\n"
    "\twpad-openssl uboot-envtools\n"
)

FILES = [
    "target/linux/qualcommax/files/arch/arm64/boot/dts/qcom/ipq5018-rax3000q.dts",
    "target/linux/qualcommax/ipq50xx/base-files/lib/functions/rax-qy.sh",
    "target/linux/qualcommax/ipq50xx/base-files/etc/init.d/rax-mac-audit",
    "package/firmware/ipq-wifi/src/board-cmcc_rax3000q.ipq5018",
    "package/firmware/ipq-wifi/src/board-cmcc_rax3000q.qcn6122",
]

KERNEL_PATCH = ("2500-mtd-spinand-ds35m1ga-qpic.patch",
                "target/linux/qualcommax/patches-6.12")
DRIVER_PATCH = ("949-ath11k-low-ram-rings.patch",
                "package/kernel/mac80211/patches/ath11k")


def die(msg):
    sys.exit("ERROR: " + msg)


def edit(tree, rel, pairs):
    path = tree / rel
    if not path.is_file():
        die(f"{rel} is missing from the tree")
    text = path.read_text()
    for old, new, expected in pairs:
        seen = text.count(old)
        if seen != expected:
            die(f"{rel}: expected {expected} occurrence(s) of {old!r}, found {seen}")
        text = text.replace(old, new)
    path.write_text(text)
    print(f"patched {rel}")


def install(tree, port, rel):
    src = port / "files" / rel
    dst = tree / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    if src.suffix in (".sh",) or rel.endswith("rax-mac-audit"):
        dst.chmod(dst.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    print(f"installed {rel} ({dst.stat().st_size} bytes)")


def main():
    if len(sys.argv) < 2:
        die("usage: apply.py <openwrt-tree> [port-dir]")
    tree = pathlib.Path(sys.argv[1]).resolve()
    port = pathlib.Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else pathlib.Path(__file__).resolve().parent
    if not (tree / "target/linux/qualcommax").is_dir():
        die(f"{tree} does not look like a FerroOS/OpenWrt tree")

    for rel in FILES:
        install(tree, port, rel)

    for name, where in (KERNEL_PATCH, DRIVER_PATCH):
        dst = tree / where / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(port / "patches" / name, dst)
        print(f"installed patch {where}/{name}")

    # --- image profile -----------------------------------------------------
    image = tree / "target/linux/qualcommax/image/ipq50xx.mk"
    text = image.read_text()
    if f"define Device/{BOARD}" in text:
        die("image profile already present; refusing to graft twice")
    image.write_text(text.rstrip("\n") + "\n" + DEVICE_BLOCK)
    print(f"added Device/{BOARD}")

    # --- board.d / hotplug / sysupgrade hooks ------------------------------
    edit(tree, "target/linux/qualcommax/ipq50xx/base-files/etc/board.d/02_network", [
        ("{\n\tlocal board=\"$1\"\n\tcase $board in\n",
         "{\n\tlocal board=\"$1\"\n\tcase $board in\n" + NETWORK_CASE, 1),
    ])

    edit(tree, "target/linux/qualcommax/ipq50xx/base-files/lib/upgrade/platform.sh", [
        ("platform_do_upgrade() {\n\tcase \"$(board_name)\" in\n",
         "platform_do_upgrade() {\n\tcase \"$(board_name)\" in\n" + UPGRADE_CASE, 1),
    ])

    edit(tree, "package/firmware/ipq-wifi/Makefile", [
        ("\tcmcc_mr3000d-ci \\\n", "\tcmcc_mr3000d-ci \\\n\t" + BOARD + " \\\n", 1),
        ("$(eval $(call generate-ipq-wifi-package,cmcc_mr3000d-ci,CMCC MR3000D-CI))\n",
         "$(eval $(call generate-ipq-wifi-package,cmcc_mr3000d-ci,CMCC MR3000D-CI))\n"
         "$(eval $(call generate-ipq-wifi-package,%s,CMCC RAX3000Q))\n" % BOARD, 1),
    ])

    # The caldata script has one board case per firmware blob; the QY factory
    # MACs live in tzparam, so rax-qy.sh is sourced only on this board.
    cal = "target/linux/qualcommax/ipq50xx/base-files/etc/hotplug.d/firmware/11-ath11k-caldata"
    path = tree / cal
    text = path.read_text()
    hook = ". /lib/functions/caldata.sh\n"
    if text.count(hook) != 1:
        die(f"{cal}: cannot find the caldata.sh source line")
    text = text.replace(
        hook, hook + '[ "$(board_name)" != "%s" ] || . /lib/functions/rax-qy.sh\n' % COMPAT)

    split = '"ath11k/QCN6122/hw1.0/cal-ahb-b00a040.wifi.bin")'
    if text.count(split) != 1:
        die(f"{cal}: QCN6122 firmware case not found")
    head, tail = text.split(split)
    anchor = "\tcmcc,mr3000d-ci)\n"
    for part, case, label in ((head, CAL_IPQ5018, "IPQ5018"), (split + tail, CAL_QCN6122, "QCN6122")):
        if part.count(anchor) < 1:
            die(f"{cal}: no cmcc,mr3000d-ci anchor in the {label} block")
        part = part.replace(anchor, case + anchor, 1)
        if label == "IPQ5018":
            head = part
        else:
            tail = part[len(split):]
    path.write_text(head + split + tail)
    print(f"patched {cal}")

    # --- target defaults: this board has no USB and no SD slot --------------
    edit(tree, "target/linux/qualcommax/Makefile", [
        (DEFAULTS_OLD, DEFAULTS_NEW, 1),
    ])

    # --- zte-core must be selectable/built on qualcommax -------------------
    edit(tree, "package/zte/zte-core/Makefile", [
        ("TARGET_rtl9617c)", "TARGET_rtl9617c||TARGET_qualcommax_ipq50xx)", 1),
        # A CI runner has no ~/.cargo cache, so the offline flag has to go.
        ("--offline --locked", "--locked", 1),
    ])

    print("port applied")


if __name__ == "__main__":
    main()
