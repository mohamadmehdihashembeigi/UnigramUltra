import ast
import time
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[1]
SOURCE_PATH = ROOT / "addon" / "appModules" / "unigram.py"
SOURCE = ast.parse(SOURCE_PATH.read_text(encoding="utf-8"))


class FakeUIA(SimpleNamespace):
	__hash__ = object.__hash__

	def __eq__(self, other):
		return self is other


def _namespace(focus=None):
	nodes = [n for n in SOURCE.body if isinstance(n, ast.FunctionDef) and n.name == "_relative"]
	app = next(n for n in SOURCE.body if isinstance(n, ast.ClassDef) and n.name == "AppModule")
	wanted = ("event_gainFocus", "_restore_chat_list_focus", "script_action_escape_key", "is_message_object")
	nodes += [n for n in app.body if isinstance(n, ast.FunctionDef) and n.name in wanted]
	def inside(obj, automation_id, max_depth=8):
		return automation_id in getattr(obj, "ancestors", ())

	ns = {
		"Role": SimpleNamespace(LIST="list", LISTITEM="listItem", BUTTON="button"),
		"UIA": FakeUIA,
		"api": SimpleNamespace(getFocusObject=lambda: focus),
		"log": SimpleNamespace(debugWarning=lambda *args, **kwargs: None),
		"time": time,
		"_": lambda text: text,
		"message": lambda text: None,
		"_is_on_screen": lambda obj: obj is not None,
		"_has_ancestor_with_automation_id": inside,
	}
	exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE_PATH), "exec"), ns)
	return ns


def _chats():
	focused = []
	chat_list = FakeUIA(role="list", UIAAutomationId="ChatsList", parent=None)
	header = FakeUIA(role="button", UIAAutomationId="ArchivedChats", parent=chat_list, ancestors=("ChatsList",))
	first = FakeUIA(role="listItem", UIAAutomationId="", parent=chat_list, previous=header)
	second = FakeUIA(role="listItem", UIAAutomationId="", parent=chat_list, previous=first)
	chat = FakeUIA(role="listItem", UIAAutomationId="", parent=chat_list, previous=second)
	chat.setFocus = lambda: focused.append(chat)
	elsewhere = FakeUIA(role="button", UIAAutomationId="Other", parent=None)
	return SimpleNamespace(
		list=chat_list, header=header, first=first, second=second, chat=chat, elsewhere=elsewhere, focused=focused
	)


def _app(ns, chats, **extra):
	app = SimpleNamespace(
		_chat_list_return=None,
		is_exit_from_media=False,
		is_profile_open=False,
		comments_closed=False,
		get_profile_panel=lambda: None,
		saved_items={"last focused chat": chats.chat},
	)
	for name in ("_restore_chat_list_focus", "is_message_object"):
		setattr(app, name, lambda *args, _name=name: ns[_name](app, *args))
	for name, value in extra.items():
		setattr(app, name, value)
	return app


def _press_escape(focus, chats=None, **extra):
	chats = chats or _chats()
	ns = _namespace(focus)
	app = _app(ns, chats, **extra)
	sent = []
	ns["script_action_escape_key"](app, SimpleNamespace(send=lambda: sent.append(True)))
	assert sent == [True]
	return app


@pytest.mark.parametrize("target", ["header", "first", "list"])
def test_focus_at_the_start_of_the_list_returns_to_the_chat(target):
	chats = _chats()
	ns = _namespace()
	app = _app(ns, chats, _chat_list_return=(chats.chat, time.monotonic() + 5))

	ns["event_gainFocus"](app, getattr(chats, target), lambda: pytest.fail("announced the fallback focus"))

	assert chats.focused == [chats.chat]
	assert app._chat_list_return is None


@pytest.mark.parametrize("target", ["chat", "second", "elsewhere"])
def test_other_focus_is_left_alone(target):
	chats = _chats()
	ns = _namespace()
	app = _app(ns, chats, _chat_list_return=(chats.chat, time.monotonic() + 5))

	assert ns["_restore_chat_list_focus"](app, getattr(chats, target)) is False
	assert chats.focused == []
	assert app._chat_list_return is None


def test_late_focus_is_left_alone():
	chats = _chats()
	ns = _namespace()
	app = _app(ns, chats, _chat_list_return=(chats.chat, time.monotonic() - 1))

	assert ns["_restore_chat_list_focus"](app, chats.header) is False
	assert chats.focused == []


def test_a_forum_topic_is_not_restored():
	chats = _chats()
	chats.list.UIAAutomationId = "TopicList"
	ns = _namespace()
	app = _app(ns, chats, _chat_list_return=(chats.chat, time.monotonic() + 5))

	assert ns["_restore_chat_list_focus"](app, chats.first) is False
	assert chats.focused == []


def test_a_chat_that_cannot_be_focused_lets_the_event_through():
	chats = _chats()

	def gone():
		raise RuntimeError("element gone")

	chats.chat.setFocus = gone
	ns = _namespace()
	app = _app(ns, chats, _chat_list_return=(chats.chat, time.monotonic() + 5))

	assert ns["_restore_chat_list_focus"](app, chats.header) is False


@pytest.mark.parametrize("focus", [
	FakeUIA(UIAAutomationId="Message_item", parent=None),
	FakeUIA(UIAAutomationId="Messages", parent=None),
	FakeUIA(UIAAutomationId="TextField", parent=None),
	FakeUIA(UIAAutomationId="Profile", parent=None),
	FakeUIA(UIAAutomationId="Play", parent=None, ancestors=("Messages",)),
])
def test_escape_in_an_open_chat_remembers_its_row(focus):
	chats = _chats()

	app = _press_escape(focus, chats)

	assert app._chat_list_return[0] is chats.chat


def test_escape_outside_an_open_chat_remembers_nothing():
	focus = FakeUIA(UIAAutomationId="SearchField", parent=None)

	assert _press_escape(focus, _chat_list_return=("stale", 0))._chat_list_return is None


def test_escape_from_the_media_viewer_remembers_nothing():
	focus = FakeUIA(UIAAutomationId="Messages", parent=None)

	app = _press_escape(focus, is_exit_from_media=True, saved_items={})

	assert app._chat_list_return is None


def test_escape_in_comments_still_marks_them_closed():
	topics = FakeUIA(UIAAutomationId="TopicList", parent=None)
	app = _press_escape(FakeUIA(UIAAutomationId="Messages", parent=topics))

	assert app.comments_closed is True
	assert app._chat_list_return is None
