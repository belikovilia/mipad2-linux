"""Touch fixes for Prism Desktop on Phosh, without changing Prism's own files.

Prism loads the keyring backend named in PYTHON_KEYRING_BACKEND, so this module
is installed next to its libraries and named there (see latte-prism). As a
backend it stores nothing and Prism keeps using its encrypted token file. On
the first call, which comes before the window is created, it changes:

- the "Home Assistant" button opens the latte-home app and leaves Prism open;
- the window can be dragged by the bottom buttons and by its right/bottom edge;
- sliding a finger over a number tile changes the value, one tile = full range;
- on/off sensors are shown in words.
"""
import logging
import os
import subprocess

from keyring.backends import fail

log = logging.getLogger("latte_prism_ext")
DRAG = 12       # pixels before a press on a bottom button becomes a drag
POSITION = "latte_position"     # where the panel was left, in the "appearance" settings
_done = False


class Keyring(fail.Keyring):
    priority = 0

    def set_password(self, *args):
        _patch_once()
        return super().set_password(*args)

    def get_password(self, *args):
        _patch_once()
        return super().get_password(*args)


def _patch_once():
    global _done
    if _done:
        return
    _done = True
    for patch in (_home_button, _window_drag, _slide_numbers, _sensor_words):
        try:
            patch()
        except Exception:       # another Prism version: it still has to start
            log.exception("%s not applied", patch.__name__)


def _home_button():
    from ui.dashboard import Dashboard

    original = Dashboard.open_ha

    def open_ha(self, *_):
        if not os.access("/usr/local/bin/latte-home", os.X_OK):
            return original(self)
        # Prism's own libraries and Qt settings must not reach another program.
        env = {k: v for k, v in os.environ.items() if not k.startswith(("LD_", "QT_", "_PYI", "PYTHON"))}
        env["XDG_SESSION_TYPE"] = "wayland"
        # A running copy does not come to the front by itself, so raise its window.
        subprocess.Popen(
            ["/bin/sh", "-c",
             "wlrctl toplevel focus app_id:cc.belikov.home.Latte 2>/dev/null || exec /usr/local/bin/latte-home"],
            env=env, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    Dashboard.open_ha = open_ha


def _window_drag():
    """Phosh keeps every window maximized, and then phoc refuses to move any.

    Prism has a mode made for GNOME, where the panel sits inside a see-through
    maximized window and touches beside it go through. Here that mode is always
    on, and the panel is moved inside that window.
    """
    from PyQt6.QtCore import QPoint, QRect
    from PyQt6.QtWidgets import QPushButton

    import ui.dashboard as dashboard
    import ui.utils.wayland_stage as stage
    from ui.constants import RESIZE_MARGIN
    from ui.widgets.footer_button import FooterButton

    Dashboard = dashboard.Dashboard
    dashboard.is_native_wayland_blur_active = lambda: True
    stage.clear_wayland_toplevel_app_id = lambda *_: None   # Phosh finds the icon by it

    sync_region = stage.WaylandStageWindow.sync_child_region

    def sync(self):
        # The touch area follows the panel too late for a finger: take the whole screen.
        if getattr(self._live_child(), "_manual_move_offset", None) is not None:
            self.clearMask()
        else:
            sync_region(self)

    stage.WaylandStageWindow.sync_child_region = sync

    def clamp(self, area, x, y):
        return QPoint(max(0, min(x, area.width() - self.width())), max(0, min(y, area.height() - self.height())))

    def anchor(self, screen):
        area = self._wayland_stage.bounds(screen)
        saved = self.config.get("appearance", {}).get(POSITION)
        x, y = saved if isinstance(saved, list) and len(saved) == 2 else (0, area.height())
        return clamp(self, area, x, y)

    # Drawing every tile with its shadow takes far longer than a frame. So a picture of
    # the panel is moved, and the panel itself waits beyond the edge until the finger lifts.
    def begin(self, global_pos):
        window = self._wayland_stage
        start = self._target_pos = self.pos()
        self._manual_move_offset = global_pos - start
        window._fade_pixmap, window._fade_pos, window._fade_opacity = self.grab(), start, 1.0
        window.sync_child_region()
        self.move(-2 * self.width(), start.y())
        window.update()

    def move_to(self, global_pos):
        if self._manual_move_offset is None:
            return
        window, old = self._wayland_stage, self._target_pos
        new = clamp(self, window.size(), *_xy(global_pos - self._manual_move_offset))
        if new != old:
            self._target_pos = window._fade_pos = new
            window.update(QRect(old, self.size()))
            window.update(QRect(new, self.size()))

    def end(self):
        if self._manual_move_offset is None:
            return False
        window = self._wayland_stage
        self._manual_move_offset = None
        self.move(self._target_pos)
        window._fade_pixmap = None
        window.sync_child_region()
        window.update()
        self.config.setdefault("appearance", {})[POSITION] = list(_xy(self._target_pos))
        self.save_config_requested.emit()
        return True

    Dashboard._stage_anchor = anchor
    Dashboard._start_window_move = begin
    Dashboard._manual_move_to = move_to
    Dashboard._end_manual_move = end
    # Dragging the left or top edge added columns and rows; a finger does that by accident.
    # Every edge moves the panel now, and the grid is set in Prism's config only.
    dashboard.RESIZE_MARGIN = -1
    Dashboard._in_move_zone = lambda self, x, y: not (
        RESIZE_MARGIN <= x <= self.width() - RESIZE_MARGIN and RESIZE_MARGIN <= y <= self.height() - RESIZE_MARGIN)

    def panel(button):
        widget = button
        while widget is not None and not isinstance(widget, Dashboard):
            widget = widget.parentWidget()
        return widget

    def press(self, event):
        self._latte_press = event.globalPosition().toPoint()
        QPushButton.mousePressEvent(self, event)

    def move(self, event):
        owner, now = panel(self), event.globalPosition().toPoint()
        start = getattr(self, "_latte_press", None)
        if owner is None:
            return
        if start is not None and (now - start).manhattanLength() > DRAG:
            self._latte_press = None
            self.setDown(False)     # a drag is not a click
            begin(owner, start)
        if owner._manual_move_offset is not None:
            move_to(owner, now)
        else:
            QPushButton.mouseMoveEvent(self, event)

    def release(self, event):
        self._latte_press = None
        owner = panel(self)
        if owner is None or not end(owner):
            QPushButton.mouseReleaseEvent(self, event)

    FooterButton.mousePressEvent = press
    FooterButton.mouseMoveEvent = move
    FooterButton.mouseReleaseEvent = release


def _xy(point):
    return point.x(), point.y()


def _slide_numbers():
    from ui.widgets.dashboard_button import DashboardButton

    def scrubbing(self):
        return (self.config.get("type") == "input_number"
                and not self._is_resizing and not self._ignore_release)

    def set_value(self, delta):
        state = self._value if isinstance(self._value, dict) else {}
        attrs = state.get("attributes", {})
        try:
            low, high = float(attrs.get("min", 0)), float(attrs.get("max", 100))
            step = float(attrs.get("step", 1)) or 1.0
            value = self._input_start_val + delta / max(self.width(), 1) * (high - low)
            value = low + round((value - low) / step) * step
            value = round(max(low, min(high, value)), 4)
            if abs(value - float(state.get("state", 0))) > 0.0001:
                self._value = {**state, "state": str(value)}
                self.update_content()
        except (TypeError, ValueError):
            pass

    # The left and right quarters step the value; decide on release, so that a
    # slide may begin there too.
    def press_arrow(self, pos):
        state = self._value if isinstance(self._value, dict) else {}
        try:
            self._input_start_val = float(state.get("state", 0))
        except (TypeError, ValueError):
            self._input_start_val = 0.0
        self._latte_step = self._input_arrow_step(pos)
        return False

    original_click = DashboardButton._handle_click

    def click(self, pos):
        if self.config and self.config.get("type") == "input_number" and getattr(self, "_latte_step", 0):
            self._step_input_number(self._latte_step)
            return
        original_click(self, pos)

    DashboardButton._press_input_number_arrow = press_arrow
    DashboardButton._handle_click = click
    DashboardButton._scrubbing_input_number = scrubbing
    DashboardButton._set_scrubbed_value = set_value


def _sensor_words():
    from ui.widgets.dashboard_button import DashboardButton

    original = DashboardButton._STATE_APPLIERS["widget"]
    opening = {"on": "открыто", "off": "закрыто"}
    words = {"door": {"on": "открыта", "off": "закрыта"}, "window": opening, "opening": opening}

    def apply(self, state, attributes):
        value = state.get("state")
        if self.config.get("entity_id", "").startswith("binary_sensor.") and value in ("on", "off"):
            text = words.get(attributes.get("device_class"), {"on": "да", "off": "нет"})[value]
            state = {**state, "state": text}
        original(self, state, attributes)

    DashboardButton._STATE_APPLIERS = {**DashboardButton._STATE_APPLIERS, "widget": apply}
