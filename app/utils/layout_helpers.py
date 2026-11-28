"""Shared helper for safely clearing a layout before rebuilding it.

A naive clear loop that only checks `item.widget()` silently leaks any
nested layout added via `addLayout(...)`: the sub-layout is detached from
its parent layout's management, but the widgets inside it stay parented to
the container and remain visible exactly where they were last drawn. The
next rebuild then draws a new set of widgets on top of the old, orphaned
ones — producing duplicated / overlapping content.

`clear_layout()` recurses into nested layouts so every widget it manages
is actually deleted, not just detached.
"""


def clear_layout(layout):
    """Remove and delete every item in `layout`, recursing into any nested
    layouts so no orphaned widgets are left behind."""
    if layout is None:
        return
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()
            continue
        sub_layout = item.layout()
        if sub_layout is not None:
            clear_layout(sub_layout)
