#!/usr/bin/env bash
set -euo pipefail

# Configure Ubuntu/Xubuntu 24.04 on Xiaomi Mi Pad 2 (latte) as a usable tablet desktop.
# Run on the tablet as a sudo-capable user (or root).

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
TARGET_USER="${SUDO_USER:-${USER}}"
TARGET_HOME="$(eval echo "~${TARGET_USER}")"

echo "==> Installing Xfce tablet utilities, editors, rotation, and VA-API video decode..."
sudo apt-get update
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    mousepad nano ristretto engrampa unzip \
    xfce4-screenshooter xfce4-taskmanager \
    xfce4-genmon-plugin python3-dbus python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-webkit2-4.1 \
    pavucontrol alsa-utils \
    iio-sensor-proxy \
    i965-va-driver vainfo \
    at-spi2-core gir1.2-atspi-2.0 libatk-adaptor onboard onboard-data \
    thermald curl git efibootmgr zram-tools gir1.2-gtk-vnc-2.0

echo "==> Installing capacitive bezel buttons hwdb (Menu / Home / Back)..."
sudo install -Dm644 "$REPO_ROOT/firmware/udev/60-keyboard.hwdb" /etc/udev/hwdb.d/60-keyboard.hwdb
sudo systemd-hwdb update
sudo udevadm trigger --subsystem-match=input

echo "==> Configuring SensorProxy polkit rule..."
sudo mkdir -p /etc/polkit-1/rules.d
sudo tee /etc/polkit-1/rules.d/50-latte-sensor.rules >/dev/null <<'EOF'
polkit.addRule(function(action, subject) {
    if (action.id == "net.hadess.SensorProxy.claim-sensor" &&
        (subject.user == "tablet" || subject.isInGroup("video"))) {
        return polkit.Result.YES;
    }
});
EOF
sudo systemctl restart polkit || true

echo "==> Configuring Intel ANV video decode/encode, accessibility, and ALSA rt5659..."
if ! grep -q '^ANV_DEBUG=' /etc/environment 2>/dev/null; then
    echo 'ANV_DEBUG=video-decode,video-encode' | sudo tee -a /etc/environment >/dev/null
fi
if ! grep -q '^GTK_MODULES=' /etc/environment 2>/dev/null; then
    printf 'GTK_MODULES=gail:atk-bridge\nQT_ACCESSIBILITY=1\nQT_LINUX_ACCESSIBILITY_ALWAYS_ON=1\n' | sudo tee -a /etc/environment >/dev/null
fi
sudo install -Dm644 "$REPO_ROOT/os/latte-rt5659.conf" /etc/modprobe.d/latte-rt5659.conf
sudo mkdir -p /etc/modules-load.d
echo 'snd_soc_rt5659' | sudo tee /etc/modules-load.d/xiaomi-latte.conf >/dev/null

echo "==> Installing ALSA UCM2 profiles for RT5659 + dual TFA9890..."
sudo mkdir -p /usr/share/alsa/ucm2
sudo cp -a "$REPO_ROOT/firmware/alsa-ucm2/." /usr/share/alsa/ucm2/

echo "==> Installing latte-* helpers..."
sudo install -Dm755 "$REPO_ROOT/os/bin/latte-panel" /usr/local/bin/latte-panel
sudo install -Dm755 "$REPO_ROOT/os/bin/latte-rotate" /usr/local/bin/latte-rotate
sudo install -Dm755 "$REPO_ROOT/os/bin/latte-light" /usr/local/bin/latte-light
sudo install -Dm755 "$REPO_ROOT/os/bin/latte-touch" /usr/local/bin/latte-touch
sudo install -Dm755 "$REPO_ROOT/os/bin/latte-usb-mode" /usr/local/bin/latte-usb-mode
sudo install -Dm755 "$REPO_ROOT/os/bin/latte-home" /usr/local/bin/latte-home
sudo install -Dm644 "$REPO_ROOT/os/desktop/cc.belikov.home.Latte.desktop" /usr/share/applications/cc.belikov.home.Latte.desktop
sudo install -Dm644 "$REPO_ROOT/os/bin/latte-sidebar.js" /usr/local/bin/latte-sidebar.js
sudo install -Dm755 "$REPO_ROOT/os/bin/latte-keyboard" /usr/local/bin/latte-keyboard
sudo install -Dm755 "$REPO_ROOT/os/bin/latte-panel-keys" /usr/local/bin/latte-panel-keys
sudo install -Dm755 "$REPO_ROOT/os/power/monitor.py" /usr/local/bin/latte-battery
sudo install -Dm755 "$REPO_ROOT/os/power/widget.py" /usr/local/bin/latte-power
sudo install -Dm755 "$REPO_ROOT/os/usb-gadget/latte-usb" /usr/local/sbin/latte-usb
sudo install -Dm644 "$REPO_ROOT/os/power/90-latte-watchdog.conf" /etc/systemd/system.conf.d/90-latte-watchdog.conf
sudo install -Dm644 "$REPO_ROOT/os/power/90-latte-nosleep.conf" /etc/systemd/sleep.conf.d/90-latte-nosleep.conf
sudo install -Dm644 "$REPO_ROOT/os/power/upower/sysusers-latte-upower.conf" /etc/sysusers.d/latte-upower.conf
sudo install -Dm644 "$REPO_ROOT/os/power/upower/dbus-latte-upower.conf" /etc/dbus-1/system.d/latte-upower.conf
sudo install -Dm644 "$REPO_ROOT/os/power/upower/latte-user.conf" /etc/systemd/system/upower.service.d/latte-user.conf
sudo systemd-sysusers /etc/sysusers.d/latte-upower.conf

sudo install -Dm644 "$REPO_ROOT/os/power/latte-battery.service" /etc/systemd/system/latte-battery.service
sudo install -Dm644 "$REPO_ROOT/os/usb-gadget/latte-usb.service" /etc/systemd/system/latte-usb.service
sudo install -Dm755 "$REPO_ROOT/os/bin/latte-display" /usr/local/bin/latte-display
sudo install -Dm644 "$REPO_ROOT/os/desktop/latte-display.desktop" /usr/share/applications/latte-display.desktop
sudo install -Dm644 "$REPO_ROOT/os/usb-gadget/latte-usb-net.service" /etc/systemd/system/latte-usb-net.service

# Needs the kernel with latte-display.patch: blanks with the backlight, the panel stays on
sudo install -Dm755 "$REPO_ROOT/os/screen/latte-screen" /usr/local/bin/latte-screen
sudo install -Dm644 "$REPO_ROOT/os/screen/latte-screen.service" /etc/systemd/user/latte-screen.service
sudo install -Dm644 "$REPO_ROOT/os/screen/91-latte-screen.rules" /etc/udev/rules.d/91-latte-screen.rules
sudo systemctl --global enable latte-screen.service
sudo udevadm control --reload

sudo systemctl daemon-reload
sudo systemctl enable --now iio-sensor-proxy latte-battery latte-usb-net thermald

echo "==> Configuring Onboard screen keyboard (panel controls + RU/EN)..."
ONBOARD_LAYOUT_DIR="$TARGET_HOME/.local/share/onboard/layouts"
mkdir -p "$ONBOARD_LAYOUT_DIR"
cp /usr/share/onboard/layouts/Small-*.svg "$ONBOARD_LAYOUT_DIR/"
python3 - "$ONBOARD_LAYOUT_DIR/Latte.onboard" <<'PY'
import sys
from pathlib import Path
src = Path("/usr/share/onboard/layouts/Small.onboard").read_text()
old = '<key group="bottomrow" id="LWIN"/>'
new = '<key group="bottomrow" id="latte-language" svg_id="LWIN" keysym="0xfe08" label="RU/EN" tooltip="Смена языка (RU/EN)"/>'
assert old in src
assert 'id="BKSP"/>' in src
src = src.replace('id="BKSP"/>', 'id="BKSP" action="delayed-stroke"/>')
Path(sys.argv[1]).write_text(src.replace(old, new, 1))
PY

mkdir -p "$TARGET_HOME/.config/systemd/user"
cat > "$TARGET_HOME/.config/systemd/user/latte-rotate.service" <<'EOF'
[Unit]
Description=Mi Pad 2 auto-rotation and touch sync
After=graphical-session.target

[Service]
Environment=DISPLAY=:0
Environment=XAUTHORITY=%h/.Xauthority
ExecStart=/usr/local/bin/latte-rotate daemon
Restart=on-failure
RestartSec=3

[Install]
WantedBy=default.target
EOF
cat > "$TARGET_HOME/.config/systemd/user/latte-onboard.service" <<'EOF'
[Unit]
Description=Onboard on-screen keyboard
After=graphical-session.target
StartLimitIntervalSec=60
StartLimitBurst=4

[Service]
Environment=DISPLAY=:0
Environment=XAUTHORITY=%h/.Xauthority
Environment=GTK_MODULES=gail:atk-bridge
Environment=GDK_CORE_DEVICE_EVENTS=1
Environment=QT_ACCESSIBILITY=1
Environment=QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1
ExecStart=/usr/bin/onboard
Restart=on-failure
RestartSec=3

[Install]
WantedBy=default.target
EOF
chown -R "${TARGET_USER}:${TARGET_USER}" "$TARGET_HOME/.local" "$TARGET_HOME/.config"

echo "==> Installing desktop shortcuts..."
for dest in /usr/share/applications "$TARGET_HOME/Desktop"; do
    sudo mkdir -p "$dest"
    sudo install -Dm755 "$REPO_ROOT/os/desktop/latte-rotate.desktop" "$dest/latte-rotate.desktop"
    sudo install -Dm755 "$REPO_ROOT/os/desktop/latte-bios.desktop" "$dest/latte-bios.desktop"
done
sudo chown -R "${TARGET_USER}:${TARGET_USER}" "$TARGET_HOME/Desktop"

if [ -n "${DISPLAY:-}" ] && [ "$(id -un)" = "$TARGET_USER" ]; then
    /usr/local/bin/latte-rotate sync || true
    xdg-mime default org.xfce.mousepad.desktop text/plain 2>/dev/null || true
    gsettings set org.gnome.desktop.interface toolkit-accessibility true 2>/dev/null || true
    gsettings set org.onboard layout "$ONBOARD_LAYOUT_DIR/Latte.onboard" 2>/dev/null || true
    gsettings set org.onboard theme "Nightshade" 2>/dev/null || true
    gsettings set org.onboard start-minimized true 2>/dev/null || true
    /usr/local/bin/latte-panel-keys
    gsettings set org.onboard show-status-icon false
    gsettings set org.onboard.auto-show hide-on-key-press false 2>/dev/null || true
    gsettings set org.onboard.auto-show keyboard-device-detection-enabled true 2>/dev/null || true
    gsettings set org.onboard.auto-show tablet-mode-detection-enabled false 2>/dev/null || true
    gsettings set org.onboard.auto-show reposition-method-floating "prevent-occlusion" 2>/dev/null || true
    /usr/local/bin/latte-keyboard setup
    gsettings set org.onboard.window force-to-top true 2>/dev/null || true
    gsettings set org.onboard.window.landscape width 1760 2>/dev/null || true
    gsettings set org.onboard.window.landscape height 540 2>/dev/null || true
    gsettings set org.onboard.window.landscape x 144 2>/dev/null || true
    gsettings set org.onboard.window.landscape y 960 2>/dev/null || true
    gsettings set org.onboard.window.portrait width 1440 2>/dev/null || true
    gsettings set org.onboard.window.portrait height 540 2>/dev/null || true
    gsettings set org.onboard.window.portrait x 48 2>/dev/null || true
    gsettings set org.onboard.window.portrait y 1460 2>/dev/null || true
    gsettings set org.onboard.keyboard touch-feedback-enabled false
    gsettings set org.onboard.keyboard show-click-buttons true
    gsettings set org.onboard.keyboard key-synth XTest
    gsettings set org.onboard.keyboard show-secondary-labels true 2>/dev/null || true
    gsettings set org.onboard.keyboard touch-input "single" 2>/dev/null || true
    gsettings set org.onboard.keyboard input-event-source GTK
    gsettings set org.onboard.keyboard default-key-action "delayed-stroke"
    systemctl --user daemon-reload
    systemctl --user enable --now latte-rotate.service latte-onboard.service
    xfce4-panel -r
else
    echo "Run setup as $TARGET_USER inside Xfce to apply keyboard settings and enable user services."
fi

echo "==> Done. Reboot or run 'latte-panel' to apply orientation & touch sync."
