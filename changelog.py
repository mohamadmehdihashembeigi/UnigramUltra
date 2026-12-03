# A fake funct so that Gettext can search this file.
def _(t): return t

value = _(
	"""- Fixed Alt+T failing to announce the open chat's name and status (online / last seen) and disappearing from NVDA Input Gestures due to a misplaced @script decorator.
- Added fallback header text extraction and UIA lookup in Alt+T so chat name and status are announced reliably even when Profile.name is incomplete or deeply nested in Unigram 13.x.
- Restored focus to the last focused chat row in ChatsList when pressing Escape in an open chat moves focus to the list header or first row (PR #1 by @serrebidev).
- Clarified the Alt+T shortcut description in the English and Persian help lists (Alt+H) and Persian Input Gestures."""
)
