"""Every behavior Unigram Ultra adds beyond UnigramPlus 6.1.7 must be selectable in settings."""

import ast
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
APP_MODULE = ROOT / "addon" / "appModules" / "unigram.py"
CONFIG = ROOT / "addon" / "appModules" / "cnf.py"
SETTINGS_PANEL = ROOT / "addon" / "GlobalPlugins" / "UnigramUltra" / "__init__.py"

# setting name -> default it must ship with
NEW_FEATURE_SETTINGS = {
	"autoFocusChatList": "True",
	"hideStories": "True",
	"play_end_of_chat_sound": "True",
	"play_progress_sound": "True",
	"messageHeaderAtTheEnd": "False",
	"voiceRecordingButtonLabel": "withElapsedTime",
	"keepFocusOnRecordButton": "True",
	"labelProfileIdentityButton": "True",
	"announceMessageFieldChat": "True",
	"suppressMessagesListAnnouncement": "True",
	"pinnedChatPosition": "unigram",
	"structuredPollReading": "True",
	"persianJalaliDates": "False",
}

REMOVED_SETTINGS = ("richMessageSupport", "announceComposerState")


def _config_spec():
	tree = ast.parse(CONFIG.read_text(encoding="utf-8"))
	assignment = next(
		node
		for node in tree.body
		if isinstance(node, ast.Assign)
		and any(getattr(target, "id", "") == "spec" for target in node.targets)
	)
	return [item.value for item in assignment.value.elts if isinstance(item, ast.Constant)]


def test_every_new_setting_has_a_default_that_keeps_todays_behavior():
	spec = " ".join(_config_spec())
	for name, default in NEW_FEATURE_SETTINGS.items():
		match = re.search(r"%s = \w+\(default=([^),]+)" % re.escape(name), spec)
		assert match, "%s is missing from the config spec" % name
		assert match.group(1).strip("'") == default, name


def test_no_setting_is_in_the_config_spec_twice():
	names = [entry.split("=", 1)[0].strip() for entry in _config_spec()]
	assert len(names) == len(set(names))


def test_every_new_setting_actually_gates_its_feature():
	source = APP_MODULE.read_text(encoding="utf-8")
	for name in NEW_FEATURE_SETTINGS:
		assert 'conf.get("%s")' % name in source, "%s is never read by the app module" % name


def test_every_new_setting_is_shown_and_saved_in_the_settings_panel():
	source = SETTINGS_PANEL.read_text(encoding="utf-8-sig")
	for name in NEW_FEATURE_SETTINGS:
		assert 'conf.get("%s")' % name in source, "%s has no control in settings" % name
		assert 'conf.set("%s"' % name in source, "%s is never saved" % name


def test_removed_settings_are_gone():
	sources = (
		" ".join(_config_spec()),
		APP_MODULE.read_text(encoding="utf-8"),
		SETTINGS_PANEL.read_text(encoding="utf-8-sig"),
	)
	for name in REMOVED_SETTINGS:
		for source in sources:
			assert name not in source, name


def test_the_rich_message_module_is_not_shipped():
	assert not (ROOT / "addon" / "appModules" / "rich_message.py").exists()
	assert "rich_message" not in APP_MODULE.read_text(encoding="utf-8")


def test_the_record_button_setting_offers_the_6_1_7_behavior():
	source = SETTINGS_PANEL.read_text(encoding="utf-8-sig")
	tree = ast.parse(source)
	panel = next(
		node
		for node in tree.body
		if isinstance(node, ast.ClassDef) and node.name == "UnigramUltraSettings"
	)
	choices = next(
		node
		for node in panel.body
		if isinstance(node, ast.Assign)
		and any(getattr(target, "id", "") == "listVoiceRecordingButtonLabel" for target in node.targets)
	)
	keys = {key.value for key in choices.value.keys}
	assert keys == {"withElapsedTime", "labelOnly", "none"}
	assert "Like version 6.1.7: the name Unigram gives it" in source


def test_the_record_buttons_focus_and_label_are_separate_settings():
	source = APP_MODULE.read_text(encoding="utf-8")
	restore = source[source.index("def _restore_focus_after_record_button"):source.index("def _received_sender_name")]
	assert 'conf.get("keepFocusOnRecordButton")' in restore
	assert "voiceRecordingButtonLabel" not in restore
	label = source[source.index('obj.UIAAutomationId == "btnVoiceMessage" and conf.get("voiceRecordingButtonLabel")'):]
	assert "keepFocusOnRecordButton" not in label[:label.index("else:")]
