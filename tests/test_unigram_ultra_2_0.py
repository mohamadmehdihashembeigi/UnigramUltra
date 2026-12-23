# -*- coding: utf-8 -*-
"""Unit and regression tests for Unigram Ultra 2.0.0 features and Unigram 13.4 fixes."""

import ast
from pathlib import Path
import sys
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[1]
APP_MODULES = ROOT / "addon" / "appModules"
SETTINGS_PANEL = ROOT / "addon" / "GlobalPlugins" / "UnigramUltra" / "__init__.py"
sys.path.insert(0, str(APP_MODULES))

from jalali_dates import convert_date_label_to_jalali, gregorian_to_jalali  # noqa: E402
from unigram_ultra_features import (  # noqa: E402
    extract_playback_status,
    find_interactive_message_buttons,
    find_next_unread_chat,
    find_pinned_message_bar,
    find_unread_mentions_or_reactions_button,
    format_structured_poll,
    is_unread_chat_row,
    pinned_message_preview,
)


def _node(name="", aid="", role="unknown", children=(), states=(), value="", visible=True):
    loc = SimpleNamespace(width=100, height=30) if visible else SimpleNamespace(width=0, height=0)
    node = SimpleNamespace(
        name=name,
        UIAAutomationId=aid,
        role=role,
        children=list(children),
        firstChild=children[0] if children else None,
        states=set(states),
        value=value,
        location=loc,
    )
    for ch in children:
        ch.parent = node
    return node


# ---------- 1. Jalali date conversion ----------

def test_gregorian_to_jalali_known_dates():
    assert gregorian_to_jalali(2026, 3, 21) == (1405, 1, 1)
    assert gregorian_to_jalali(2026, 12, 23) == (1405, 10, 2)
    assert gregorian_to_jalali(2024, 3, 20) == (1403, 1, 1)
    assert gregorian_to_jalali(2025, 3, 20) == (1403, 12, 30)


def test_convert_date_label_english_and_persian():
    assert convert_date_label_to_jalali("23 December 2026") == "۲ دی ۱۴۰۵"
    assert convert_date_label_to_jalali("December 23, 2026") == "۲ دی ۱۴۰۵"
    assert convert_date_label_to_jalali("2026-12-23") == "۲ دی ۱۴۰۵"
    assert convert_date_label_to_jalali("23.12.2026") == "۲ دی ۱۴۰۵"
    assert convert_date_label_to_jalali("۲۳ دسامبر ۲۰۲۶") == "۲ دی ۱۴۰۵"
    assert convert_date_label_to_jalali("۲۳ دسامبر", default_year=2026) == "۲ دی"
    assert convert_date_label_to_jalali("March 21", default_year=2026) == "۱ فروردین"


def test_convert_date_label_preserves_non_dates():
    assert convert_date_label_to_jalali("Today") == "Today"
    assert convert_date_label_to_jalali("امروز") == "امروز"
    assert convert_date_label_to_jalali("دیروز") == "دیروز"
    assert convert_date_label_to_jalali("1405-10-02") == "1405-10-02"


# ---------- 2. Live audio/voice playback status ----------

def test_extract_playback_status_reads_title_time_and_speed():
    title = _node(name="Voice from Ali", aid="TitleLabel")
    subtitle = _node(name="1:23 / 3:45", aid="SubtitleLabel")
    speed = _node(name="1.5x", aid="SpeedButton")
    pb = _node(name="Pause", aid="PlaybackButton")
    _node(name="", children=[pb, title, subtitle, speed])

    status = extract_playback_status(elements=[pb, speed])
    assert status == "Voice from Ali, 1:23 / 3:45, 1.5x"


def test_extract_playback_status_falls_back_to_slider_and_returns_empty_when_idle():
    pb = _node(name="Pause", aid="PlaybackButton")
    _node(children=[pb])
    slider = _node(name="Seek", aid="Slider", value="0:42 / 2:10")
    assert extract_playback_status(elements=[pb], slider=slider) == "Pause, 0:42 / 2:10"
    assert extract_playback_status(elements=[], slider=None) == ""


# ---------- 3. Unread chat, pinned bar, and unread mentions/reactions ----------

def test_find_next_unread_chat_wraps_and_skips_stories_and_archive():
    archive = _node(name="Archived chats, 5 unread", aid="ArchivedChats")
    story = _node(name="My Story", aid="StoryItem")
    read_chat = _node(name="Alice, Hello")
    unread_badge = _node(name="3", aid="UnreadBadge")
    unread_chat_1 = _node(name="Bob, Hey", children=[unread_badge])
    unread_chat_2 = _node(name="کانال خبر، ۲ پیام خوانده‌نشده")
    chat_list = _node(aid="ChatsList", children=[archive, story, read_chat, unread_chat_1, unread_chat_2])

    assert is_unread_chat_row(unread_chat_1) is True
    assert is_unread_chat_row(unread_chat_2) is True
    assert is_unread_chat_row(read_chat) is False

    skip_stories = lambda el: el.UIAAutomationId == "StoryItem"
    assert find_next_unread_chat(chat_list, read_chat, skip_fn=skip_stories) is unread_chat_1
    assert find_next_unread_chat(chat_list, unread_chat_1, skip_fn=skip_stories) is unread_chat_2
    assert find_next_unread_chat(chat_list, unread_chat_2, skip_fn=skip_stories) is unread_chat_1


def test_pinned_message_bar_and_preview():
    t1 = _node(name="Pinned message", aid="Title")
    t2 = _node(name="\ue840 Meeting starts at 8 PM", aid="Subtitle")
    bar = _node(name="", aid="PinnedMessage", children=[t1, t2], visible=True)

    found = find_pinned_message_bar(elements=[bar])
    assert found is bar
    assert pinned_message_preview(found) == "Pinned message, Meeting starts at 8 PM"


def test_find_unread_mentions_or_reactions_button():
    mentions_btn = _node(name="Mentions", aid="MentionsButton", visible=True)
    reactions_btn = _node(name="Reactions", aid="ReactionsButton", visible=True)
    hidden_btn = _node(name="Mentions", aid="MentionsButton", visible=False)

    def lookup(_root, aid):
        return {"MentionsButton": mentions_btn}.get(aid)

    assert find_unread_mentions_or_reactions_button(lookup, object()) == (mentions_btn, "mentions")

    def lookup_react(_root, aid):
        return {"MentionsButton": hidden_btn, "ReactionsButton": reactions_btn}.get(aid)

    assert find_unread_mentions_or_reactions_button(lookup_react, object()) == (reactions_btn, "reactions")


# ---------- 4. Structured polls & inline bot buttons ----------

def test_format_structured_poll_includes_numbers_percentages_voted_and_correct():
    pb1 = _node(role="progressbar", value="65%")
    opt1 = _node(name="Python", role="togglebutton", children=[pb1, _node(name="\uf13e")], states={"pressed"})
    pb2 = _node(role="progressbar", value="35%")
    opt2 = _node(name="Rust", role="togglebutton", children=[pb2])
    votes = _node(name="20 votes", aid="Votes")
    msg = _node(name="Best language?, Sent at 10:00", children=[_node(name="Best language?", aid="QuestionText"), opt1, opt2, votes])

    out = format_structured_poll(
        msg,
        "Best language?",
        role_togglebutton="togglebutton",
        role_progressbar="progressbar",
        state_pressed="pressed",
        state_checked="checked",
    )
    assert "20 votes" in out
    assert "1. Python (65%, Voted, Right answer)" in out
    assert "2. Rust (35%)" in out


def test_find_interactive_message_buttons_filters_standard_controls():
    standard_reply = _node(name="Reply", aid="Reply", role="button")
    standard_media = _node(name="Play", aid="Button", role="button")
    inline_yes = _node(name="Confirm", aid="", role="button")
    inline_url = _node(name="Open site", aid="", role="link")
    container = _node(aid="InlineKeyboard", role="grouping", children=[inline_yes, inline_url])
    msg = _node(children=[standard_reply, standard_media, container])

    found = find_interactive_message_buttons(msg, role_button="button", role_link="link", role_togglebutton="togglebutton")
    assert found == [inline_yes, inline_url]


# ---------- 5. Unigram 13.4 _get_ui_root, gestures, and grouped settings ----------

def test_new_v2_gestures_and_no_spoiler_conflict():
    source = (APP_MODULES / "unigram.py").read_text(encoding="utf-8")
    for gesture in (
        'gesture="kb:shift+alt+T"',
        'gesture="kb:ALT+7"',
        'gesture="kb:ALT+8"',
        'gesture="kb:ALT+9"',
        'gesture="kb:ALT+B"',
        'gesture="kb:control+ALT+P"',
        'gesture="kb:control+shift+L"',
    ):
        assert gesture in source, f"Missing expected v2.0.0 gesture: {gesture}"
    # Ctrl+Shift+P belongs to Unigram's native Spoiler formatting in the typing area
    assert 'gesture="kb:control+shift+P"' not in source


def test_unigram_13_4_content_host_lookup_present():
    source = (APP_MODULES / "unigram.py").read_text(encoding="utf-8")
    assert "Microsoft.UI.Content.DesktopChildSiteBridge" in source
    assert "Windows.UI.Core.CoreWindow" in source


def test_settings_panel_has_grouped_sections_and_v2_controls():
    source = SETTINGS_PANEL.read_text(encoding="utf-8-sig")
    for group in (
        'Language and calendar',
        'Chat list and folders',
        'Messages, polls, and profiles',
        'Voice recording, sounds, and deletion',
        'File transfers and progress',
        'Updates',
    ):
        assert group in source, f"Missing settings group: {group}"
    for key in ("keepFocusOnRecordButton", "pinnedChatPosition", "structuredPollReading", "persianJalaliDates"):
        assert f'conf.get("{key}")' in source
        assert f'conf.set("{key}"' in source


def test_telegram_desktop_uses_unigram_ultra_script_category():
    source = (APP_MODULES / "telegramDesctop.py").read_text(encoding="utf-8")
    assert 'scriptCategory = "Unigram Ultra"' in source
    assert 'scriptCategory = "UnigramPlus"' not in source
