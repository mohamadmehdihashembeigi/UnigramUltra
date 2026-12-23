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
		"_child_parts": lambda obj: [
			SimpleNamespace(
				automation_id=getattr(c, "UIAAutomationId", "") or "",
				is_link=getattr(c, "role", None) == roles.LINK,
				name=getattr(c, "name", "") or "",
				element=c,
			)
			for c in getattr(obj, "children", ()) or ()
		],
		"_is_message_file_button_part": lambda part: False,
		"_child_part_object": lambda part: part.element,
		"_first_child_automation_id": lambda el: getattr(getattr(el, "firstChild", None), "UIAAutomationId", "") or "",
		"_subtitle_progress": lambda text: None,
		"_file_button_progress": lambda buttons: (None, None, None),
		"_drop_transfer_total": lambda name, total, idx: (name, 0),
		"_put_transfer_progress_first": lambda name, progress, sender: name,
		"message_content_anchor": lambda obj: "",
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
	ns = {"os": __import__("os"), "shutil": shutil, "lang": "en"}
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
	gestures_node = next(
		node.value for node in app_cls.body
		if isinstance(node, ast.Assign)
		and any(isinstance(t, ast.Name) and t.id == "__gestures" for t in node.targets)
	)
	gestures_map = ast.literal_eval(gestures_node)
	assert "rewindVoiceMessageBackAltControl" not in gestures_map.values()
	assert "rewindVoiceMessageForwardAltControl" not in gestures_map.values()


def _load_media_action_button():
	module = _parse(UNIGRAM_PATH)
	nodes = [
		node for node in module.body
		if (isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") in ("_BIDI_AND_DIGIT_TABLE", "_BIDI_SPACES"))
		or (isinstance(node, ast.FunctionDef) and node.name == "_clean_bidi_and_digits")
		or (isinstance(node, ast.ClassDef) and node.name == "MediaActionButton")
	]
	ns = {"re": re}
	exec(compile(ast.Module(body=nodes, type_ignores=[]), str(UNIGRAM_PATH), "exec"), ns)
	return ns["MediaActionButton"]


def test_media_action_button_fixes_play_vs_download_and_real_sub5_percent():
	MediaActionButton = _load_media_action_button()

	class BaseObj:
		def __init__(self, name, value="", firstChild=None, parent=None, next_obj=None, prev_obj=None):
			self._base_name = name
			self._base_value = value
			self.firstChild = firstChild
			self.parent = parent
			self.next = next_obj
			self.previous = prev_obj

		def _get_name(self):
			return self._base_name

		def _get_value(self):
			return self._base_value

	class FakeBtn(MediaActionButton, BaseObj):
		pass

	# Undownloaded audio labeled "Play" with download icon \uea5c -> becomes "Download"
	undownloaded_en = FakeBtn("Play", "0%", firstChild=_make_node(name="\uea5c"))
	assert undownloaded_en.name == "Download"
	assert undownloaded_en.value is None

	# Persian undownloaded audio -> "دانلود"
	undownloaded_fa = FakeBtn("پخش", "0%", firstChild=_make_node(name="\uea5c"))
	assert undownloaded_fa.name == "دانلود"
	assert undownloaded_fa.value is None

	# Downloaded audio with play icon \uea17 stays "Play" and suppresses noisy 100%
	downloaded = FakeBtn("Play", "100%", firstChild=_make_node(name="\uea17"))
	assert downloaded.name == "Play"
	assert downloaded.value is None

	# Active transfer clamped at 5% by Unigram calculates real 2% from Persian Subtitle
	sub_fa = _make_node(aid="Subtitle", name="۲.۱ از ۱۰۰ مگابایت")
	transfer_fa = FakeBtn("لغو دانلود", "5%", firstChild=sub_fa)
	assert transfer_fa.value == "2%"

	# Active transfer clamped at 5% calculates real 3% from English Subtitle
	sub_en = _make_node(aid="Subtitle", name="3.2 / 100 MB")
	transfer_en = FakeBtn("Cancel download", "5%", firstChild=sub_en)
	assert transfer_en.value == "3%"


def test_persian_subtitle_progress_and_video_size_computation():
	module = _parse(UNIGRAM_PATH)
	nodes = [
		node for node in module.body
		if (isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") in ("_TRANSFER_PROGRESS_RE", "_PLAYBACK_POSITION_RE"))
		or (isinstance(node, ast.FunctionDef) and node.name == "_subtitle_progress")
	]
	ns = {"re": re}
	exec(compile(ast.Module(body=nodes, type_ignores=[]), str(UNIGRAM_PATH), "exec"), ns)
	assert ns["_subtitle_progress"]("۵.۰ از ۵۰.۰ مگابایت") == ("5.0 از 50.0 مگابایت", "50.0 مگابایت")

	# Video message with 25% transfer button and no Subtitle computes "12.5 / 50.0 MB"
	roles = SimpleNamespace(LINK="link", BUTTON="button", TOGGLEBUTTON="togglebutton", PROGRESSBAR="progressbar")
	states = SimpleNamespace(SELECTED="selected")
	btn = _make_node(aid="Button", role=roles.BUTTON, name="Cancel download", value="25%")
	video_msg = _make_node(aid="Message_item", role="listitem", name="Video, 0:30, 50.0 MB, Received at 13:45", children=[btn])
	video_msg.keywords = (". Seen", ". Not seen", ", Sent at ", ", Received at ")
	video_msg.index_last_part_in_message = video_msg.name.find(", Received at ")
	video_msg.sender_message = "received"
	video_msg.end_text = video_msg.name[-200:]

	ns2 = {
		"Role": roles,
		"State": states,
		"re": re,
		"_": lambda text: text,
		"conf": SimpleNamespace(get=lambda key, default=None: True if key in ("announce_endthe_message", "notify administrators in messages") else False),
		"_is_message_file_button": lambda obj: obj is btn,
		"_child_parts": lambda obj: [
			SimpleNamespace(
				automation_id=getattr(c, "UIAAutomationId", "") or "",
				is_link=getattr(c, "role", None) == roles.LINK,
				name=getattr(c, "name", "") or "",
				element=c,
			)
			for c in getattr(obj, "children", ()) or ()
		],
		"_is_message_file_button_part": lambda part: part.element is btn,
		"_child_part_object": lambda part: part.element,
		"_first_child_automation_id": lambda el: getattr(getattr(el, "firstChild", None), "UIAAutomationId", "") or "",
		"_subtitle_progress": lambda text: None,
		"_file_button_progress": lambda buttons: ("25 percent", None, btn),
		"_put_transfer_progress_first": lambda name, progress, sender: f"{progress}, {name}",
		"message_content_anchor": lambda obj: "",
		"move_message_header_after_content": lambda name, anchor: name,
	}
	_load_top_functions(UNIGRAM_PATH, ["_relative", "_drop_transfer_total"], ns2)
	_load_app_methods(["action_message_focus"], ns2)
	app = SimpleNamespace(
		saved_items=SimpleNamespace(get=lambda k: None),
		_received_sender_name=lambda obj, p: None,
	)
	result = ns2["action_message_focus"](app, video_msg)
	assert result == "12.5 / 50.0 MB, Video, 0:30, Received at 13:45"


def test_adaptive_single_column_navigation_exits_open_chat_and_retries():
	sent_keys = []
	scheduled = []
	spoken = []
	roles = SimpleNamespace(BUTTON="button", TOGGLEBUTTON="togglebutton", LIST="list", LISTITEM="listitem")
	ns = {
		"Role": roles,
		"State": SimpleNamespace(SELECTED="selected"),
		"_": lambda text: text,
		"message": spoken.append,
		"api": SimpleNamespace(getFocusObject=lambda: None),
		"send_key_without_held_modifiers": lambda key, press_back=True: sent_keys.append((key, press_back)),
		"core": SimpleNamespace(callLater=lambda delay, fn, *args: scheduled.append((delay, fn, args))),
	}
	_load_app_methods(["_has_open_chat_view", "_focus_chat_list_once", "_retry_focus_chat_list", "script_toChatList", "_retry_show_menu", "script_showMenu"], ns)

	open_chat = [_make_node(aid="Messages", role=roles.LIST)]
	menu_btn = _make_node(aid="Photo", role=roles.BUTTON, name="Open menu")
	state = {"elements": open_chat}
	app = SimpleNamespace(
		saved_items=SimpleNamespace(get=lambda k: None, save=lambda k, v: None),
		getElements=lambda: state["elements"],
		getChatsListElement=lambda: None,
		get_settings_list=lambda: None,
	)
	app._has_open_chat_view = lambda elements=None: ns["_has_open_chat_view"](app, elements)
	app._focus_chat_list_once = lambda: ns["_focus_chat_list_once"](app)
	app._retry_focus_chat_list = lambda retries=2: ns["_retry_focus_chat_list"](app, retries)
	app._retry_show_menu = lambda retries=2: ns["_retry_show_menu"](app, retries)

	ns["script_showMenu"](app, None)
	assert sent_keys == [("escape", False)]
	assert len(scheduled) == 1
	assert spoken == []

	# After Escape returns to main page, retry opens the menu button cleanly
	state["elements"] = [menu_btn]
	_, fn, args = scheduled.pop()
	fn(*args)
	assert menu_btn.pressed == 1


def test_profile_open_and_escape_announce_state_and_rewind_restores_focus():
	spoken = []
	sent_keys = []
	cancelled = []
	roles = SimpleNamespace(BUTTON="button", SLIDER="slider")
	profile_btn = _make_node(aid="Profile", role=roles.BUTTON, name="Alice", width=200)
	slider = _make_node(aid="Slider", role=roles.SLIDER, name="Seek", width=200)
	msg_item = _make_node(aid="Message_item", role="listitem", name="Voice message", width=300)

	ns = {
		"Role": roles,
		"_": lambda text: text,
		"message": spoken.append,
		"api": SimpleNamespace(getFocusObject=lambda: msg_item),
		"UIA": type("UIA", (), {}),
		"speech": SimpleNamespace(cancelSpeech=lambda: cancelled.append(True)),
		"_is_on_screen": lambda obj: bool(obj and getattr(obj, "location", None) and obj.location.width),
		"send_key_without_held_modifiers": lambda key, press_back=True: sent_keys.append(key),
	}
	_load_top_functions(UNIGRAM_PATH, ["_relative"], ns)
	_load_app_methods(["script_openProfile", "script_action_escape_key", "rewind_voice_message_alt_control"], ns)

	app = SimpleNamespace(
		saved_items=SimpleNamespace(get=lambda k: profile_btn if k == "profile name" else None, save=lambda k, v: None),
		isOpenProfile=False,
		is_profile_open=False,
		profile_panel_element=False,
		is_exit_from_media=False,
		comments_closed=False,
		getElements=lambda: [profile_btn],
		get_profile_panel=lambda: False,
		get_playback_slider=lambda: slider,
	)

	ns["script_openProfile"](app, None)
	assert app.is_profile_open is True
	assert profile_btn.pressed == 1
	assert spoken == ["Profile opened"]

	esc_sent = []
	ns["script_action_escape_key"](app, SimpleNamespace(send=lambda: esc_sent.append(True)))
	assert esc_sent == [True]
	assert app.is_profile_open is False
	assert spoken == ["Profile opened", "Profile closed"]

	ns["rewind_voice_message_alt_control"](app, "rightArrow")
	assert slider.focused == 1
	assert sent_keys == ["rightArrow"]
	assert msg_item.focused == 1
	assert cancelled == [True]


def test_all_script_decorators_bind_only_script_methods_and_alt_t_is_registered():
	"""Prevent @script decorators from ever detaching onto helper or static methods."""
	files = (
		UNIGRAM_PATH,
		GLOBAL_PLUGIN_PATH,
		ROOT / "addon" / "appModules" / "telegramDesctop.py",
	)
	alt_t_found = False
	for path in files:
		module = _parse(path)
		for cls_node in (node for node in module.body if isinstance(node, ast.ClassDef)):
			for fn in (node for node in cls_node.body if isinstance(node, ast.FunctionDef)):
				script_decorators = [
					dec for dec in fn.decorator_list
					if isinstance(dec, ast.Call)
					and isinstance(dec.func, ast.Name)
					and dec.func.id == "script"
				]
				if not script_decorators:
					continue
				assert fn.name.startswith("script_"), f"@script on non-script method {cls_node.name}.{fn.name} in {path.name}"
				other_names = {
					dec.id for dec in fn.decorator_list if isinstance(dec, ast.Name)
				}
				assert "staticmethod" not in other_names, f"@script stacked with @staticmethod on {fn.name}"
				assert "classmethod" not in other_names, f"@script stacked with @classmethod on {fn.name}"
				if path == UNIGRAM_PATH and cls_node.name == "AppModule" and fn.name == "script_read_prifile_name":
					keywords = {kw.arg: kw.value for kw in script_decorators[0].keywords}
					assert keywords["gesture"].value == "kb:ALT+T"
					assert "description" in keywords
					alt_t_found = True
	assert alt_t_found


def test_alt_t_announces_profile_status_from_children_and_uia_fallback():
	roles = SimpleNamespace(BUTTON="button", LINK="link", STATICTEXT="staticText")
	spoken = []
	fallback_profile = _make_node(
		aid="Profile",
		role=roles.BUTTON,
		name="Sara, last seen 5 minutes ago",
		width=200,
	)
	ns = {
		"Role": roles,
		"_": lambda text: text,
		"message": spoken.append,
		"scriptHandler": SimpleNamespace(getLastScriptRepeatCount=lambda: 0),
		"_is_on_screen": lambda obj: bool(obj and getattr(obj, "location", None) and obj.location.width),
		"_get_ui_root": lambda: "root",
		"find_descendant_by_automation_id": lambda root, aid: fallback_profile if (root == "root" and aid == "Profile") else None,
	}
	_load_top_functions(UNIGRAM_PATH, ["_relative"], ns)
	_load_app_methods(["_is_active_call_header", "_active_call_header_text", "script_read_prifile_name"], ns)

	# 1. Profile.name has only the title while Subtitle child holds last-seen status (plus a PUA badge glyph)
	profile_partial = _make_node(
		aid="Profile",
		role=roles.BUTTON,
		name="Ali",
		width=200,
		children=[
			_make_node(aid="Title", name="Ali"),
			_make_node(aid="Badge", name="\ue8d7"),
			_make_node(aid="Subtitle", name="last seen recently"),
		],
	)
	saved = {}
	app = SimpleNamespace(
		getElements=lambda: [profile_partial],
		saved_items=SimpleNamespace(get=lambda k: saved.get(k), save=lambda k, v: saved.__setitem__(k, v)),
		_is_active_call_header=ns["_is_active_call_header"],
		_active_call_header_text=ns["_active_call_header_text"],
	)
	ns["script_read_prifile_name"](app, None)
	assert spoken == ["Ali, last seen recently"]

	# 2. Empty Profile.name falls back cleanly to Title + Subtitle children
	spoken.clear()
	saved.clear()
	profile_empty_name = _make_node(
		aid="Profile",
		role=roles.BUTTON,
		name="",
		width=200,
		children=[
			_make_node(aid="Title", name="Ali"),
			_make_node(aid="Subtitle", name="online"),
		],
	)
	app.getElements = lambda: [profile_empty_name]
	ns["script_read_prifile_name"](app, None)
	assert spoken == ["Ali, online"]

	# 3. Profile absent from getElements() falls back to UIA descendant search
	spoken.clear()
	saved.clear()
	app.getElements = lambda: []
	ns["script_read_prifile_name"](app, None)
	assert spoken == ["Sara, last seen 5 minutes ago"]
	assert saved["profile name"] is fallback_profile


def test_progress_sound_frequency_and_enhanced_tones_override(monkeypatch):
	beeps = []
	enabled = {"play_progress_sound": True}
	ns = {
		"conf": SimpleNamespace(get=lambda key, default=None: enabled.get(key, default)),
		"tones": SimpleNamespace(beep=lambda freq, dur: beeps.append((freq, dur))),
		"log": SimpleNamespace(debug=lambda *args, **kwargs: None),
	}
	_load_top_functions(UNIGRAM_PATH, ["_progress_tone_range", "play_progress_sound"], ns)

	# Default range 220..1760 Hz: logarithmic scale gives 220, ~622, 1760
	monkeypatch.delitem(__import__("sys").modules, "config", raising=False)
	assert ns["play_progress_sound"](0) is True
	assert ns["play_progress_sound"](50) is True
	assert ns["play_progress_sound"](100) is True
	assert beeps == [(220, 40), (622, 40), (1760, 40)]

	# Respects Enhanced Tones panMinHz / panMaxHz when configured
	beeps.clear()
	fake_config = SimpleNamespace(conf={"enhancedTones": {"panMinHz": 300, "panMaxHz": 1200}})
	monkeypatch.setitem(__import__("sys").modules, "config", fake_config)
	assert ns["play_progress_sound"](0) is True
	assert ns["play_progress_sound"](50) is True
	assert ns["play_progress_sound"](100) is True
	assert beeps == [(300, 40), (600, 40), (1200, 40)]

	# Invalid range falls back safely to 220..1760 Hz
	beeps.clear()
	fake_config.conf["enhancedTones"] = {"panMinHz": 500, "panMaxHz": 400}
	assert ns["play_progress_sound"](100) is True
	assert beeps == [(1760, 40)]

	# Disabled setting plays nothing
	beeps.clear()
	enabled["play_progress_sound"] = False
	assert ns["play_progress_sound"](50) is False
	assert beeps == []


def test_cnf_coerces_string_booleans_and_corrupted_integers():
	module = _parse(CNF_PATH)
	spec_node = next(
		node for node in module.body
		if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "spec"
	)
	cnf_cls = next(node for node in module.body if isinstance(node, ast.ClassDef) and node.name == "cnf")
	ns = {"os": __import__("os"), "shutil": shutil, "lang": "en"}
	exec(compile(ast.Module(body=[spec_node, cnf_cls], type_ignores=[]), str(CNF_PATH), "exec"), ns)

	class FakeConf(dict):
		def __init__(self, initial):
			super().__init__(initial)
			self.writes = 0

		def write(self):
			self.writes += 1

	instance = ns["cnf"].__new__(ns["cnf"])
	instance.conf = FakeConf({
		"play_progress_sound": "False",
		"play_typing_sound": "True",
		"fileTransferProgressInterval": "15",
	})
	instance._coerce_types()
	assert instance.get("play_progress_sound") is False
	assert instance.get("play_typing_sound") is True
	assert instance.get("fileTransferProgressInterval") == 15

	# Corrupted integer falls back to spec default (1) instead of crashing wx.SpinCtrl
	instance.conf["fileTransferProgressInterval"] = "not-a-number"
	instance._coerce_types()
	assert instance.get("fileTransferProgressInterval") == 1

	# Bool passed to an integer key or string passed to bool via set() are coerced cleanly
	instance.set("play_progress_sound", "yes")
	assert instance.get("play_progress_sound") is True
	instance.set("fileTransferProgressInterval", "25")
	assert instance.get("fileTransferProgressInterval") == 25
	instance.set("fileTransferProgressInterval", True)
	assert type(instance.get("fileTransferProgressInterval")) is int


def test_shared_media_child_transfer_watches_only_active_file_buttons():
	module = _parse(UNIGRAM_PATH)
	re_node = next(
		node for node in module.body
		if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "_TRANSFER_VALUE_RE"
	)
	tracker_cls = next(
		node for node in module.body
		if isinstance(node, ast.ClassDef) and node.name == "File_transfer_progress_tracking"
	)
	roles = SimpleNamespace(BUTTON="button", LINK="link", LISTITEM="listitem")
	starts = []
	ns = {
		"re": __import__("re"),
		"Role": roles,
		"_is_file_button": lambda obj: getattr(obj, "is_file_button", False),
		"_find_ancestor_by_automation_id": lambda obj, aids, max_depth=10: getattr(obj, "in_messages", False) or None,
	}
	exec(compile(ast.Module(body=[re_node, tracker_cls], type_ignores=[]), str(UNIGRAM_PATH), "exec"), ns)
	tracker = ns["File_transfer_progress_tracking"]
	tracker._read_fresh_value = classmethod(lambda cls, obj: obj.value)
	tracker.start = classmethod(lambda cls: starts.append(True))

	# Non-file button with numeric value (e.g. volume "80") must NOT be watched
	volume_btn = _make_node(role=roles.BUTTON, value="80", file_button=False)
	fake_file_btn = _make_node(role=roles.BUTTON, value="80", file_button=True)
	completed_btn = _make_node(role=roles.BUTTON, value="100%", file_button=True)
	row_ignore = _make_node(role=roles.LISTITEM, children=[volume_btn, fake_file_btn, completed_btn])
	tracker._watched = None
	tracker._child_scan_key = None
	tracker._watch_child_transfer(row_ignore)
	assert tracker._watched is None
	assert starts == []

	# Active download FileButton with Persian digits ("۴۵%") in Shared Media IS watched
	active_btn = _make_node(role=roles.BUTTON, value="۴۵%", file_button=True)
	row_active = _make_node(role=roles.LISTITEM, children=[active_btn])
	tracker._watched = None
	tracker._child_scan_key = None
	tracker._watch_child_transfer(row_active)
	assert tracker._watched == (active_btn, row_active)
	assert starts == [True]

	# Rows inside Messages are skipped to avoid blocking on complex XAML trees
	row_in_msgs = _make_node(role=roles.LISTITEM, children=[active_btn])
	row_in_msgs.in_messages = True
	tracker._watched = None
	tracker._child_scan_key = None
	tracker._watch_child_transfer(row_in_msgs)
	assert tracker._watched is None
