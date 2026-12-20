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
    pavucontrol alsa-utils \
    iio-sensor-proxy \
    libva-intel-driver vainfo \
    curl git efibootmgr zram-tools

echo "==> Installing capacitive bezel buttons hwdb (Menu / Home / Back)..."
sudo install -Dm644 "$REPO_ROOT/firmware/udev/60-keyboard.hwdb" /etc/udev/hwdb.d/60-keyboard.hwdb
sudo systemd-hwdb update
sudo udevadm trigger

echo "==> Configuring Intel ANV video decode/encode environment & ALSA rt5659 module..."
if ! grep -q '^ANV_DEBUG=' /etc/environment 2>/dev/null; then
    echo 'ANV_DEBUG=video-decode,video-encode' | sudo tee -a /etc/environment >/dev/null
fi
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
sudo install -Dm755 "$REPO_ROOT/os/power/monitor.py" /usr/local/bin/latte-battery
sudo install -Dm755 "$REPO_ROOT/os/power/widget.py" /usr/local/bin/latte-power
sudo install -Dm755 "$REPO_ROOT/os/usb-gadget/latte-usb" /usr/local/sbin/latte-usb

sudo install -Dm644 "$REPO_ROOT/os/power/latte-battery.service" /etc/systemd/system/latte-battery.service
sudo install -Dm644 "$REPO_ROOT/os/usb-gadget/latte-usb.service" /etc/systemd/system/latte-usb.service
sudo systemctl daemon-reload
sudo systemctl enable --now iio-sensor-proxy latte-battery

echo "==> Installing desktop shortcuts..."
for dest in /usr/share/applications "$TARGET_HOME/Desktop"; do
    sudo mkdir -p "$dest"
    sudo install -Dm755 "$REPO_ROOT/os/desktop/latte-rotate.desktop" "$dest/latte-rotate.desktop"
    sudo install -Dm755 "$REPO_ROOT/os/desktop/latte-bios.desktop" "$dest/latte-bios.desktop"
done
sudo chown -R "${TARGET_USER}:${TARGET_USER}" "$TARGET_HOME/Desktop"

echo "==> Done. Reboot or run 'latte-panel' to apply orientation & touch sync."
