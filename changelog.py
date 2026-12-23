# A fake funct so that Gettext can search this file.
def _(t): return t

value = _(
	"""- Rebased onto Kostya Gladkiy's UnigramPlus 6.1.7 and keyang556's 6.1.8-beta1 while preserving all Unigram Ultra features and merged PRs (#1, #3, #4, #5).
- Fixed Alt+D, Alt+1, Alt+2, and all window shortcuts in Unigram 13.4 by locating the content host by window class instead of fixed child index, plus full multilingual Telegram Desktop support (Alt+1, Alt+2, Alt+4, Alt+D, Alt+S, Alt+E, Enter, Backspace, Left Arrow).
- Faster message and chat-list navigation via single-request batched UIA child reading, plus restored file extensions in the Files tab, native Ctrl+C, reply target names, configurable pinned-chat position, and separate voice record button focus/announcement settings.
- Added live audio/voice playback status readout without moving focus (Alt+Shift+T).
- Added quick navigation shortcuts: next unread chat (Alt+7), pinned message preview and jump (Alt+8), unread mentions/reactions (Alt+9), bot inline buttons and poll options (Alt+B), pin/unpin (Ctrl+Alt+P), and copy message link (Ctrl+Shift+L).
- Added structured poll reading (numbered options, percentages, voted and correct markers), optional Persian Jalali (Shamsi) date conversion, and a cleanly grouped Unigram Ultra settings panel in NVDA."""
)
