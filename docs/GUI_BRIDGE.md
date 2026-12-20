# Chef GUI Bridge (experimental)

Chef now exposes an optional `ui` standard module backed by PySide6 Qt Widgets.
The module is created with the interpreter's standard modules, but PySide6 is
imported lazily only when `ui.application()` is called. Ordinary CLI programs
can therefore import and use the Chef runtime without installing Qt.

## Install

```powershell
py -m pip install "PySide6>=6.8,<7"
```

## First window

Run the example from the repository root:

```powershell
py chef.py examples/gui/hello_window.chef
```

The exact CLI invocation depends on the local Chef launcher; alternatively,
execute the file with the project's normal Chef interpreter entry point.

## API

- `ui.application(title)`: create/reuse the Qt application.
- `ui.window(app, title, width, height, minimum_width, minimum_height)`
- `ui.column(parent, spacing)`, `ui.row(parent, spacing)`, `ui.grid(parent, columns, spacing)`
- `ui.add(parent, child, row, column)`: explicitly place an element in a container.
- `ui.label(parent, text)`, `ui.button(parent, text)`
- `ui.text_input(parent, text, placeholder)`, `ui.text_area(parent, text, placeholder)`
- `ui.checkbox(parent, text, checked)`, `ui.combo_box(parent, items)`
- `ui.get_text(element)`, `ui.set_text(element, value)`
- `ui.on(element, event, handler)`: supported events are button/click,
  text_input/change or submit, text_area/change, checkbox/change and combo_box/change.
- `ui.set_enabled(element, enabled)`, `ui.set_visible(element, visible)`
- `ui.set_title(window, title)`, `ui.set_style(element, stylesheet)`
- `ui.show(window)`, `ui.run(app)`, `ui.quit(app)`, `ui.close(element)`

Event handlers are ordinary Chef functions. Qt signal callbacks execute on
the Qt GUI thread. Keep handlers short; use a worker/task abstraction for
long-running work. UI handles are opaque values and should not be inspected
or modified by Chef programs.

## Current boundary and limitations

This is the first vertical slice, not yet a complete GUI framework. It uses
Qt Widgets, not Qt Quick; it has no menus, dialogs, tables, custom painting,
async task API, declarative component system, accessibility metadata, or
designer. Those are planned follow-on layers. The bridge is intentionally
optional and does not make PySide6 a mandatory Chef runtime dependency.

The bridge currently assumes it owns the GUI event loop. Embedding into an
existing Qt Quick/QGuiApplication host (such as Kitchen) needs a separate
adapter that reuses the host's application and event loop instead of calling
`exec()` again.
