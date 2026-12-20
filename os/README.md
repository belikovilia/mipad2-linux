# Настройка ОС (Ubuntu / Xubuntu 24.04 X11)

По опыту сообщества 4PDA и `xiaomi-latte-dev`, на Xiaomi Mi Pad 2 стабильно работают **X11-окружения** (Xfce4, MATE), тогда как Wayland-сессии (GNOME/Plasma/Phosh) подвержены сбоям.

## Что настраивает `setup-tablet-os.sh`
1. **Полноценные десктоп-утилиты под 2 ГБ ОЗУ:**
   `mousepad`, `nano`, `ristretto`, `engrampa`, `xfce4-screenshooter`, `xfce4-taskmanager`, `pavucontrol`, `zram-tools`.
2. **Аппаратное декодирование видео:**
   `libva-intel-driver` + `ANV_DEBUG=video-decode,video-encode` в `/etc/environment`.
3. **Автоповорот и синхронизация тачскрина (`latte-rotate` + `iio-sensor-proxy`):**
   При повороте экрана `DSI-1` через `xrandr` автоматически пересчитывает `xinput map-to-output` для сенсора `FTSC0001:00 2808:509C` и поддерживает блокировку ориентации из меню или панели Xfce.
4. **Нижние емкостные кнопки (`60-keyboard.hwdb`):**
   Исправляет `Menu / Home / Back` под экраном.
5. **Звук (`alsa-ucm2` + `snd_soc_rt5659`):**
   Подгружает модули и UCM2-профиль для `RT5659` и двух усилителей `TFA9890`.
6. **Мониторинг питания (`latte-battery` + `latte-power`):**
   Читает `bq25890-charger-0` и `bq27520` в `/run/latte-power.json` и отображает реальную мощность, напряжение, ток, температуру и режим USB.
7. **Домашняя панель (`latte-home`):**
   Облегчённая GTK3/WebKit2-обёртка с привязкой к 1 ядру CPU и защитой от просадки напряжения. URL задаётся через `LATTE_HOME_URL` или `~/.config/latte-home/url` (по умолчанию `http://homeassistant.local:8123`).
8. **Переключатель USB (`latte-usb-mode`):**
   Позволяет переключаться между `host` (клавиатуры/флешки) и `gadget` (USB Ethernet `10.77.42.2/30` для проводного подключения к ПК).
