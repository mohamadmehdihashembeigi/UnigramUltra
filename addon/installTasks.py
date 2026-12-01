# -*- coding: UTF-8 -*-

import addonHandler

addonHandler.initTranslation()

_CONFLICTING_ADDONS = {"unigramplus"}


def onInstall():
	for addon in addonHandler.getAvailableAddons():
		name = str(addon.manifest.get("name") or "").strip().lower()
		if name in _CONFLICTING_ADDONS and not getattr(addon, "isPendingRemove", False):
			addon.requestRemove()
