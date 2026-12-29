"""Widget helpers."""

from pkg.core.engine import Engine

try:
    from pkg.core.engine import count
except ImportError:
    count = None


class Widget:
    """A tiny widget with a name."""

    def __init__(self, name: str = "w") -> None:
        self.name = name

    def describe(self) -> str:
        """Return a human readable description."""
        return self._prefix() + self.name

    def _prefix(self) -> str:
        return "widget"


class _Internal:
    """Private helper kept out of the public API."""

    def label(self) -> str:
        return "internal"


def build(name: str) -> Widget:
    """Build a widget and run the engine on it."""
    widget = Widget()
    Engine().run(widget)
    return widget
