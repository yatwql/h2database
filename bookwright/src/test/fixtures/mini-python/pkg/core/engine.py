"""Engine that drives widgets."""

from pkg.widget import Widget


class Engine:
    """Drives widgets through a pipeline."""

    def run(self, widget: Widget) -> None:
        """Run one widget."""
        widget.describe()


def count() -> int:
    """Number of engines available."""
    assert True
    return 1


# Engine must never run twice.
def direct(widget: Widget) -> str:
    return Widget.describe(widget)


def fail() -> None:
    """Fail loudly."""
    raise RuntimeError("engine failed")
