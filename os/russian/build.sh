#!/bin/sh
# Fill the gaps of the Russian translation. Needs gettext and curl; run as root on the tablet.
set -e
cd "$(dirname "$0")"
to=${1:-/usr/share/locale/ru/LC_MESSAGES}
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
for name in phosh gnome-2048; do   # what the package has stays, our strings are added
	from=$(ls "$to/$name.mo" "/usr/share/locale-langpack/ru/LC_MESSAGES/$name.mo" 2>/dev/null | head -1)
	msgunfmt "$from" -o "$tmp/$name.po"
	msgcat --use-first "$tmp/$name.po" "$name.po" -o "$tmp/all.po"
	msgfmt -c --check-format "$tmp/all.po" -o "$tmp/$name.mo" 2>/dev/null || msgfmt "$tmp/all.po" -o "$tmp/$name.mo"
	install -m644 "$tmp/$name.mo" "$to/$name.mo"
done
# Ubuntu does not ship the texts of the browser engine (menus on a page) for GTK 4
curl -sSfL -o "$tmp/webkit.po" https://raw.githubusercontent.com/WebKit/WebKit/webkitgtk-2.52.6/Source/WebCore/platform/gtk/po/ru.po
msgfmt "$tmp/webkit.po" -o "$tmp/webkit.mo"   # without the doubtful strings
msgunfmt "$tmp/webkit.mo" -o "$tmp/webkit.po"
msgcat --use-first "$tmp/webkit.po" webkit.po -o "$tmp/all.po"
msgfmt "$tmp/all.po" -o "$to/WebKitGTK-6.0.mo"
