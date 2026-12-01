# A fake funct so that Gettext can search this file.
def _(t): return t

value = _(
	"""- Initial release of Unigram Ultra 1.0.0 by Mohamad Mehdi Hashembeigi (@avanet_team), built on UnigramPlus 6.0.0 and community improvements under GPL 2.
- Fixed crashes when reviewing recent messages (NVDA+Ctrl+1..0), receiving live-chat updates, or encountering incomplete UIA elements without a message overlay.
- Restored Space key media playback and downloads (including voice messages, albums, and file transfers) in Unigram 13.0–13.2 while preserving native Space handling in Unigram 13.3+.
- Added Unigram 13.3+ CallTitleBarIndicator support for Shift+Alt+C and Alt+T alongside legacy call headers.
- Completed Persian (fa) support for typing indicators, admin/owner role labels, More Options button detection, and polished documentation.
- Automatically replaces conflicting UnigramPlus installations on install and migrates existing UnigramPlus.ini preferences to UnigramUltra.ini.
- Fixed duplicate settings panel registration on add-on reload, cleaned up duplicate rewind gesture entries, and verified full compatibility with NVDA 2026.3.1."""
)
