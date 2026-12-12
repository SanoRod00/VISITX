"""Reusable pieces every page draws its states with.

A group of widgets used twice becomes a Component here, so a page never
copies a style dict. Each one is built from the SDK's own widgets, variants
and tokens: change the look by changing a variant, not by adding style=.
"""
from workpeg.ui import (
    Component, Center, Column, Container, Expanded, Icon, Row, Spinner, Tag,
    Text, viewport,
)


class PageHeader(Component):
    """A page's title, one line under it, and its single action."""

    def __init__(self, title, subtitle, action):
        self.title = title
        self.subtitle = subtitle
        self.action = action

    def build(self):
        if viewport.compact:
            # A phone has no room beside the words: the action goes under them.
            return Column(
                Column(
                    Text(self.title, variant="heading"),
                    Text(self.subtitle, variant="muted"),
                    gap=4,
                ),
                Row(self.action),
                gap=16,
            )
        return Row(
            Expanded(
                Column(
                    Text(self.title, variant="heading"),
                    Text(self.subtitle, variant="muted"),
                    gap=4,
                ),
            ),
            self.action,
            align="center", gap=16,
        )


class LoadingState(Component):
    """While a page waits for its first answer."""

    def __init__(self, label):
        self.label = label

    def build(self):
        return Center(
            Column(
                Spinner(size=24),
                Text(self.label, variant="muted"),
                gap=16, align="center",
            ),
        )


class EmptyState(Component):
    """Nothing here yet: an icon, a line, a hint and one action."""

    def __init__(self, icon, title, detail, action):
        self.icon = icon
        self.title = title
        self.detail = detail
        self.action = action

    def build(self):
        return Container(
            Column(
                Icon(self.icon, size=32),
                Text(self.title, weight="semibold"),
                Text(self.detail, variant="muted"),
                self.action,
                gap=8, align="center",
            ),
            variant="card", padding=40,
        )


class ErrorState(Component):
    """A read failed: say what the server said and offer a way on."""

    def __init__(self, message, action):
        self.message = message
        self.action = action

    def build(self):
        return Container(
            Column(
                Icon("alert-triangle", size=32),
                Text("Something went wrong", weight="semibold"),
                Text(self.message, tone="danger"),
                self.action,
                gap=8, align="center",
            ),
            variant="card", padding=40,
        )


class StatusTag(Component):
    """A stop's status (draft, approved, ready) as a labelled, toned Tag.

    Tag(tone=) takes a literal, so each status is its own branch. The word
    is always shown, so the meaning never rests on colour alone.
    """

    def __init__(self, status):
        self.status = status

    def build(self):
        if self.status == "ready":
            return Tag("Ready", tone="success", dot=True)
        elif self.status == "approved":
            return Tag("Generating...", tone="warning", dot=True)
        else:
            return Tag("Draft", tone="neutral", dot=True)


class StatCard(Component):
    """One impact counter: a label, a big number and a line under it."""

    def __init__(self, label, value, detail):
        self.label = label
        self.value = value
        self.detail = detail

    def build(self):
        return Container(
            Column(
                Text(self.label, variant="label"),
                Text(self.value, variant="display", weight="bold"),
                Text(self.detail, variant="muted"),
                gap=4,
            ),
            # Four fit on one line on a laptop; on a phone each takes the width.
            variant="card", padding=24, width=200,
            style={"@compact": {"width": "100%",
                                "padding": "var(--space-md)"}},
        )


class FormatTag(Component):
    """A visitor format with its count, in that format's colour family
    (docs/design tokens: sign purple, audio blue, picture green, captions
    amber, text slate). The words carry the meaning; colour only helps."""

    def __init__(self, fmt, label):
        self.fmt = fmt
        self.label = label

    def build(self):
        if self.fmt == "sign":
            return Tag(self.label, tone="purple", dot=True)
        elif self.fmt == "audio":
            return Tag(self.label, tone="info", dot=True)
        elif self.fmt == "picture":
            return Tag(self.label, tone="success", dot=True)
        elif self.fmt == "captions":
            return Tag(self.label, tone="orange", dot=True)
        else:
            return Tag(self.label, tone="neutral", dot=True)
