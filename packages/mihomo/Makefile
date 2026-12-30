#
# Pre-baked Mihomo (Clash Meta) core for FerroOS on CMCC RAX3000QY.
#
# Why this exists: FerroOS installs the core at runtime from the upstream
# release, but refuses to do so unless /overlay has >= 48 MiB free. This board's
# system slot is 48 MiB in total (kernel 5.3 MiB + root.squashfs), so the gate
# can never be satisfied while the core itself unpacks to ~60 MiB. Baking the
# same upstream release into the read-only squashfs (xz ratio ~4.1 -> ~14.6 MiB)
# lets ferro-apid detect /usr/bin/mihomo and list the engine as installed, while
# only configs and rules live on the overlay.
#
# The binary is NOT stored in git: .github/workflows/build.yml downloads
# mihomo-linux-arm64-v1.19.36.gz (sha256 pinned there) into
# files/usr/bin/mihomo before the build starts.
#
include $(TOPDIR)/rules.mk

PKG_NAME:=mihomo
PKG_VERSION:=1.19.36
PKG_RELEASE:=1
PKG_LICENSE:=GPL-3.0-only

include $(INCLUDE_DIR)/package.mk

define Package/mihomo
  SECTION:=net
  CATEGORY:=Network
  TITLE:=Mihomo (Clash Meta) transparent proxy core, pre-baked
  URL:=https://github.com/MetaCubeX/mihomo
  DEPENDS:=+libc
endef

define Package/mihomo/description
 Pre-baked Mihomo (Clash Meta) core for FerroOS. Ships the upstream arm64
 release binary, the FerroOS-managed procd init script and a minimal
 placeholder config, so the app store lists it as installed without the
 runtime "/overlay >= 48 MiB" gate that this 48 MiB UBI slot cannot satisfy.
endef

define Build/Prepare
	mkdir -p $(PKG_BUILD_DIR)
endef

define Build/Compile
endef

define Package/mihomo/install
	$(INSTALL_DIR) $(1)/usr/bin
	$(INSTALL_BIN) ./files/usr/bin/mihomo $(1)/usr/bin/mihomo
	$(INSTALL_DIR) $(1)/etc/init.d
	$(INSTALL_BIN) ./files/etc/init.d/mihomo $(1)/etc/init.d/mihomo
	$(INSTALL_DIR) $(1)/etc/mihomo
	$(INSTALL_CONF) ./files/etc/mihomo/config.yaml $(1)/etc/mihomo/config.yaml
endef

$(eval $(call BuildPackage,mihomo))
