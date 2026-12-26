"""QR codes: finding them in a grey picture and telling what is in them."""
import ctypes
import re
from urllib.parse import urlsplit

QRCODE, ENABLE, X_DENSITY, Y_DENSITY = 64, 0, 0x100, 0x101
GREY = int.from_bytes(b"Y800", "little")


class Scanner:
    """libzbar; `ready` is false when it is not installed."""

    def __init__(self):
        self.ready = False
        try:
            self.lib = lib = ctypes.CDLL("libzbar.so.0")
        except OSError:
            return
        whole, place, text = ctypes.c_int, ctypes.c_void_p, ctypes.c_char_p
        for name, result, takes in (
                ("image_scanner_create", place, []),
                ("image_scanner_set_config", whole, [place, whole, whole, whole]),
                ("scan_image", whole, [place, place]),
                ("image_create", place, []), ("image_destroy", None, [place]),
                ("image_set_format", None, [place, ctypes.c_ulong]),
                ("image_set_size", None, [place, ctypes.c_uint, ctypes.c_uint]),
                ("image_set_data", None, [place, text, ctypes.c_ulong, place]),
                ("image_first_symbol", place, [place]), ("symbol_next", place, [place]),
                ("symbol_get_type", whole, [place]),
                ("symbol_get_data", place, [place]), ("symbol_get_data_length", ctypes.c_uint, [place]),
                ("symbol_get_loc_size", ctypes.c_uint, [place]),
                ("symbol_get_loc_x", whole, [place, ctypes.c_uint]),
                ("symbol_get_loc_y", whole, [place, ctypes.c_uint])):
            function = getattr(lib, "zbar_" + name)
            function.restype, function.argtypes = result, takes
        self.scanner = lib.zbar_image_scanner_create()
        for kind, setting, value in ((0, ENABLE, 0), (QRCODE, ENABLE, 1), (0, X_DENSITY, 2), (0, Y_DENSITY, 2)):
            lib.zbar_image_scanner_set_config(self.scanner, kind, setting, value)
        self.ready = True

    def scan(self, grey, width, height):
        """The largest code as (text, corners), the corners from 0 to 1 each way; None without a code."""
        lib, found = self.lib, []
        image = lib.zbar_image_create()
        try:
            lib.zbar_image_set_format(image, GREY)
            lib.zbar_image_set_size(image, width, height)
            lib.zbar_image_set_data(image, grey, width * height, None)
            lib.zbar_scan_image(self.scanner, image)
            symbol = lib.zbar_image_first_symbol(image)
            while symbol:
                corners = [(lib.zbar_symbol_get_loc_x(symbol, n) / width, lib.zbar_symbol_get_loc_y(symbol, n) / height)
                           for n in range(lib.zbar_symbol_get_loc_size(symbol))]
                if lib.zbar_symbol_get_type(symbol) == QRCODE and len(corners) == 4:
                    data = ctypes.string_at(lib.zbar_symbol_get_data(symbol), lib.zbar_symbol_get_data_length(symbol))
                    across = [x for x, _y in corners]
                    down = [y for _x, y in corners]
                    found.append(((max(across) - min(across)) * (max(down) - min(down)),
                                  data.decode("utf-8", "replace"), corners))
                symbol = lib.zbar_symbol_next(symbol)
        finally:
            lib.zbar_image_destroy(image)
        return max(found)[1:] if found else None


def wifi(text):
    """The fields of WIFI:T:WPA;S:name;P:password;; where \\ keeps a character from having a meaning."""
    fields = {}
    for key, value in re.findall(r"([A-Za-z]+):((?:\\.|[^\\;])*);", text[5:]):
        fields[key.upper()] = re.sub(r"\\(.)", r"\1", value)
    return fields


def explain(text):
    """What it is, what to show, and what can be done: "link" and its address, "wifi" and its fields, or None."""
    text = text.strip()
    low = text.lower()
    if low.startswith("wifi:"):
        fields = wifi(text)
        if fields.get("S"):
            words = f"Сеть: {fields['S']}"
            if fields.get("P"):
                words += f"\nПароль: {fields['P']}"
            return "Wi-Fi", words, ("wifi", fields)
    if low.startswith(("http://", "https://")):
        try:
            host = urlsplit(text).hostname
        except ValueError:
            host = None
        if host:
            return f"Ссылка на {host}", text, ("link", text)
    for start, title in (("mailto:", "Письмо"), ("tel:", "Телефон"), ("geo:", "Место на карте")):
        if low.startswith(start):
            return title, text[len(start):], ("link", text)
    if low.startswith("begin:vcard"):
        return "Контакт", text, None
    return "Текст", text, None
