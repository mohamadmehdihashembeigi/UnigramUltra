"""Unit tests for the hide-stories feature.

These exercise Stories strip detection, the focus skip, the loop guard and the
scoping of the "Set Emoji Status" link, using the same AST-extraction approach
as the other tests in this directory.
"""

import ast
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
SOURCE_PATH = ROOT / "addon" / "appModules" / "unigram.py"


def _load_app_method(name, namespace):
	module = ast.parse(SOURCE_PATH.read_text(encoding="utf-8"))
	app = next(node for node in module.body if isinstance(node, ast.ClassDef) and node.name == "AppModule")
	method = next(node for node in app.body if isinstance(node, ast.FunctionDef) and node.name == name)
	method.decorator_list = []
	exec(compile(ast.Module(body=[method], type_ignores=[]), str(SOURCE_PATH), "exec"), namespace)
	return namespace[name]


def _load_helpers():
	module = ast.parse(SOURCE_PATH.read_text(encoding="utf-8"))
	wanted_funcs = {
		"_uia_automation_id", "_has_sibling_control", "_folded_name",
		"_is_story_name", "_is_stories_strip_list", "_is_emoji_status_link",
		"_is_story_object",
	}
	wanted_consts = {
		"_STORY_NAME_PREFIXES", "_MY_STORY_NAMES", "_STORY_LIST_NAMES",
		"_SET_EMOJI_STATUS_NAMES", "_STORY_SKIP_CAP",
	}
	body = []
	for node in module.body:
		if isinstance(node, ast.FunctionDef) and node.name in wanted_funcs:
			node.decorator_list = []
			body.append(node)
		elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and node.targets[0].id in wanted_consts:
			body.append(node)
	ns = {
		"Role": SimpleNamespace(LIST="list", LISTITEM="listItem", LINK="link", BUTTON="button"),
	}
	exec(compile(ast.Module(body=body, type_ignores=[]), str(SOURCE_PATH), "exec"), ns)
	return ns


class UIA:
	def __init__(self):
		self.role = "link"
		self.name = ""
		self.parent = None
		self.UIAAutomationId = ""
		self.states = set()
		self.isFocusable = False


def _story_namespace(hide=True, is_story=False):
	def send_key(key):
		_sent.append(key)

	global _sent
	_sent = []

	ns = {
		"UIA": UIA,
		"Role": SimpleNamespace(LIST="list", LISTITEM="listItem", LINK="link", BUTTON="button", SLIDER="slider", EDITABLETEXT="editableText"),
		"conf": SimpleNamespace(get=lambda key: hide if key == "hideStories" else True),
		"_is_story_object": (lambda obj: is_story),
		"send_key_without_held_modifiers": send_key,
		"is_recording_button": lambda obj: False,
		"log": SimpleNamespace(debug=lambda *a, **k: None, debugWarning=lambda *a, **k: None),
		"_WINDOW_SURFACE_AUTOMATION_IDS": frozenset(),
		"File_transfer_progress_tracking": SimpleNamespace(active=False),
		"Chat_update": SimpleNamespace(pouse=True, restore=lambda *a, **k: None),
		"Title_change_tracking": SimpleNamespace(pouse=True, restore=lambda *a, **k: None),
		"Typing_sound_tracking": SimpleNamespace(pouse=True, restore=lambda *a, **k: None),
	}
	return ns


_sent = []


def test_stories_strip_detected_structurally():
	ns = _load_helpers()
	is_strip = ns["_is_stories_strip_list"]
	icon = SimpleNamespace(UIAAutomationId="Icon", role="link")
	container = SimpleNamespace(children=[None])  # placeholder
	strip = SimpleNamespace(UIAAutomationId="ScrollingHost", role="list", name="Geschichten", parent=None)
	parent = SimpleNamespace(children=[strip, icon])
	strip.parent = parent
	icon.parent = parent
	assert is_strip(strip) is True


def test_stories_strip_not_detected_without_icon_sibling():
	ns = _load_helpers()
	is_strip = ns["_is_stories_strip_list"]
	strip = SimpleNamespace(UIAAutomationId="ScrollingHost", role="list", name="Stories")
	strip.parent = SimpleNamespace(children=[strip])
	assert is_strip(strip) is False


def test_story_item_detected_by_parent_strip():
	ns = _load_helpers()
	is_story = ns["_is_story_object"]
	icon = SimpleNamespace(UIAAutomationId="Icon", role="link")
	parent = None
	strip = SimpleNamespace(UIAAutomationId="ScrollingHost", role="list", name="Stories")
	container = SimpleNamespace(children=[strip, icon])
	strip.parent = container
	icon.parent = container
	item = SimpleNamespace(role="listItem", name="Histoire de Marie", parent=strip)
	assert is_story(item) is True


def test_emoji_status_scoped_to_strip():
	ns = _load_helpers()
	is_link = ns["_is_emoji_status_link"]
	# Outside the strip: no ScrollingHost sibling.
	outside = SimpleNamespace(UIAAutomationId="Icon", role="link", name="Set Emoji Status", parent=SimpleNamespace(children=[]))
	outside.parent.children = [outside]
	assert is_link(outside) is False
	# Inside the strip: has ScrollingHost sibling.
	scrolling = SimpleNamespace(UIAAutomationId="ScrollingHost", role="list")
	link = SimpleNamespace(UIAAutomationId="Icon", role="link", name="Set Emoji Status")
	container = SimpleNamespace(children=[scrolling, link])
	scrolling.parent = container
	link.parent = container
	assert is_link(link) is True


def test_gain_focus_skips_story_when_enabled():
	global _sent
	_sent = []
	ns = _story_namespace(hide=True, is_story=True)
	method = _load_app_method("event_gainFocus", ns)
	app = SimpleNamespace(isUnigramWindow=True, _chat_list_return=None, _restore_focus_after_record_button=lambda o: False, _story_skip_streak=0, _lastTabDirection="tab", _classify_window_surface=lambda o: "main", _mute_record_mode_switch=lambda o, e: False, saved_items=SimpleNamespace(), comments_closed=False, skip_slider_announcement=False, isSkipName=False, isOpenProfile=False)
	obj = UIA()
	calls = []
	method(app, obj, lambda: calls.append(True))
	assert _sent == ["tab"]
	assert calls == []


def test_gain_focus_normal_when_disabled():
	global _sent
	_sent = []
	ns = _story_namespace(hide=False, is_story=True)
	method = _load_app_method("event_gainFocus", ns)
	app = SimpleNamespace(isUnigramWindow=True, _chat_list_return=None, _restore_focus_after_record_button=lambda o: False, _story_skip_streak=0, _lastTabDirection="tab", _classify_window_surface=lambda o: "main", _mute_record_mode_switch=lambda o, e: False, saved_items=SimpleNamespace(), comments_closed=False, skip_slider_announcement=False, isSkipName=False, isOpenProfile=False)
	obj = UIA()
	obj.role = "list"
	calls = []
	method(app, obj, lambda: calls.append(True))
	assert _sent == []
	assert calls == [True]


def test_skip_loop_guard_caps_forwarding():
	global _sent
	_sent = []
	ns = _story_namespace(hide=True, is_story=True)
	method = _load_app_method("event_gainFocus", ns)
	app = SimpleNamespace(isUnigramWindow=True, _chat_list_return=None, _restore_focus_after_record_button=lambda o: True, _story_skip_streak=0, _lastTabDirection="tab", _classify_window_surface=lambda o: "main", _mute_record_mode_switch=lambda o, e: False, saved_items=SimpleNamespace(), comments_closed=False, skip_slider_announcement=False, isSkipName=False, isOpenProfile=False)
	for _ in range(8):
		obj = UIA()
		method(app, obj, lambda: None)
	# Only _STORY_SKIP_CAP forwards should have happened.
	assert _sent.count("tab") <= 5


def test_persian_story_items_and_unrelated_roles():
	ns = _load_helpers()
	is_story = ns["_is_story_object"]
	my_story_fa = SimpleNamespace(role="listItem", name="استوری من", parent=None)
	peer_story_fa = SimpleNamespace(role="listItem", name="استوری از علی", parent=None)
	# Unrelated role (e.g. staticText) must exit fast without walking parent/children.
	unrelated = SimpleNamespace(role="staticText", name="Stories", UIAAutomationId="ScrollingHost")
	assert is_story(my_story_fa) is True
	assert is_story(peer_story_fa) is True
	assert is_story(unrelated) is False
