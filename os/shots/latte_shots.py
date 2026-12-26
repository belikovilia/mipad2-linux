"""What the parts of the screenshot feature share."""
import os
import time

from gi.repository import GLib

SHELL = ("org.gnome.Shell.Screenshot", "/org/gnome/Shell/Screenshot", "org.gnome.Shell.Screenshot")
NOTIFY = ("org.freedesktop.Notifications", "/org/freedesktop/Notifications", "org.freedesktop.Notifications")
# "id path" of every notification, so that a tap on it finds its file
SHOWN = os.path.join(GLib.get_user_runtime_dir(), "latte-shots")


def fresh():
    return os.path.join(GLib.get_user_runtime_dir(), f"latte-shot-{time.time_ns()}.png")


def folder(settings):
    pictures = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES) or GLib.get_home_dir()
    return settings.get_string("folder") or os.path.join(pictures, "Снимки экрана")


def capture(bus, settings, done):
    """The shell takes the picture and flashes. done(path or None)"""
    def ready(bus, result):
        try:
            taken, path = bus.call_finish(result).unpack()
        except GLib.Error as error:
            print("screenshot:", error.message, flush=True)
            taken = False
        done(path if taken else None)

    bus.call(*SHELL, "Screenshot", GLib.Variant("(bbs)", (False, settings.get_boolean("flash"), fresh())),
             None, 0, 15000, None, ready)


def path_of(number):
    try:
        lines = open(SHOWN).read().splitlines()
    except FileNotFoundError:
        return None
    return next((line.split(" ", 1)[1] for line in reversed(lines) if line.split(" ", 1)[0] == str(number)), None)
