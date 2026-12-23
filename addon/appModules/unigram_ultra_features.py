# -*- coding: utf-8 -*-
"""Unigram Ultra 2.0.0 feature helpers: live playback status, quick jumps, structured polls, and inline buttons."""

import re


_PRIVATE_USE_RE = re.compile(r"[\ue000-\uf8ff]")
_PLAYBACK_TIME_RE = re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?(?:\s*/\s*\d{1,2}:\d{2}(?::\d{2})?)?\b")
_SPEED_RE = re.compile(r"\b\d+(?:[.,]\d+)?\s*[x×]\b", re.IGNORECASE)
_PERCENT_RE = re.compile(r"\b\d{1,3}\s*%")
_UNREAD_COUNT_RE = re.compile(
    r"(?:\b[1-9]\d*\s+(?:unread\s+messages?|unread)\b|"
    r"[1-9۰-۹٠-٩][\d۰-۹٠-٩]*\s+(?:پیام\s+خوانده‌?نشده|خوانده‌?نشده)|"
    r"\b[1-9]\d*\s+(?:непрочитан|непрочитаних))",
    re.IGNORECASE,
)

# Non-inline control automation IDs that sit inside normal message rows
_STANDARD_MESSAGE_CONTROL_IDS = frozenset((
    "Button",
    "Download",
    "Overlay",
    "Thread",
    "Reply",
    "Recognize",
    "ActionButton",
    "HeaderLabel",
    "Votes",
    "Question",
    "QuestionText",
    "Reactions",
    "ButtonMore",
    "Share",
))


def _clean_text(value):
    if not value:
        return ""
    return _PRIVATE_USE_RE.sub("", str(value)).strip()


def _safe_children(obj):
    try:
        return tuple(obj.children or ())
    except Exception:
        return ()


def _safe_attr(obj, name, default=""):
    try:
        val = getattr(obj, name, default)
        return default if val is None else val
    except Exception:
        return default


def _is_visible(obj):
    if obj is None:
        return False
    try:
        loc = obj.location
        if loc is None:
            return True
        return bool(loc.width > 0 and loc.height > 0)
    except Exception:
        return False


def extract_playback_status(elements=(), playback_button=None, slider=None, speed_button=None):
    """Build a concise live playback readout (track, elapsed/total time, speed) without moving focus."""
    if playback_button is None:
        playback_button = next(
            (el for el in elements if _safe_attr(el, "UIAAutomationId") == "PlaybackButton"),
            None,
        )
    if speed_button is None:
        speed_button = next(
            (el for el in elements if _safe_attr(el, "UIAAutomationId") == "SpeedButton"),
            None,
        )
    if playback_button is None and slider is None and speed_button is None:
        return ""

    title = ""
    time_text = ""
    speed_text = ""

    # Collect controls from the PlaybackHeader card (up to 2 ancestor levels above
    # PlaybackButton, since Unigram 13.x groups LeftButtons, ViewButton, and RightButtons
    # under Card).
    scan_nodes = []
    seen_ids = set()

    def _collect(root, max_nodes=30):
        queue = list(_safe_children(root))
        steps = 0
        while queue and steps < max_nodes:
            node = queue.pop(0)
            steps += 1
            nid = id(node)
            if nid in seen_ids:
                continue
            seen_ids.add(nid)
            scan_nodes.append(node)
            queue.extend(_safe_children(node))

    if playback_button is not None:
        container = getattr(playback_button, "parent", None)
        if container is not None:
            _collect(container, max_nodes=24)
            grandparent = getattr(container, "parent", None)
            if grandparent is not None and _safe_attr(grandparent, "UIAAutomationId") != "Root" and len(scan_nodes) < 20:
                _collect(grandparent, max_nodes=30)

    for sib in scan_nodes:
        aid = _safe_attr(sib, "UIAAutomationId")
        name = _clean_text(_safe_attr(sib, "name"))
        if not name:
            continue
        if aid in ("TitleLabel", "Title", "TitleLabel1", "TitleLabel2", "Label1", "Label2") and not title:
            title = name
        elif aid in ("SubtitleLabel", "Subtitle", "SubtitleLabel1", "SubtitleLabel2", "TimeText", "TimeElapsed", "TimeDuration"):
            m = _PLAYBACK_TIME_RE.search(name)
            if m and not time_text:
                time_text = m.group(0)
            elif not title and aid in ("SubtitleLabel", "Subtitle", "SubtitleLabel1", "SubtitleLabel2"):
                title = name
        elif aid in ("SpeedText", "SpeedButton") and not speed_text:
            speed_text = name
        elif not time_text:
            m = _PLAYBACK_TIME_RE.search(name)
            if m:
                time_text = m.group(0)
        if not speed_text and _SPEED_RE.search(name):
            speed_text = _SPEED_RE.search(name).group(0)

    if not speed_text and speed_button is not None:
        speed_text = _clean_text(_safe_attr(speed_button, "name"))

    if not time_text and slider is not None:
        for attr in ("value", "name"):
            val = _clean_text(_safe_attr(slider, attr))
            if not val:
                continue
            m = _PLAYBACK_TIME_RE.search(val)
            if m:
                time_text = m.group(0)
                break
            if _PERCENT_RE.search(val):
                time_text = val
                break

    if not title and playback_button is not None:
        pb_name = _clean_text(_safe_attr(playback_button, "name"))
        if pb_name:
            title = pb_name

    parts = [p for p in (title, time_text, speed_text) if p]
    return ", ".join(parts)


def is_unread_chat_row(chat_obj):
    """Return True when a ChatsList item has unread messages."""
    if chat_obj is None:
        return False
    for child in _safe_children(chat_obj):
        aid = _safe_attr(child, "UIAAutomationId")
        if aid in ("UnreadBadge", "UnreadCount", "UnreadMentionsBadge"):
            val = _clean_text(_safe_attr(child, "name"))
            if val and val != "0":
                return True
    name = _clean_text(_safe_attr(chat_obj, "name"))
    return bool(name and _UNREAD_COUNT_RE.search(name))


def find_next_unread_chat(chat_list, current_focus=None, skip_fn=None):
    """Find the next unread chat row in ChatsList after current_focus, wrapping around."""
    if chat_list is None:
        return None
    items = []
    for child in _safe_children(chat_list):
        if skip_fn is not None and skip_fn(child):
            continue
        if _safe_attr(child, "UIAAutomationId") == "ArchivedChats":
            continue
        items.append(child)
    if not items:
        return None

    start_idx = -1
    if current_focus is not None:
        for idx, item in enumerate(items):
            if item == current_focus:
                start_idx = idx
                break

    ordered = items[start_idx + 1:] + items[: start_idx + 1] if start_idx >= 0 else items
    for item in ordered:
        if item != current_focus and is_unread_chat_row(item):
            return item
    if start_idx >= 0 and is_unread_chat_row(items[start_idx]):
        return items[start_idx]
    return None


def find_pinned_message_bar(elements=(), find_descendant=None, ui_root=None):
    """Locate the open chat's pinned message header bar button/link."""
    pinned_ids = ("PinnedMessage", "PinnedHeader", "PinnedMessageBar", "PinnedButton")
    for el in elements:
        aid = _safe_attr(el, "UIAAutomationId")
        if aid in pinned_ids and _is_visible(el):
            return el
    if find_descendant is not None and ui_root is not None:
        for aid in pinned_ids:
            found = find_descendant(ui_root, aid)
            if found is not None and _is_visible(found):
                return found
    return None


def pinned_message_preview(bar_obj):
    """Extract clean readable text from Unigram's pinned message header bar."""
    if bar_obj is None:
        return ""
    parts = []
    base = _clean_text(_safe_attr(bar_obj, "name"))
    for child in _safe_children(bar_obj):
        txt = _clean_text(_safe_attr(child, "name"))
        if txt and txt not in parts:
            parts.append(txt)
    if parts:
        return ", ".join(parts)
    return base


def find_unread_mentions_or_reactions_button(find_descendant, ui_root):
    """Locate Unigram's floating unread @ mentions, reactions, or poll votes button."""
    if find_descendant is None or ui_root is None:
        return None, ""
    for aid, kind in (
        ("MentionsButton", "mentions"),
        ("ReactionsButton", "reactions"),
        ("PollVotesButton", "reactions"),
    ):
        btn = find_descendant(ui_root, aid)
        if btn is not None and _is_visible(btn):
            return btn, kind
    return None, ""


def format_structured_poll(
    obj,
    question_name,
    role_togglebutton,
    role_progressbar,
    state_pressed,
    state_checked,
    translate_fn=lambda s: s,
):
    """Build a structured, screen-reader-friendly summary of a Unigram poll message."""
    votes_text = ""
    option_entries = []

    for el in _safe_children(obj):
        el_aid = _safe_attr(el, "UIAAutomationId")
        if el_aid == "Votes":
            votes_text = _clean_text(_safe_attr(el, "name"))
            continue

        role = _safe_attr(el, "role", None)
        first_child = getattr(el, "firstChild", None)
        is_poll_option = (
            role == role_togglebutton
            and (
                _safe_attr(first_child, "role", None) == role_progressbar
                or el_aid in ("PollOption", "Option")
            )
        )
        if not is_poll_option:
            continue

        children = _safe_children(el)
        option_label = _clean_text(_safe_attr(el, "name"))
        percent_text = ""
        is_correct = False
        is_voted = False

        states = _safe_attr(el, "states", ()) or ()
        if state_pressed in states or state_checked in states:
            is_voted = True

        for ch in children:
            ch_role = _safe_attr(ch, "role", None)
            ch_raw = str(_safe_attr(ch, "name") or "")
            if "\uf13e" in ch_raw:
                is_correct = True
            if "\ue73e" in ch_raw:
                is_voted = True
            ch_clean = _clean_text(ch_raw)
            if ch_role == role_progressbar:
                p_val = _clean_text(_safe_attr(ch, "value"))
                if p_val and p_val != "0%":
                    percent_text = p_val
            elif ch_clean and _PERCENT_RE.fullmatch(ch_clean):
                percent_text = ch_clean
            elif ch_clean and not option_label:
                option_label = ch_clean

        if not option_label and len(children) > 1:
            option_label = _clean_text(_safe_attr(children[1], "name"))
        if not option_label:
            continue

        meta = []
        if percent_text and percent_text not in option_label:
            meta.append(percent_text)
        if is_voted:
            meta.append(translate_fn("Voted"))
        if is_correct:
            meta.append(translate_fn("Right answer"))

        idx_num = len(option_entries) + 1
        if meta:
            option_entries.append(f"{idx_num}. {option_label} ({', '.join(meta)})")
        else:
            option_entries.append(f"{idx_num}. {option_label}")

    if not votes_text and not option_entries:
        return None

    segments = []
    if votes_text:
        segments.append(votes_text)
    if option_entries:
        segments.append(f"{translate_fn('Answer options')}: {'; '.join(option_entries)}")
    return ". " + ". ".join(segments) + ". "


def find_interactive_message_buttons(obj, role_button, role_link, role_togglebutton):
    """Return bot inline keyboard buttons or poll option toggle buttons inside a focused message."""
    if obj is None:
        return []
    buttons = []
    queue = list(_safe_children(obj))
    visited = 0
    while queue and visited < 80:
        node = queue.pop(0)
        visited += 1
        aid = _safe_attr(node, "UIAAutomationId")
        role = _safe_attr(node, "role", None)
        if aid in _STANDARD_MESSAGE_CONTROL_IDS:
            continue
        if role == role_togglebutton:
            first_child = getattr(node, "firstChild", None)
            if aid in ("PollOption", "Option") or _safe_attr(first_child, "name") is not None:
                buttons.append(node)
                continue
        if role in (role_button, role_link):
            name = _clean_text(_safe_attr(node, "name"))
            if name and _is_visible(node):
                buttons.append(node)
            continue
        queue.extend(_safe_children(node))
    return buttons
