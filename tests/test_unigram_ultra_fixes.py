"""Regression tests for Unigram Ultra 1.0.0 bug fixes and improvements."""

import ast
import importlib.util
import re
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[1]
UNIGRAM_PATH = ROOT / "addon" / "appModules" / "unigram.py"
DATA_PATH = ROOT / "addon" / "appModules" / "data.py"
CNF_PATH = ROOT / "addon" / "appModules" / "cnf.py"
INSTALL_TASKS_PATH = ROOT / "addon" / "installTasks.py"
GLOBAL_PLUGIN_PATH = ROOT / "addon" / "GlobalPlugins" / "UnigramUltra" / "__init__.py"


def _parse(path):
	return ast.parse(path.read_text(encoding="utf-8-sig"))


def _load_app_methods(names, namespace):
	module = _parse(UNIGRAM_PATH)
	app_cls = next(
		node for node in module.body
		if isinstance(node, ast.ClassDef) and node.name == "AppModule"
	)
	for node in app_cls.body:
		if isinstance(node, ast.FunctionDef) and node.name in names:
			node.decorator_list = []
			exec(compile(ast.Module(body=[node], type_ignores=[]), str(UNIGRAM_PATH), "exec"), namespace)
	return namespace


def _load_top_functions(path, names, namespace):
	module = _parse(path)
	nodes = [node for node in module.body if isinstance(node, ast.FunctionDef) and node.name in names]
	exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec"), namespace)
	return namespace


def _link_children(parent, children):
	parent.children = list(children)
	parent.childCount = len(children)
	parent.firstChild = children[0] if children else None
	parent.lastChild = children[-1] if children else None
	for i, child in enumerate(children):
		child.parent = parent
		child.previous = children[i - 1] if i > 0 else None
		child.next = children[i + 1] if i + 1 < len(children) else None
	return parent


def _make_node(aid="", role="staticText", name="", children=(), value="", width=40, states=(), file_button=False):
	node = SimpleNamespace(
		UIAAutomationId=aid,
		role=role,
		name=name,
		value=value,
		location=SimpleNamespace(width=width, left=100),
		states=set(states),
		is_file_button=file_button,
		pressed=0,
		focused=0,
		parent=None,
		next=None,
		previous=None,
	)
	node.doAction = lambda: setattr(node, "pressed", node.pressed + 1)
	node.setFocus = lambda: setattr(node, "focused", node.focused + 1)
	return _link_children(node, children)


def test_action_message_focus_works_without_overlay_attributes():
	"""Issue #23: raw ListItems from NVDA+Ctrl+1..0 or live-chat updates lack overlay attributes."""
	data_ns = {"_": lambda text: text}
	exec(compile(DATA_PATH.read_text(encoding="utf-8-sig"), str(DATA_PATH), "exec"), data_ns)

	roles = SimpleNamespace(
		LINK="link",
		BUTTON="button",
		TOGGLEBUTTON="togglebutton",
		PROGRESSBAR="progressbar",
		GROUPING="grouping",
	)
	states = SimpleNamespace(SELECTED="selected")
	conf_values = {
		"lang": "en",
		"actionDescriptionForLinks": True,
		"voiceFullDescriptionOfLinkToYoutube": True,
		"saySenderName": "sent",
		"unreadBeforeMessageContent": True,
		"announce_endthe_message": True,
		"notify administrators in messages": True,
		"messageHeaderAtTheEnd": False,
	}
	ns = {
		"Role": roles,
		"State": states,
		"re": re,
		"_": lambda text: text,
		"keywordsInMessages": data_ns["keywordsInMessages"],
		"conf": SimpleNamespace(get=lambda key, default=None: conf_values.get(key, default)),
		"_is_message_file_button": lambda obj: False,
		"_subtitle_progress": lambda text: None,
		"_file_button_progress": lambda buttons: (None, None, None),
		"_drop_transfer_total": lambda name, total, idx: (name, 0),
		"_put_transfer_progress_first": lambda name, progress, sender: name,
		"extract_message_text": lambda obj: "",
		"move_message_header_after_content": lambda name, anchor: name,
	}
	_load_top_functions(UNIGRAM_PATH, ["_relative"], ns)
	_load_app_methods(["action_message_focus"], ns)

	app = SimpleNamespace(
		saved_items=SimpleNamespace(get=lambda key: None),
		_received_sender_name=lambda obj, profile: None,
		processing_of_answer_options_in_surveys=lambda obj: "",
	)

	# Raw ListItem with NO keywords / index_last_part_in_message / sender_message / end_text,
	# plus a link child whose name is None and firstChild is None.
	broken_link = _make_node(aid="", role=roles.LINK, name=None, children=())
	raw_msg = _make_node(
		aid="Message_item",
		role="listitem",
		name="Hello world, Sent at 12:00. Not seen",
		children=[broken_link],
	)

	result = ns["action_message_focus"](app, raw_msg)
	assert "You." in result
	assert "Not seen." in result
	assert "Hello world" in result


def test_review_recent_message_skips_none_first_child_and_reads_raw_item():
	spoken = []
	nav = []
	roles = SimpleNamespace(BUTTON="button", GROUPING="grouping", STATICTEXT="staticText")
	ns = {
		"Role": roles,
		"_": lambda text: text,
		"message": lambda text: spoken.append(text),
		"api": SimpleNamespace(setNavigatorObject=lambda obj: nav.append(obj)),
	}
	_load_app_methods(["script_reviewRecentMessage"], ns)

	msg1 = _make_node(role="listitem", name="First", children=[_make_node(role=roles.STATICTEXT, name="First")])
	empty_container = _make_node(role="listitem", name="Broken", children=())
	date_header = _make_node(role="listitem", name="Today", children=[_make_node(role=roles.BUTTON, name="Today")])
	messages_list = _make_node(aid="Messages", role="list", children=[msg1, empty_container, date_header])

	app = SimpleNamespace(
		getMessagesElement=lambda: messages_list,
		action_message_focus=lambda obj: f"formatted:{obj.name}",
	)
	ns["script_reviewRecentMessage"](app, SimpleNamespace(mainKeyName="1"))
	assert spoken == ["formatted:First"]
	assert nav == [msg1]


def test_survey_option_with_no_children_does_not_crash():
	ns = {"_": lambda text: text}
	_load_app_methods(["processing_of_answer_options_in_surveys"], ns)
	option = _make_node(name="Option A", children=())
	assert ns["processing_of_answer_options_in_surveys"](SimpleNamespace(), option) == "Option A, "


def test_space_in_unigram_13_2_plays_voice_file_button_and_not_transcribe_toggle():
	"""Unigram 13.0–13.2 voice messages have an unnamed FileButton; Space must activate it."""
	roles = SimpleNamespace(BUTTON="button", TOGGLEBUTTON="togglebutton", LINK="link", LISTITEM="listitem")
	watched = []
	sent = []
	tracker = SimpleNamespace(
		_read_fresh_value=lambda obj: obj.value,
		_parse_percentage=lambda value: int(value.rstrip("%")) if value else None,
		watch=lambda button, obj: watched.append((button, obj)),
	)
	ns = {
		"Role": roles,
		"speech": SimpleNamespace(cancelSpeech=lambda: None),
		"api": SimpleNamespace(),
		"_is_file_button": lambda obj: getattr(obj, "is_file_button", False),
		"File_transfer_progress_tracking": tracker,
	}
	_load_app_methods(
		["_space_on_message_legacy", "_media_button_opens_viewer", "_is_not_downloaded", "script_actionMediaInMessage"],
		ns,
	)

	transcribe_toggle = _make_node(aid="Button", role=roles.TOGGLEBUTTON, name="Open transcription")
	voice_file_button = _make_node(aid="", role=roles.BUTTON, value="0%", width=300, file_button=True)
	voice_msg = _make_node(aid="Message_item", role=roles.LISTITEM, children=[transcribe_toggle, voice_file_button])
	voice_msg.media = None
	ns["api"].getFocusObject = lambda: voice_msg

	app = SimpleNamespace(
		is_exit_from_media=False,
		_MEDIA_BUTTON_IDS=("Button", "Download"),
		is_message_object=lambda obj: True,
		_is_message_selection_mode=lambda obj: False,
		_unigram_presses_content_on_space=lambda: False,
		_media_button_opens_viewer=ns["_media_button_opens_viewer"],
		_is_not_downloaded=ns["_is_not_downloaded"],
	)
	app._space_on_message_legacy = lambda obj, gesture: ns["_space_on_message_legacy"](app, obj, gesture)

	ns["script_actionMediaInMessage"](app, SimpleNamespace(send=lambda: sent.append(True)))

	assert transcribe_toggle.pressed == 0
	assert voice_file_button.pressed == 1
	assert voice_msg.focused == 1
	assert watched == [(voice_file_button, voice_msg)]
	assert sent == []
	assert not app.is_exit_from_media


def test_unigram_13_3_call_title_bar_indicator_works_for_call_and_alt_t():
	roles = SimpleNamespace(BUTTON="button", LINK="link", STATICTEXT="staticText")
	spoken = []
	ns = {
		"Role": roles,
		"_": lambda text: text,
		"message": lambda text: spoken.append(text),
		"scriptHandler": SimpleNamespace(getLastScriptRepeatCount=lambda: 0),
		"_is_on_screen": lambda obj: False,
	}
	_load_top_functions(UNIGRAM_PATH, ["_relative"], ns)
	_load_app_methods(
		["_is_active_call_header", "_active_call_header_text", "script_call", "script_read_prifile_name"],
		ns,
	)

	# Unigram 13.3 CallTitleBarIndicator: HyperlinkButton(Root) with TitleLabel & StatusLabel beside Audio
	title_label = _make_node(aid="TitleLabel", role=roles.STATICTEXT, name="Team Voice Chat")
	status_label = _make_node(aid="StatusLabel", role=roles.STATICTEXT, name="5 participants")
	call_root = _make_node(aid="Root", role=roles.LINK, children=[title_label, status_label])
	audio_btn = _make_node(aid="Audio", role=roles.BUTTON, name="Mute")
	profile_btn = _make_node(aid="Profile", role=roles.BUTTON, name="Dev Group")
	_link_children(_make_node(role="window"), [profile_btn, call_root, audio_btn])

	saved = {}
	app = SimpleNamespace(
		getElements=lambda: [profile_btn, call_root, audio_btn],
		saved_items=SimpleNamespace(get=lambda k: saved.get(k), save=lambda k, v: saved.__setitem__(k, v)),
		_is_active_call_header=ns["_is_active_call_header"],
		_active_call_header_text=ns["_active_call_header_text"],
	)

	ns["script_call"](app, None)
	assert call_root.pressed == 1

	ns["script_read_prifile_name"](app, None)
	assert spoken == ["Dev Group", "Team Voice Chat, 5 participants"]


def test_persian_data_entries_are_complete():
	data_ns = {"_": lambda text: text}
	exec(compile(DATA_PATH.read_text(encoding="utf-8-sig"), str(DATA_PATH), "exec"), data_ns)

	assert "در حال نوشتن" in data_ns["typing_keywords"]
	assert "در حال ضبط" in data_ns["typing_keywords"]
	assert "در حال ارسال" in data_ns["typing_keywords"]
	assert "fa" in data_ns["phrase_administrator_in_message"]
	assert "مدیر" in data_ns["phrase_administrator_in_message"]["fa"]
	assert "fa" in data_ns["labels_for_button_more_options"]


def test_legacy_config_migrates_from_unigramplus_ini_once(tmp_path):
	ns = {"os": __import__("os"), "shutil": shutil}
	module = _parse(CNF_PATH)
	cnf_cls = next(node for node in module.body if isinstance(node, ast.ClassDef) and node.name == "cnf")
	exec(compile(ast.Module(body=[cnf_cls], type_ignores=[]), str(CNF_PATH), "exec"), ns)

	legacy = tmp_path / "UnigramPlus.ini"
	legacy.write_text("lang = fa\n", encoding="utf-8")

	target = Path(ns["cnf"].migrate_legacy_config(str(tmp_path)))
	assert target.name == "UnigramUltra.ini"
	assert target.read_text(encoding="utf-8") == "lang = fa\n"

	# Existing UnigramUltra.ini must never be overwritten by an older UnigramPlus.ini.
	target.write_text("lang = en\n", encoding="utf-8")
	legacy.write_text("lang = ru\n", encoding="utf-8")
	ns["cnf"].migrate_legacy_config(str(tmp_path))
	assert target.read_text(encoding="utf-8") == "lang = en\n"


def test_install_tasks_removes_conflicting_unigramplus_variants(monkeypatch):
	removed = []

	class FakeAddon:
		def __init__(self, name, pending=False):
			self.manifest = {"name": name}
			self.isPendingRemove = pending

		def requestRemove(self):
			removed.append(self.manifest["name"])

	fake_addons = [
		FakeAddon("unigramPlus"),
		FakeAddon("UnigramPlus"),
		FakeAddon("unigramPlus", pending=True),
		FakeAddon("someOtherAddon"),
	]
	fake_handler = SimpleNamespace(
		initTranslation=lambda: None,
		getAvailableAddons=lambda: fake_addons,
	)
	monkeypatch.setitem(sys.modules, "addonHandler", fake_handler)

	spec = importlib.util.spec_from_file_location("unigram_ultra_installTasks", INSTALL_TASKS_PATH)
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	mod.onInstall()

	assert removed == ["unigramPlus", "UnigramPlus"]


def test_global_plugin_terminate_unregisters_settings_panel():
	module = _parse(GLOBAL_PLUGIN_PATH)
	gp_cls = next(
		node for node in module.body
		if isinstance(node, ast.ClassDef) and node.name == "GlobalPlugin"
	)
	methods = {node.name: node for node in gp_cls.body if isinstance(node, ast.FunctionDef)}
	assert "terminate" in methods
	body = ast.unparse(methods["terminate"])
	assert "NVDASettingsDialog.categoryClasses.remove(UnigramUltraSettings)" in body


def test_duplicate_rewind_voice_message_scripts_are_removed():
	module = _parse(UNIGRAM_PATH)
	app_cls = next(
		node for node in module.body
		if isinstance(node, ast.ClassDef) and node.name == "AppModule"
	)
	names = {node.name for node in app_cls.body if isinstance(node, ast.FunctionDef)}
	assert "script_rewindVoiceMessageForward" in names
	assert "script_rewindVoiceMessageBack" in names
	assert "script_rewindVoiceMessageForwardAltControl" not in names
	assert "script_rewindVoiceMessageBackAltControl" not in names
