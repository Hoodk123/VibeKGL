"""Reusable pieces every page draws its states with.

A group of widgets used twice becomes a Component here, so a page never
copies a style dict. Each one is built from the SDK's own widgets, variants
and tokens: change the look by changing a variant, not by adding style=.
"""
from workpeg.ui import (
    Component, Center, Column, Container, Expanded, Icon, Row, Select,
    Spinner, Tag,
    Text,
)


class PageHeader(Component):
    """A page's title, one line under it, and its single action."""

    def __init__(self, title, subtitle, action):
        self.title = title
        self.subtitle = subtitle
        self.action = action

    def build(self):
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
    """A booking's status as a labelled, toned Tag.

    Tag(tone=) takes a literal, so each status is its own branch. The value
    is the mutable_select ref the bookings table stores.
    """

    def __init__(self, status):
        self.status = status

    def build(self):
        if self.status == "confirmed":
            return Tag("Confirmed", tone="accent", dot=True)
        elif self.status == "visited":
            return Tag("Visited", tone="success", dot=True)
        elif self.status == "no_show":
            return Tag("No-show", tone="warning", dot=True)
        elif self.status == "cancelled":
            return Tag("Cancelled", tone="critical", dot=True)
        else:
            return Tag("Reserved", tone="info", dot=True)


class StatusSelect(Component):
    """Pick a booking status; the values are the table's choice refs."""

    def __init__(self, value, on_change):
        self.value = value
        self.on_change = on_change

    def build(self):
        return Select(
            options=[
                {"value": "reserved", "label": "Reserved"},
                {"value": "confirmed", "label": "Confirmed"},
                {"value": "visited", "label": "Visited"},
                {"value": "no_show", "label": "No-show"},
                {"value": "cancelled", "label": "Cancelled"},
            ],
            value=self.value, on_change=self.on_change, label="Status",
        )


class CountrySelect(Component):
    """Where a tourist comes from, stored as an ISO country code."""

    def __init__(self, value, on_change):
        self.value = value
        self.on_change = on_change

    def build(self):
        return Select(
            options=[
                {"value": "RW", "label": "Rwanda"},
                {"value": "US", "label": "United States"},
                {"value": "GB", "label": "United Kingdom"},
                {"value": "DE", "label": "Germany"},
                {"value": "FR", "label": "France"},
                {"value": "BE", "label": "Belgium"},
                {"value": "NL", "label": "Netherlands"},
                {"value": "CA", "label": "Canada"},
                {"value": "CN", "label": "China"},
                {"value": "IN", "label": "India"},
                {"value": "KE", "label": "Kenya"},
                {"value": "UG", "label": "Uganda"},
                {"value": "TZ", "label": "Tanzania"},
                {"value": "NG", "label": "Nigeria"},
                {"value": "ZA", "label": "South Africa"},
            ],
            value=self.value, on_change=self.on_change,
            label="Country", placeholder="Choose a country",
        )


class StatCard(Component):
    """One headline number on the dashboard: an icon, a label, the value
    and a line saying what it counts."""

    def __init__(self, icon, label, value, detail):
        self.icon = icon
        self.label = label
        self.value = value
        self.detail = detail

    def build(self):
        return Container(
            Column(
                Row(
                    Icon(self.icon, size=16),
                    Text(self.label, variant="label"),
                    gap=8, align="center",
                ),
                Text(self.value, variant="title"),
                Text(self.detail, variant="caption"),
                gap=8,
            ),
            variant="card", padding=24, width=240,
        )


class CategoryTag(Component):
    """A place's category as a Tag. tone= is a literal, so it branches."""

    def __init__(self, category):
        self.category = category

    def build(self):
        if self.category == "food":
            return Tag("Food", tone="orange")
        elif self.category == "artisan":
            return Tag("Artisan", tone="purple")
        elif self.category == "culture":
            return Tag("Culture", tone="accent")
        elif self.category == "nature":
            return Tag("Nature", tone="success")
        elif self.category == "guide":
            return Tag("Guide", tone="info")
        elif self.category == "supermarket":
            return Tag("Supermarket", tone="pink")
        elif self.category == "market":
            return Tag("Market", tone="rose")
        else:
            return Tag("No category", tone="neutral")


class Stars(Component):
    """Five star icons for a rating. `icons` is worked out in a handler
    (star-filled, star-half-filled or star), so build() only draws."""

    def __init__(self, icons):
        self.icons = icons

    def build(self):
        return Container(
            Row(*[Icon(i, size=14) for i in self.icons], gap=4),
            style={"color": "var(--color-warning-icon)"},
        )
