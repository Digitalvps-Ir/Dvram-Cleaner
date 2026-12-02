# SPDX-License-Identifier: GPL-2.0-only

include $(TOPDIR)/rules.mk

PKG_NAME:=luci-app-dvram-cleaner
PKG_VERSION:=1.4.2
PKG_RELEASE:=1
PKG_LICENSE:=GPL-2.0-only AND OFL-1.1

LUCI_TITLE:=Dvram Cleaner
LUCI_DESCRIPTION:=On-demand kernel cache reclaim and optional native zram control
LUCI_DEPENDS:=+luci-base +rpcd +ucode +ucode-mod-fs +ucode-mod-uci +uci
LUCI_PKGARCH:=all

# Use the same explicit rpcd registration as the standalone signed APK.
define Package/luci-app-dvram-cleaner/postinst
#!/bin/sh
exit 0
endef

include $(TOPDIR)/feeds/luci/luci.mk
