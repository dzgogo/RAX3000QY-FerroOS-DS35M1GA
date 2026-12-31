#
# Board support for the FerroOS build on CMCC RAX3000QY.
#
# Four jobs:
#   1. supply the /etc/config/system that a router image normally gets from its
#      settings package -- which this build deliberately drops (it drags in
#      LuCI). Without it the router boots with hostname "OpenWrt", timezone UTC
#      and no NTP servers at all, so every log line and TLS handshake is timed
#      from an unsynced clock;
#   2. ship /etc/zwrt_version (the FerroOS release identity) so ForgeUI, OTA and
#      the version report agree instead of falling back to a hard-coded default;
#   3. install rax-diag, a very small boot/health recorder, so the next WAN
#      outage or spontaneous reset leaves evidence on the overlay instead of
#      vanishing with tmpfs;
#   4. keep the heavy daemons installed but stopped on first boot (256 MiB RAM),
#      via /etc/uci-defaults/98-rax-support.
#
include $(TOPDIR)/rules.mk

PKG_NAME:=rax-support
PKG_VERSION:=1.0.0
PKG_RELEASE:=1
PKG_LICENSE:=GPL-2.0-only
PKGARCH:=all

include $(INCLUDE_DIR)/package.mk

# The package ships nothing but files/ (conffiles + init scripts + uci-defaults),
# so there is nothing to compile. Without this the stock Build/Compile runs
# `make -C $(PKG_BUILD_DIR)` in an empty directory and the build dies with
# "No targets specified and no makefile found".
Build/Compile=:

define Package/rax-support
  SECTION:=utils
  CATEGORY:=Utilities
  TITLE:=RAX3000QY board defaults and crash recorder (FerroOS wrapper build)
endef

define Package/rax-support/description
 Minimal system defaults (hostname RAX3000QY, Asia/Shanghai, NTP, log rotation)
 plus a low-wear boot/health recorder used to diagnose instability on this board.
endef

define Package/rax-support/conffiles
/etc/config/system
/etc/zwrt_version
/etc/rax-support/network.default
endef

# Enable the access guard inside the image itself: the first-boot flow of this
# base tree can leave the board without any wired bridge member, and the guard
# is the only thing that guarantees a way back in.
define Package/rax-support/postinst
#!/bin/sh
if [ -n "$${IPKG_INSTROOT}" ]; then
	chroot "$${IPKG_INSTROOT}" /etc/init.d/rax-net-guard enable >/dev/null 2>&1 || true
else
	/etc/init.d/rax-net-guard enable >/dev/null 2>&1 || true
fi
exit 0
endef

define Package/rax-support/install
	$(INSTALL_DIR) $(1)/etc/config
	$(INSTALL_CONF) ./files/etc/config/system $(1)/etc/config/system
	# FerroOS reads its own version from /etc/zwrt_version; upstream only ships
	# that file inside target/linux/zte (this build is qualcommax), so its
	# absence makes zte-ota fall back to the hard-coded 2.0.0 and the UI to
	# "FerroOS 2.0".
	$(INSTALL_CONF) ./files/etc/zwrt_version $(1)/etc/zwrt_version
	$(INSTALL_DIR) $(1)/etc/rax-support
	$(INSTALL_CONF) ./files/etc/rax-support/network.default $(1)/etc/rax-support/network.default
	$(INSTALL_DIR) $(1)/etc/init.d
	$(INSTALL_BIN) ./files/etc/init.d/rax-diag $(1)/etc/init.d/rax-diag
	$(INSTALL_BIN) ./files/etc/init.d/rax-net-guard $(1)/etc/init.d/rax-net-guard
	$(INSTALL_DIR) $(1)/usr/bin
	$(INSTALL_BIN) ./files/usr/bin/rax-diag-loop $(1)/usr/bin/rax-diag-loop
	$(INSTALL_DIR) $(1)/etc/uci-defaults
	$(INSTALL_BIN) ./files/etc/uci-defaults/98-rax-support $(1)/etc/uci-defaults/98-rax-support
	# Dependency-free rescue console: served straight by uhttpd's CGI handler, so
	# the box stays reachable and self-reporting even if the graphical UI or its
	# API daemon is down.
	$(INSTALL_DIR) $(1)/www/cgi-bin
	$(INSTALL_BIN) ./files/www/cgi-bin/rescue $(1)/www/cgi-bin/rescue
	$(INSTALL_DIR) $(1)/www/rescue
	$(INSTALL_DATA) ./files/www/rescue/index.html $(1)/www/rescue/index.html
endef

$(eval $(call BuildPackage,rax-support))
