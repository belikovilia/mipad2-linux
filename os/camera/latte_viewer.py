"""Photos and videos on the whole screen, for the camera app and for latte-viewer.

Swipe for the others, pinch or tap twice to zoom in, a line of time under a video.
Loupe takes seconds here, and its sandbox runs out of memory.
"""
import glob
import math
import os
import threading
import time

import cairo
import gi

gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Gtk", "3.0")
gi.require_version("Gst", "1.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gst, Gtk

PHOTOS = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tif", ".tiff", ".heic", ".heif", ".avif", ".svg")
VIDEOS = (".mp4", ".m4v", ".mov", ".mkv", ".webm", ".avi", ".3gp", ".ogv")
CLOSEST = 8        # the largest zoom
SHARPEST = 4096    # dots along the long side of a photo that is zoomed in; more would eat the memory
KNOB = 14          # half of the knob on the line of time
CSS = b"""
.bar { padding: 16px 12px; }
.bar button { background: none; border: none; box-shadow: none; padding: 0; min-width: 56px; min-height: 56px;
  border-radius: 40px; }
.bar button.round { background: rgba(40,40,42,.6); }
.time { background: rgba(40,40,42,.75); border-radius: 28px; padding: 2px 20px; margin: 16px; color: #fff; }
.time label { color: #fff; font-size: 15px; }
.note { color: #fff; background: rgba(40,40,42,.8); border-radius: 16px; padding: 8px 16px; font-size: 15px; }
"""


def is_video(path):
    return path.lower().endswith(VIDEOS)


def clock(nanoseconds):
    seconds = max(0, round(nanoseconds / Gst.SECOND))
    hours, minutes = seconds // 3600, seconds // 60 % 60
    return f"{hours}:{minutes:02}:{seconds % 60:02}" if hours else f"{minutes}:{seconds % 60:02}"


def rounded(context, x, y, width, height, radius):
    context.new_sub_path()
    for n, (cx, cy) in enumerate(((x + width - radius, y + radius), (x + width - radius, y + height - radius),
                                  (x + radius, y + height - radius), (x + radius, y + radius))):
        context.arc(cx, cy, radius, (n - 1) * math.pi / 2, n * math.pi / 2)
    context.close_path()


def draw_back(context, _app):
    context.set_line_width(2.6)
    context.move_to(4, -9)
    context.line_to(-5, 0)
    context.line_to(4, 9)
    context.stroke()


def draw_bin(context, _app):
    context.set_line_width(2)
    context.move_to(-10, -7)
    context.line_to(10, -7)
    context.move_to(-3.5, -10)
    context.line_to(3.5, -10)
    context.move_to(-7.5, -7)
    context.line_to(-6, 10)
    context.line_to(6, 10)
    context.line_to(7.5, -7)
    for x in (-2.5, 2.5):
        context.move_to(x, -2)
        context.line_to(x, 6)
    context.stroke()


def to_surface(sample):
    shape, buffer = sample.get_caps().get_structure(0), sample.get_buffer()
    width, height = shape.get_value("width"), shape.get_value("height")
    data = bytearray(buffer.extract_dup(0, buffer.get_size()))
    return cairo.ImageSurface.create_for_data(data, cairo.Format.RGB24, width, height, width * 4)


class Buttons:
    """Round buttons with a drawing on them."""

    def button(self, drawing, style, name, action, size=24):
        button = Gtk.Button(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        self.dress(button, drawing, style, name, size)
        button.connect("clicked", action)
        return button

    def dress(self, button, drawing, style, name, size):
        """A picture instead of words; screen readers still get the name."""
        picture = Gtk.DrawingArea()
        picture.set_size_request(size, size)

        def draw(area, context):
            context.translate(area.get_allocated_width() / 2, area.get_allocated_height() / 2)
            chosen = isinstance(button, Gtk.RadioButton) and button.get_active()
            context.set_source_rgb(*((0, 0, 0) if chosen else (1, 1, 1)))
            drawing(context, self)

        picture.connect("draw", draw)
        button.add(picture)
        button.get_style_context().add_class(style)
        button.get_accessible().set_name(name)


class Viewer(Gtk.Overlay):
    """Opens at once. `app` has say(), close_viewer() and after_removal()."""

    def __init__(self, app):
        super().__init__(no_show_all=True)
        provider = Gtk.CssProvider()
        provider.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), provider, 600)
        self.app = app
        self.files, self.at, self.pictures = [], 0, {}
        self.shift, self.grab, self.playing = 0, None, False
        self.zoom, self.pan, self.pinch = 1.0, (0, 0), None
        self.close_up = None  # path and picture with all its dots, read once a photo is zoomed in
        self.tapped = 0
        self.player = self.film = self.quick = None
        self.waiting = False
        self.length, self.sought, self.finger, self.seeking, self.held = 0, None, None, False, False
        self.size = None
        self.area = Gtk.DrawingArea()
        self.area.connect("draw", self.draw)
        self.area.connect("size-allocate", self.resized)
        self.gestures = drag, pinch = Gtk.GestureDrag.new(self.area), Gtk.GestureZoom.new(self.area)
        drag.connect("drag-begin", self.pressed)
        drag.connect("drag-update", self.dragged)
        drag.connect("drag-end", self.released)
        drag.connect("cancel", self.let_go)
        pinch.connect("begin", self.pinched)
        pinch.connect("scale-changed", self.stretched)
        pinch.connect("end", self.unpinched)
        pinch.connect("cancel", self.unpinched)
        self.add(self.area)
        back = app.button(draw_back, "round", "Назад", lambda _b: app.close_viewer())
        remove = app.button(draw_bin, "round", "Удалить", lambda _b: self.remove_file())
        self.over = []
        for button, side in ((back, Gtk.Align.START), (remove, Gtk.Align.END)):
            box = Gtk.Box(halign=side, valign=Gtk.Align.START)
            box.get_style_context().add_class("bar")
            box.add(button)
            box.show_all()
            self.over.append(box)
            self.add_overlay(box)
        self.add_overlay(self.make_time())
        self.area.show()

    def make_time(self):
        self.time = Gtk.Box(spacing=14, valign=Gtk.Align.END, no_show_all=True)
        self.time.get_style_context().add_class("time")
        self.passed, self.whole = Gtk.Label(label="0:00"), Gtk.Label(label="0:00")
        # Not a Gtk.Scale: that one slows down on purpose under a finger that lingers
        self.line, self.part = Gtk.DrawingArea(), 0.0
        self.line.set_size_request(-1, 52)
        self.line.get_accessible().set_name("Время")
        self.line.connect("draw", self.draw_line)
        self.slide = Gtk.GestureDrag.new(self.line)
        self.slide.connect("drag-begin", lambda _g, x, _y: self.hold_time(True) or self.to_moment(x))
        self.slide.connect("drag-update", lambda g, across, _d: self.to_moment(g.get_start_point()[1] + across))
        self.slide.connect("end", lambda *_: self.hold_time(False))
        self.time.pack_start(self.passed, False, False, 0)
        self.time.pack_start(self.line, True, True, 0)
        self.time.pack_start(self.whole, False, False, 0)
        for widget in (self.passed, self.line, self.whole):
            widget.show()
        return self.time

    def open(self, quick):
        """What the camera has taken. `quick` is a small copy of the latest one, shown until the file is read."""
        places = [(GLib.UserDirectory.DIRECTORY_PICTURES, "*.jpg"), (GLib.UserDirectory.DIRECTORY_VIDEOS, "*.mp4")]
        found = [path for kind, end in places for path in glob.glob(os.path.join(
            GLib.get_user_special_dir(kind) or GLib.get_home_dir(), "Камера", end))]
        self.files = sorted(found, key=os.path.getmtime)
        self.quick = quick
        return self.open_files(self.files, len(self.files) - 1)

    def open_files(self, files, at):
        self.files = files
        if not files:
            return False
        self.shift, self.waiting = 0, False
        self.show()
        self.turn_to(at)
        return True

    def wait(self, quick):
        """The latest one is still being written: its small copy meanwhile."""
        self.stop_film()
        self.pictures.clear()
        self.files, self.at, self.shift, self.quick, self.waiting = [], 0, 0, quick, True
        self.show()
        self.area.queue_draw()

    def close(self):
        self.waiting = False
        self.stop_film()
        self.fit()
        self.pictures.clear()
        self.quick = None
        self.hide()

    def resized(self, _area, space):
        if self.size != (space.width, space.height):
            self.size = space.width, space.height
            self.fit()
            self.pictures.clear()
            if self.get_visible() and self.files:
                GLib.idle_add(self.load_around)

    def fit(self):
        self.zoom, self.pan, self.close_up = 1.0, (0, 0), None

    def turn_to(self, at):
        self.at = at
        self.fit()
        self.stop_film()
        for box in self.over:
            box.show()
        if is_video(self.files[at]):
            self.start_film(self.files[at])
        self.load_around()
        self.area.queue_draw()

    @staticmethod
    def read(path, width, height):
        """A photo no larger than that, turned the way its camera noted."""
        _kind, across, down = GdkPixbuf.Pixbuf.get_file_info(path)
        if not path.lower().endswith(".svg") and across and across <= width and down <= height:
            picture = GdkPixbuf.Pixbuf.new_from_file(path)
        else:
            picture = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, width, height, True)
        return picture.apply_embedded_orientation() or picture

    def load_around(self):
        """This one and its neighbours, read aside so that the finger is never kept waiting."""
        if not self.size or self.size[0] < 50:
            return False
        near = [self.files[n] for n in (self.at, self.at - 1, self.at + 1) if 0 <= n < len(self.files)]
        for path in set(self.pictures) - set(near):
            del self.pictures[path]
        missing = [path for path in near if path not in self.pictures and not is_video(path)]
        for path in missing:
            self.pictures[path] = None
        factor, size = self.area.get_scale_factor(), self.size

        def run():
            for path in missing:
                try:
                    picture = self.read(path, size[0] * factor, size[1] * factor)
                except GLib.Error:
                    picture = False
                GLib.idle_add(ready, path, picture)

        def ready(path, picture):
            if path in self.pictures and size == self.size:
                self.pictures[path] = picture and Gdk.cairo_surface_create_from_pixbuf(picture, factor, None)
                self.area.queue_draw()
            return False

        if missing:
            threading.Thread(target=run, daemon=True).start()
        return False

    def load_close_up(self):
        path = self.files[self.at]
        if self.close_up or is_video(path):
            return
        self.close_up = path, None

        def run():
            try:
                picture = self.read(path, SHARPEST, SHARPEST)
            except GLib.Error:
                return
            GLib.idle_add(ready, picture)

        def ready(picture):
            if self.close_up and self.close_up[0] == path:
                self.close_up = path, Gdk.cairo_surface_create_from_pixbuf(picture, 1, None)
                self.area.queue_draw()
            return False

        threading.Thread(target=run, daemon=True).start()

    # Drawing

    def draw(self, area, context):
        width, height = area.get_allocated_width(), area.get_allocated_height()
        context.set_source_rgb(0, 0, 0)
        context.paint()
        if self.waiting:
            self.draw_picture(context, self.quick, width, height)
        for step in (-1, 0, 1):
            left = self.shift + step * (width + 24)
            if 0 <= self.at + step < len(self.files) and -width < left < width:
                context.save()
                context.translate(left, 0)
                self.draw_one(context, self.files[self.at + step], step == 0, width, height)
                context.restore()

    def draw_picture(self, context, picture, width, height, zoom=1.0, pan=(0, 0)):
        factor = picture.get_device_scale()[0]  # one that fits is copied dot for dot
        across, down = picture.get_width() / factor, picture.get_height() / factor
        scale = min(width / across, height / down) * zoom
        context.save()
        context.translate((width - across * scale) / 2 + pan[0], (height - down * scale) / 2 + pan[1])
        context.scale(scale, scale)
        context.set_source_surface(picture)
        quick = self.playing or self.pinch or self.grab or (factor > 1 and zoom == 1)
        context.get_source().set_filter(cairo.Filter.FAST if quick else cairo.Filter.GOOD)
        context.paint()
        context.restore()

    def draw_one(self, context, path, current, width, height):
        video = is_video(path)
        picture = self.film if video and current else self.pictures.get(path)
        if not picture and current and self.at == len(self.files) - 1 and picture is not False:
            picture = self.quick
        if current and self.zoom > 1:
            if self.close_up and self.close_up[1]:
                picture = self.close_up[1]
            if picture:
                self.draw_picture(context, picture, width, height, self.zoom, self.pan)
        elif picture:
            self.draw_picture(context, picture, width, height)
        elif picture is False:
            context.set_source_rgb(0.7, 0.7, 0.7)
            context.set_font_size(18)
            context.move_to(width / 2 - 90, height / 2)
            context.show_text("Файл не читается")
        if video and not (current and (self.playing or self.held)):
            context.set_source_rgba(0, 0, 0, 0.5)
            context.arc(width / 2, height / 2, 40, 0, 2 * math.pi)
            context.fill()
            context.set_source_rgb(1, 1, 1)
            context.move_to(width / 2 - 11, height / 2 - 18)
            context.line_to(width / 2 + 20, height / 2)
            context.line_to(width / 2 - 11, height / 2 + 18)
            context.fill()

    # Zoom

    def zoom_to(self, zoom, x, y, pan=None, before=None):
        """The spot under the fingers stays there. Without `pan` and `before` it starts from the present state."""
        (left, top), before = pan or self.pan, before or self.zoom
        self.zoom = max(1.0, min(CLOSEST, zoom))
        middle, centre = self.size[0] / 2, self.size[1] / 2
        part = self.zoom / before
        self.pan = self.within(x - middle - (x - middle - left) * part, y - centre - (y - centre - top) * part)
        if self.zoom > 1:
            self.load_close_up()
        self.area.queue_draw()

    def within(self, left, top):
        """No further than the edge of the photo."""
        picture = self.pictures.get(self.files[self.at]) if self.files else None
        if not picture:
            return 0, 0
        width, height = self.size
        across, down = picture.get_width(), picture.get_height()
        scale = min(width / across, height / down) * self.zoom
        spare = max(0, across * scale - width) / 2, max(0, down * scale - height) / 2
        return tuple(max(-most, min(most, value)) for value, most in zip((left, top), spare))

    def can_zoom(self):
        return bool(self.files and not is_video(self.files[self.at]) and self.pictures.get(self.files[self.at]))

    def pinched(self, gesture, _sequence):
        self.grab = None
        self.shift = 0
        there, x, y = gesture.get_bounding_box_center()
        self.pinch = (self.zoom, self.pan, x, y) if there and self.can_zoom() else None

    def stretched(self, gesture, scale):
        there, x, y = gesture.get_bounding_box_center()
        if there and self.pinch:
            zoom, pan, start_x, start_y = self.pinch
            self.zoom_to(zoom * scale, start_x, start_y, pan, zoom)
            self.pan = self.within(self.pan[0] + x - start_x, self.pan[1] + y - start_y)

    def unpinched(self, _gesture, _sequence):
        self.pinch = None
        if self.zoom < 1.05:
            self.fit()
        self.area.queue_draw()

    # Fingers

    def pressed(self, _gesture, x, y):
        if self.files and not self.pinch:
            self.grab = x, y, self.shift, self.pan, time.monotonic()

    def let_go(self, *_):
        """A second finger came down."""
        self.grab = None

    def dragged(self, _gesture, across, down):
        if not self.grab:
            return
        if self.zoom > 1:
            self.pan = self.within(self.grab[3][0] + across, self.grab[3][1] + down)
        else:
            self.shift = self.grab[2] + across
            if self.shift > 0 and self.at == 0 or self.shift < 0 and self.at == len(self.files) - 1:
                self.shift /= 3  # nothing further
        self.area.queue_draw()

    def released(self, _gesture, across, down):
        if not self.grab:
            return
        x, y, _shift, _pan, began = self.grab
        spent = time.monotonic() - began
        self.grab = None
        if math.hypot(across, down) < 10 and spent < 0.6:
            self.shift = 0
            self.tap(x, y)
        elif self.zoom == 1:
            width = self.area.get_allocated_width()
            step = -1 if across > 0 else 1
            if (abs(across) > width / 4 or abs(across) > 40 and spent < 0.35) and 0 <= self.at + step < len(self.files):
                self.shift += step * (width + 24)
                self.turn_to(self.at + step)
            self.settle()
        self.area.queue_draw()  # finely again

    def tap(self, x, y):
        if self.player:
            self.play_or_pause()
            return
        now = time.monotonic()
        twice, self.tapped = now - self.tapped < 0.35, now
        if twice and self.can_zoom():
            self.tapped = 0
            if self.zoom > 1:
                self.fit()
            else:
                self.zoom_to(2.5, x, y)
            self.area.queue_draw()

    def settle(self):
        """Glide to the middle."""
        begin, start = self.shift, time.monotonic()

        def tick(_area, _clock):
            if self.grab or self.pinch:
                return GLib.SOURCE_REMOVE
            part = min(1, (time.monotonic() - start) / 0.22)
            self.shift = begin * (1 - part) ** 3
            self.area.queue_draw()
            return part < 1

        self.area.add_tick_callback(tick)

    def remove_file(self):
        if not self.files:
            return
        path = self.files[self.at]
        try:
            Gio.File.new_for_path(path).trash(None)
        except GLib.Error as error:
            self.app.say(f"Не удалилось: {error.message}")
            return
        self.app.say("Перенесено в корзину", 2)
        self.quick = None
        del self.files[self.at]
        self.app.after_removal(self.files[-1] if self.files else None)
        if self.files:
            self.turn_to(min(self.at, len(self.files) - 1))
        else:
            self.app.close_viewer()

    # Video

    def start_film(self, path):
        self.player = player = Gst.ElementFactory.make("playbin")
        sink = Gst.parse_bin_from_description(
            "videoconvert ! videoscale method=nearest-neighbour ! video/x-raw,format=BGRx,width=(int)[1,1024],"
            "height=(int)[1,1024],pixel-aspect-ratio=1/1 ! videoflip video-direction=auto "
            "! appsink name=out emit-signals=true max-buffers=1 drop=true", True)
        out = sink.get_by_name("out")
        for signal, pull in (("new-preroll", "pull-preroll"), ("new-sample", "pull-sample")):
            out.connect(signal, self.frame, pull, player)
        player.set_property("video-sink", sink)
        player.set_property("uri", GLib.filename_to_uri(path))
        bus = player.get_bus()
        bus.add_signal_watch()
        bus.connect("message::eos", lambda *_: self.film_ended(player))
        bus.connect("message::async-done", lambda *_: self.arrived(player))
        bus.connect("message::error", lambda _b, m: self.app.say("Видео не читается: " + m.parse_error()[0].message))
        player.set_state(Gst.State.PAUSED)
        self.length, self.sought, self.seeking, self.held = 0, None, False, False
        self.part = 0.0
        self.passed.set_text("0:00")
        self.whole.set_text("")
        self.time.show()

    def frame(self, sink, pull, player):
        picture = to_surface(sink.emit(pull))

        def put():
            if player is self.player:
                self.film = picture
                self.area.queue_draw()
            return False

        GLib.idle_add(put)
        return Gst.FlowReturn.OK

    def play_or_pause(self):
        if self.player:
            self.playing = not self.playing
            self.player.set_state(Gst.State.PLAYING if self.playing else Gst.State.PAUSED)
            for box in self.over:
                box.set_visible(not self.playing)
            if self.playing:
                GLib.timeout_add(200, self.follow, self.player)
            self.area.queue_draw()

    def pause(self):
        if self.playing:
            self.play_or_pause()

    def film_ended(self, player):
        if player is self.player and not self.held:
            self.pause()
            self.seek(0)

    def stop_film(self):
        player, self.player, self.film, self.playing = self.player, None, None, False
        self.time.hide()
        if player:
            player.get_bus().remove_signal_watch()
            player.set_state(Gst.State.NULL)

    # Time

    def follow(self, player):
        """Moves the line along with the video."""
        if player is not self.player:
            return False
        if not self.held and not self.seeking:
            there, now = player.query_position(Gst.Format.TIME)
            if there and self.length:
                self.show_moment(now)
        return self.playing

    def draw_line(self, line, context):
        width, middle = line.get_allocated_width() - 2 * KNOB, line.get_allocated_height() / 2
        context.set_line_width(6)
        context.set_line_cap(cairo.LineCap.ROUND)
        for part, light in ((1, 0.3), (self.part, 1)):
            context.set_source_rgba(1, 1, 1, light)
            context.move_to(KNOB, middle)
            context.line_to(KNOB + width * part, middle)
            context.stroke()
        context.arc(KNOB + width * self.part, middle, KNOB if self.held else KNOB - 3, 0, 2 * math.pi)
        context.fill()

    def show_moment(self, now):
        self.part = min(1, now / self.length)
        self.line.queue_draw()
        self.passed.set_text(clock(now))

    def arrived(self, player):
        """The first frame is there, or the one that was sought."""
        if player is not self.player:
            return
        if not self.length:
            there, length = player.query_duration(Gst.Format.TIME)
            if there and length > 0:
                self.length = length
                self.whole.set_text(clock(length))
        self.seeking = False
        if self.sought is not None:  # the finger has moved on meanwhile
            self.seek(self.sought, False)

    def seek(self, moment, show=True):
        """One at a time: a new one before the last has ended would never show a frame."""
        if not self.player:
            return
        if self.length and show:
            self.show_moment(moment)
        if self.seeking:
            self.sought = moment
            return
        self.sought, self.seeking = None, True
        # Under the finger the nearest key frame will do: the exact one takes up to a second
        how = Gst.SeekFlags.KEY_UNIT | Gst.SeekFlags.SNAP_NEAREST if self.held else Gst.SeekFlags.ACCURATE
        self.player.seek_simple(Gst.Format.TIME, Gst.SeekFlags.FLUSH | how, int(moment))

    def to_moment(self, x):
        if self.length:
            part = (x - KNOB) / max(1, self.line.get_allocated_width() - 2 * KNOB)
            self.finger = max(0, min(1, part)) * max(0, self.length - Gst.SECOND // 20)
            self.seek(self.finger)

    def hold_time(self, down):
        """The video stands still under the finger and goes on afterwards."""
        self.held = down
        if down:
            self.finger = None
        elif self.finger is not None:
            self.seek(self.finger)
        if self.player and self.playing:
            self.player.set_state(Gst.State.PAUSED if down else Gst.State.PLAYING)
        self.area.queue_draw()
