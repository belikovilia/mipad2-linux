# Phosh вместо Xfce

На `7.2.0-latte1` Phosh запускается, верхняя шторка открывается, яркость, громкость и заряд в ней есть. Xfce остаётся запасным вариантом.

| Файл | Куда |
|---|---|
| `phoc.ini` | `/etc/phosh/phoc.ini` |
| `95-phosh.conf` | `/etc/lightdm/lightdm.conf.d/95-phosh.conf` |
| `10-xfce-only.conf` | `~/.config/systemd/user/latte-onboard.service.d/10-xfce-only.conf` |

Чтобы вернуться в Xfce, удалите `/etc/lightdm/lightdm.conf.d/95-phosh.conf` и перезагрузитесь.

В Phosh не нужен Bluetooth-трей: добавьте `NotShowIn=Phosh;` в `/etc/xdg/autostart/blueman.desktop`.

## Гашение экрана
После выключения панели она в 20–40 % случаев не включалась: конвейер DSI вставал на четвёртом кадре, и помогала только перезагрузка. Причина не найдена. [`latte-display.patch`](../../kernel/patches/latte-display.patch) запрещает выключать панель, а [`latte-screen`](../screen/latte-screen) гасит подсветку:
- кнопка питания гасит и включает экран;
- касание тёмного экрана только будит его, приложение этого касания не видит;
- время до гашения: `gsettings set org.gnome.desktop.session idle-delay 300`, 0 отключает.

Чтобы кнопку не обрабатывал ещё и GNOME:
```bash
gsettings set org.gnome.settings-daemon.plugins.power power-button-action nothing
```
Расход с погашенной подсветкой выше, чем с выключенной панелью. Насколько, не измерено.

## Русский интерфейс
Минимальный образ Ubuntu вырезает все переводы при установке пакетов. Скопируйте `zz-keep-ru` в `/etc/dpkg/dpkg.cfg.d/zz-keep-ru`; у пакетов, поставленных раньше, перевод вернётся после `sudo apt install --reinstall <пакет>`.

## Звук через Bluetooth и видео
```bash
sudo apt install pulseaudio-module-bluetooth gstreamer1.0-libav gstreamer1.0-plugins-bad gstreamer1.0-gl
```
