# A fake funct so that Gettext can search this file.
def _(t): return t

value = _(
	"""- Initial release of Unigram Ultra 1.0.0 by Mohamad Mehdi Hashembeigi (@avanet_team), built on UnigramPlus 6.0.0 and community improvements under GPL 2.
- Fixed crashes when reviewing recent messages (NVDA+Ctrl+1..0), receiving live-chat updates, or encountering incomplete UIA elements without a message overlay.
- Restored Space key media playback and downloads (including voice messages, albums, and file transfers) in Unigram 13.0–13.2 while preserving native Space handling in Unigram 13.3+.
- Added smart Download vs Play button detection (MediaActionButton), real sub-5% transfer percentages, video download size progress (X / Y MB), and full Persian digits/units support.
- Added adaptive single-column window navigation for Alt+1, Alt+4, and Alt+M, Profile opened/closed announcements, zero-lag list navigation speech cutoff, and focus restoration after voice message rewind (Ctrl+Alt+Left/Right).
- Added Unigram 13.3+ CallTitleBarIndicator support for Shift+Alt+C and Alt+T alongside legacy call headers.
- Completed Persian (fa) support for typing indicators, admin/owner role labels, More Options button detection, and polished documentation.
- Automatically replaces conflicting UnigramPlus installations on install, migrates UnigramPlus.ini to UnigramUltra.ini, fixes GlobalPlugin reload leaks, and supports NVDA 2026.3.1."""
)
