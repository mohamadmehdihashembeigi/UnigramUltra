from configobj import ConfigObj
from configobj.validate import Validator
import os
import shutil
import globalVars
import languageHandler
import addonHandler
addonHandler.initTranslation()

# The language Unigram's interface is in, which picks the phrases in data.py that
# UnigramPlus looks for in Unigram's text. In alphabetical order of the English names.
listLanguages = {
    "ar": _("Arabic"),
    "be": _("Belarusian"),
    "my": _("Burmese"),
    "zh_CN": _("Chinese (Simplified)"),
    "zh_TW": _("Chinese (Traditional)"),
    "hr": _("Croatian"),
    "cs": _("Czech"),
    "en": _("English"),
    "fi": _("Finnish"),
    "fr": _("French"),
    "de": _("German"),
    "it": _("Italian"),
    "ne": _("Nepali"),
    "nb": _("Norwegian"),
    "fa": _("Persian"),
    "pl": _("Polish"),
    "pt_BR": _("Portuguese (Brazil)"),
    "pt_PT": _("Portuguese (Portugal)"),
    "ro": _("Romanian"),
    "ru": _("Russian"),
    "sr": _("Serbian"),
    "sk": _("Slovak"),
    "es": _("Spanish"),
    "tr": _("Turkish"),
    "uk": _("Ukrainian"),
    "vi": _("Vietnamese"),
}

# Keys that older versions saved and the list no longer has: Slovak was stored
# under "sl", which is Slovenian's code, before 5.8.7 and in Kostya Gladkiy's
# UnigramPlus 6.0.0 to 6.1.7.
_RENAMED_LANGUAGES = {
    "sl": "sk",
}


def getDefaultLang():
    lang = languageHandler.getLanguage()
    if lang in listLanguages:
        return lang
    baseLang = lang.split("_")[0]
    if baseLang == "zh":
        # Chinese has no entry of its own, only the two scripts.
        return "zh_CN" if lang in ("zh_CN", "zh_SG") else "zh_TW"
    if baseLang == "pt":
        return "pt_BR"
    return baseLang if baseLang in listLanguages else "en"


def migrateLanguage(saved, default):
    """Map a saved interface language onto the current list.

    Portuguese is a single "pt" in UnigramPlus 6.0.0 and before 5.8.7. Both
    Portuguese entries use its phrases, so a saved "pt" becomes the variant NVDA
    itself uses, else Brazil's. Anything else the list does not have falls back
    to the default, so the settings panel can always show the saved choice.
    """
    if saved in listLanguages:
        return saved
    if saved == "pt":
        return default if default in ("pt_BR", "pt_PT") else "pt_BR"
    if saved == "zh":
        return default if default in ("zh_CN", "zh_TW") else "zh_TW"
    renamed = _RENAMED_LANGUAGES.get(saved)
    if renamed in listLanguages:
        return renamed
    return default if default in listLanguages else "en"


lang = getDefaultLang()

spec = (
    f"lang = string(default='{lang}')",
    "voiceTypeAfterChatName = string(default='beforeName')",
    "autoFocusChatList = boolean(default=True)",
    # Skip Stories rows/links at the top of the chat list, as UnigramPlusRussianMod does.
    "hideStories = boolean(default=True)",
    "unreadBeforeMessageContent = boolean(default=True)",
    "voiceFolderNames = boolean(default=True)",
    "voiceMessageRecordingIndicator = string(default='audio')",
    "voicingPerformanceIndicators = string(default='upload_download')",
    "fileTransferProgressInterval = integer(default=1, min=1, max=100)",
    # Play NVDA's progress tone together with each announced percentage.
    "play_progress_sound = boolean(default=True)",
    "audioPlaybackWhenDeleted = boolean(default=False)",
    "confirmation_at_deletion = boolean(default=False)",
    "actionDescriptionForLinks = boolean(default=True)",
    "voiceFullDescriptionOfLinkToYoutube = boolean(default=True)",
    "isAnnouncesAnswers = boolean(default=True)",
    "is_automatically_check_for_updates = boolean(default=True)",
    "isFixedToggleButton = boolean(default=False)",
    "saySenderName = string(default='none')",
    "messageHeaderAtTheEnd = boolean(default=False)",
    "voice_the_presence_of_a_reaction = boolean(default=True)",
    "report premium accounts = boolean(default=True)",
    "automatically announce new messages = boolean(default=False)",
    "automatically announce activity in chats = boolean(default=False)",
    "notify administrators in messages = boolean(default=True)",
    "action_when_pressing_up_arrow_in_text_field = string(default='normal')",
    "announce_endthe_message = boolean(default=True)",
    # Dodane postavke za najavu na popisu razgovora
    "announce_premium_accounts = boolean(default=True)",
    "announce_verified_accounts = boolean(default=True)",
    "announce_muted_chats = boolean(default=True)",
    "announce_pinned_chats = boolean(default=True)",
    # TRANSLATORS: Setting for announcing online status in chat list
    "announce_online_status = boolean(default=True)",
    # Learned words of Telegram Desktop's language from chats (UnigramPlus 6.1.7)
    "telegram_desktop_reply_label = string(default='')",
    "telegram_desktop_from_me = string(default='')",
    "telegram_desktop_seen = string(default='')",
    "telegram_desktop_chat_name_label = string(default='')",
    "telegram_desktop_chat_delivery_label = string(default='')",
    "telegram_desktop_chat_muted_label = string(default='')",
    "play_end_of_chat_sound = boolean(default=True)",
    "play_typing_sound = boolean(default=True)",
    # Behavior beyond Kostya Gladkiy's UnigramPlus 6.1.7. Each can be toggled
    # independently in Unigram Ultra settings.
    # How the voice/video record button is announced (5.5.7 / 6.1.8beta1).
    "voiceRecordingButtonLabel = string(default='withElapsedTime')",
    # Leave the focus on the record button when Unigram moves it there (6.1.8beta1).
    "keepFocusOnRecordButton = boolean(default=True)",
    # Name the profile identity button after the chat instead of "Identity root" (5.5.6).
    "labelProfileIdentityButton = boolean(default=True)",
    # Suppress the transient "list" announcement before a message (5.6.3).
    "suppressMessagesListAnnouncement = boolean(default=True)",
    # Name the message field after the chat it sends to (5.8.7) and reply target (6.1.8beta1).
    "announceMessageFieldChat = boolean(default=True)",
    # Where "Pinned" is said in the chat list (6.1.8beta1).
    "pinnedChatPosition = string(default='unigram')",
    # Unigram Ultra 2.0.0 enhancements
    # Announce poll options, percentages, and voted/correct markers cleanly.
    "structuredPollReading = boolean(default=True)",
    # Convert Gregorian date separators to Persian Jalali (Shamsi) dates when Persian is active.
    "persianJalaliDates = boolean(default=False)",
)

_CHOICES = {
    "lang": tuple(listLanguages),
    "voiceTypeAfterChatName": ("beforeName", "afterName", "don'tVoice"),
    "voiceMessageRecordingIndicator": ("none", "text", "audio"),
    "voicingPerformanceIndicators": ("upload_download", "all", "none"),
    "saySenderName": ("none", "sent", "received", "all"),
    "action_when_pressing_up_arrow_in_text_field": ("block", "normal", "to_messages", "to_last_focused_message"),
    "voiceRecordingButtonLabel": ("withElapsedTime", "labelOnly", "none"),
    "pinnedChatPosition": ("unigram", "end"),
}

class cnf:
    CONFIG_FILENAME = "UnigramUltra.ini"
    LEGACY_CONFIG_FILENAME = "UnigramPlus.ini"
    # The type of each boolean and integer setting, read from the spec once.
    _SPEC_TYPES = None
    _SPEC_INT_DEFAULTS = None

    @classmethod
    def _spec_types(cls):
        """The type each non-string setting has, taken from the spec above.

        ConfigObj can hand a value back as a string ("False" is true in an if),
        which the settings panel then refuses, so every value is put back into
        its Python type on load.
        """
        if cls._SPEC_TYPES is None:
            types = {}
            int_defaults = {}
            for line in spec:
                name, separator, rule = line.partition("=")
                if not separator:
                    continue
                key = name.strip()
                rule = rule.strip()
                if rule.startswith("boolean("):
                    types[key] = "boolean"
                elif rule.startswith("integer("):
                    types[key] = "integer"
                    marker = "default="
                    idx = rule.find(marker)
                    if idx != -1:
                        tail = rule[idx + len(marker):].split(",", 1)[0].rstrip(")").strip()
                        try:
                            int_defaults[key] = int(tail)
                        except ValueError:
                            pass
            cls._SPEC_TYPES = types
            cls._SPEC_INT_DEFAULTS = int_defaults
        return cls._SPEC_TYPES

    @classmethod
    def migrate_legacy_config(cls, config_dir):
        """Copy UnigramPlus.ini to UnigramUltra.ini on first launch so users keep their settings."""
        target = os.path.join(config_dir, cls.CONFIG_FILENAME)
        legacy = os.path.join(config_dir, cls.LEGACY_CONFIG_FILENAME)
        exists = getattr(os.path, "exists", None)
        if not exists or exists(target) or not exists(legacy):
            return target
        try:
            shutil.copy2(legacy, target)
        except OSError:
            pass
        return target

    def __init__(self):
        config_dir = globalVars.appArgs.configPath
        self.path = self.migrate_legacy_config(config_dir)
        self.conf = ConfigObj(self.path, configspec=spec, encoding="utf-8")
        validator = Validator()
        self._migrate_record_focus()
        # A saved progress level is kept, "none" from UnigramPlus 6.0.0 too: it may have
        # been chosen. The default "upload_download" only applies where none was saved.
        self.conf.validate(validator, copy=True)
        if self._fix_unknown_choices():
            self.conf.validate(validator, copy=True)
        self._coerce_types()
        self.conf.encoding = "utf-8"
        self.conf.write()

    def _migrate_record_focus(self):
        """Preserve pre-6.1.8 behavior when voiceRecordingButtonLabel was 'none'."""
        if "keepFocusOnRecordButton" not in self.conf and self.conf.get("voiceRecordingButtonLabel") == "none":
            self.conf["keepFocusOnRecordButton"] = False

    def _fix_unknown_choices(self):
        """Map saved language and remove unknown choice values. Returns True if any were removed."""
        self.conf["lang"] = migrateLanguage(self.conf.get("lang"), getDefaultLang())
        removed = False
        for key, allowed in _CHOICES.items():
            if self.conf.get(key) not in allowed:
                self.conf.pop(key, None)
                removed = True
        return removed

    def _coerce_types(self):
        """Give every boolean and integer setting its Python type."""
        for key, type_ in self._spec_types().items():
            try:
                value = self.conf[key]
            except KeyError:
                continue
            if type_ == "boolean":
                if not isinstance(value, bool):
                    self.conf[key] = str(value).strip().lower() in ("true", "1", "yes", "on")
            elif type_ == "integer" and (isinstance(value, bool) or not isinstance(value, int)):
                try:
                    self.conf[key] = int(str(value).strip())
                except (TypeError, ValueError):
                    if self._SPEC_INT_DEFAULTS and key in self._SPEC_INT_DEFAULTS:
                        self.conf[key] = self._SPEC_INT_DEFAULTS[key]

    def get(self, key, default=None):
        try:
            return self.conf[key]
        except KeyError:
            return default

    def set(self, key, value):
        type_ = self._spec_types().get(key)
        if type_ == "boolean" and not isinstance(value, bool):
            value = str(value).strip().lower() in ("true", "1", "yes", "on")
        elif type_ == "integer" and (isinstance(value, bool) or not isinstance(value, int)):
            try:
                value = int(value)
            except (TypeError, ValueError):
                if self._SPEC_INT_DEFAULTS and key in self._SPEC_INT_DEFAULTS:
                    value = self._SPEC_INT_DEFAULTS[key]
        self.conf[key] = value
        self.conf.write()

try:
    conf = cnf()
except OSError:
    # Environmental failure (e.g. permissions, locked file, full disk): the
    # ini itself may still be valid, so don't destroy it - just propagate.
    raise
except Exception:
    # Anything else (parse/validation errors, unexpected values, etc.) means
    # the ini content itself is the problem: drop it and rebuild from defaults.
    from logHandler import log
    log.error("UnigramUltra.ini could not be loaded, recreating it with defaults", exc_info=True)
    path = os.path.join(globalVars.appArgs.configPath, cnf.CONFIG_FILENAME)
    if os.path.exists(path):
        os.remove(path)
    conf = cnf()
