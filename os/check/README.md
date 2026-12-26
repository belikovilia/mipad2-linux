# Проверка планшета

Проверка железа, как в сервисном меню телефона: экран, тачскрин, кнопки, динамики и наушники, микрофон, камеры, датчики, подсветка, Wi-Fi, Bluetooth, батарея, память, USB. Результаты лежат в `~/.local/state/latte-check.json`.

```bash
sudo install -m755 os/check/latte-check /usr/local/bin/latte-check
sudo install -m644 os/check/cc.latte.Check.desktop /usr/local/share/applications/
```

Нужны `gstreamer1.0-plugins-good`, `bluez`, `network-manager`, `pulseaudio-utils`. Тест камер использует `latte_camera.py` из [`../camera/`](../camera/README.md). Для теста кнопок пользователю нужен доступ к `/dev/input/event*`.

`latte-check --auto` печатает в терминал то, что проверяется без человека: Wi-Fi, Bluetooth, батарею и память. Яркость меняется через `systemd-logind`, права root не нужны.

# Лишние значки в Phosh

`hide-xfce-apps` убирает из списка приложений Phosh программы Xfce и дубли. Пакеты остаются, в Xfce значки видны. Чтобы вернуть значок, удалите одноимённый файл из `/usr/local/share/applications`.

```bash
sudo sh os/check/hide-xfce-apps
```
