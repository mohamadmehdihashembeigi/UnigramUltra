# A fake funct so that Gettext can search this file.
def _(t): return t

value = _(
	"""- Fixed Alt+E ("Nothing is playing right now") in Unigram 13.x by locating PlaybackHeader's ClearButton inside the active player header while keeping legacy close-icon support, and added direct UIA fallbacks for Alt+P, Alt+S, Alt+Shift+T (Card/Label1/SpeedText), and Alt+9 (PollVotesButton).
- Eliminated NVDA freezes and UIA overlay overhead across all locales by stopping _find_ancestor_by_automation_id from falling back to NVDA .parent walks after an authoritative raw UIA miss, moving MediaActionButton lookups to raw UIA with re-entrancy guards, caching Stories strip parent checks, and consolidating overlay button checks into a single pass.
- Includes all Unigram Ultra 2.0.0 upgrades: UnigramPlus 6.1.7 + keyang556 6.1.8-beta1, Unigram 13.4 Alt+D fix, multilingual Telegram Desktop support, Alt+Shift+T, Alt+7, Alt+8, Alt+9, Alt+B, Ctrl+Alt+P, Ctrl+Shift+L, structured polls, optional Persian Jalali dates, and grouped NVDA settings."""
)
