"""Optional Qt Widgets bridge for Chef scripts."""
import sys


class UIHandle:
    __slots__ = ("kind", "widget", "layout", "application", "meta")

    def __init__(self, kind, widget=None, layout=None, application=None, **meta):
        self.kind, self.widget, self.layout = kind, widget, layout
        self.application, self.meta = application, meta


class QtBridge:
    def __init__(self):
        self.qt = None
        self.app = None
        self.handles = []

    def _qt(self):
        if self.qt is None:
            try:
                from PySide6 import QtWidgets
            except ImportError as exc:
                raise RuntimeError("Chef UI requires PySide6. Install with: python -m pip install PySide6") from exc
            self.qt = QtWidgets
        return self.qt

    def _app(self):
        if self.app is None:
            raise RuntimeError("Call ui.application() before creating UI elements.")
        return self.app

    def _widget(self, handle):
        if not isinstance(handle, UIHandle) or handle.widget is None:
            raise TypeError("Expected a UI element handle.")
        return handle.widget

    def _layout(self, parent):
        self._app()
        if not isinstance(parent, UIHandle) or parent.layout is None:
            raise TypeError("Parent must be a window or layout container.")
        return parent.layout

    def application(self, title="Chef Application"):
        Qt = self._qt()
        existing = Qt.QApplication.instance()
        if existing is not None and not isinstance(existing, Qt.QApplication):
            raise RuntimeError("An incompatible QGuiApplication already exists.")
        app = existing or Qt.QApplication(sys.argv)
        app.setApplicationName(str(title))
        self.app = UIHandle("application", application=app)
        return self.app

    def window(self, app, title="Chef Window", width=900, height=600,
               minimum_width=480, minimum_height=320):
        if app is not self._app():
            raise ValueError("Window belongs to a different application.")
        Qt = self._qt()
        widget = Qt.QWidget()
        widget.setWindowTitle(str(title))
        widget.resize(int(width), int(height))
        widget.setMinimumSize(int(minimum_width), int(minimum_height))
        layout = Qt.QVBoxLayout(widget)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)
        handle = UIHandle("window", widget, layout, self.app)
        self.handles.append(handle)
        return handle

    def _container(self, parent, horizontal, spacing):
        Qt = self._qt()
        layout_parent = self._layout(parent)
        widget = Qt.QWidget()
        layout = Qt.QHBoxLayout(widget) if horizontal else Qt.QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(max(0, int(spacing)))
        layout_parent.addWidget(widget)
        handle = UIHandle("row" if horizontal else "column", widget, layout, self.app)
        self.handles.append(handle)
        return handle

    def column(self, parent, spacing=8): return self._container(parent, False, spacing)
    def row(self, parent, spacing=8): return self._container(parent, True, spacing)

    def grid(self, parent, columns=2, spacing=8):
        Qt = self._qt()
        self._layout(parent)
        widget = Qt.QWidget()
        layout = Qt.QGridLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(max(0, int(spacing)))
        parent.layout.addWidget(widget)
        handle = UIHandle("grid", widget, layout, self.app,
                          columns=max(1, int(columns)), next=0)
        self.handles.append(handle)
        return handle

    def add(self, parent, child, row=None, column=None):
        layout = self._layout(parent)
        widget = self._widget(child)
        if parent.kind == "grid":
            columns = parent.meta["columns"]
            cell = parent.meta["next"]
            layout.addWidget(widget, int(row) if row is not None else cell // columns,
                             int(column) if column is not None else cell % columns)
            parent.meta["next"] = cell + 1
        else:
            layout.addWidget(widget)
        return child

    def _make(self, parent, widget, kind):
        self._layout(parent).addWidget(widget)
        handle = UIHandle(kind, widget, application=self.app)
        self.handles.append(handle)
        return handle

    def label(self, parent, text=""): return self._make(parent, self._qt().QLabel(str(text)), "label")
    def button(self, parent, text="Button"): return self._make(parent, self._qt().QPushButton(str(text)), "button")

    def text_input(self, parent, text="", placeholder=""):
        widget = self._qt().QLineEdit(str(text))
        widget.setPlaceholderText(str(placeholder))
        return self._make(parent, widget, "text_input")

    def text_area(self, parent, text="", placeholder=""):
        widget = self._qt().QPlainTextEdit(str(text))
        widget.setPlaceholderText(str(placeholder))
        return self._make(parent, widget, "text_area")

    def checkbox(self, parent, text, checked=False):
        widget = self._qt().QCheckBox(str(text))
        widget.setChecked(bool(checked))
        return self._make(parent, widget, "checkbox")

    def combo_box(self, parent, items):
        widget = self._qt().QComboBox()
        widget.addItems([str(item) for item in items])
        return self._make(parent, widget, "combo_box")

    def get_text(self, element):
        widget, Qt = self._widget(element), self._qt()
        if isinstance(widget, Qt.QLineEdit): return widget.text()
        if isinstance(widget, Qt.QPlainTextEdit): return widget.toPlainText()
        if isinstance(widget, (Qt.QLabel, Qt.QPushButton)): return widget.text()
        if isinstance(widget, Qt.QComboBox): return widget.currentText()
        if isinstance(widget, Qt.QCheckBox): return widget.isChecked()
        raise TypeError("Element has no readable value.")

    def set_text(self, element, value):
        widget, Qt = self._widget(element), self._qt()
        if isinstance(widget, Qt.QPlainTextEdit): widget.setPlainText(str(value))
        elif isinstance(widget, (Qt.QLineEdit, Qt.QLabel, Qt.QPushButton)): widget.setText(str(value))
        elif isinstance(widget, Qt.QComboBox):
            index = widget.findText(str(value))
            if index >= 0: widget.setCurrentIndex(index)
            else: widget.setCurrentText(str(value))
        elif isinstance(widget, Qt.QCheckBox): widget.setChecked(bool(value))
        else: raise TypeError("Element does not support set_text().")
        return value

    def on(self, element, event, callback):
        widget = self._widget(element)
        if not callable(callback): raise TypeError("Event handler must be callable.")
        key = (element.kind, str(event).lower())
        signals = {
            ("button", "click"): lambda: widget.clicked.connect(lambda *_: callback()),
            ("text_input", "change"): lambda: widget.textChanged.connect(callback),
            ("text_input", "submit"): lambda: widget.returnPressed.connect(lambda: callback()),
            ("text_area", "change"): lambda: widget.textChanged.connect(callback),
            ("checkbox", "change"): lambda: widget.toggled.connect(callback),
            ("combo_box", "change"): lambda: widget.currentTextChanged.connect(callback),
        }
        if key not in signals: raise ValueError(f"Unsupported event '{event}' for {element.kind}.")
        signals[key]()
        return True

    def set_enabled(self, element, enabled=True):
        self._widget(element).setEnabled(bool(enabled))
        return bool(enabled)

    def set_visible(self, element, visible=True):
        self._widget(element).setVisible(bool(visible))
        return bool(visible)

    def set_title(self, window, title):
        if window.kind != "window": raise TypeError("Expected a window.")
        window.widget.setWindowTitle(str(title))
        return str(title)

    def set_style(self, element, stylesheet):
        self._widget(element).setStyleSheet(str(stylesheet))
        return True

    def show(self, window):
        if window.kind != "window": raise TypeError("Expected a window.")
        window.widget.show()
        return True

    def run(self, app=None):
        handle = self._app()
        if app is not None and app is not handle: raise ValueError("Wrong application handle.")
        return handle.application.exec()

    def quit(self, app=None):
        handle = self._app()
        if app is not None and app is not handle: raise ValueError("Wrong application handle.")
        handle.application.quit()

    def close(self, element): self._widget(element).close()

    def exports(self):
        names = ("application", "window", "column", "row", "grid", "add", "label",
                 "button", "text_input", "text_area", "checkbox", "combo_box",
                 "get_text", "set_text", "on", "set_enabled", "set_visible",
                 "set_title", "set_style", "show", "run", "quit", "close")
        return {name: getattr(self, name) for name in names}


def build_ui_module(interpreter, module_type):
    return module_type("ui", QtBridge().exports())
