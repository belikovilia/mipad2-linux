# Phosh вместо Xfce

На `7.2.0-latte1` Phosh запускается, верхняя шторка открывается, яркость, громкость и заряд в ней есть. Xfce остаётся запасным вариантом.

| Файл | Куда |
|---|---|
| `phoc.ini` | `/etc/phosh/phoc.ini` |
| `95-phosh.conf` | `/etc/lightdm/lightdm.conf.d/95-phosh.conf` |
| `10-xfce-only.conf` | `~/.config/systemd/user/latte-onboard.service.d/10-xfce-only.conf` |

Чтобы вернуться в Xfce, удалите `/etc/lightdm/lightdm.conf.d/95-phosh.conf` и перезагрузитесь.

В Phosh не нужен Bluetooth-трей: добавьте `NotShowIn=Phosh;` в `/etc/xdg/autostart/blueman.desktop`.

## Русский интерфейс
Минимальный образ Ubuntu вырезает все переводы при установке пакетов. Скопируйте `zz-keep-ru` в `/etc/dpkg/dpkg.cfg.d/zz-keep-ru`; у пакетов, поставленных раньше, перевод вернётся после `sudo apt install --reinstall <пакет>`.

## Звук через Bluetooth и видео
```bash
sudo apt install pulseaudio-module-bluetooth gstreamer1.0-libav gstreamer1.0-plugins-bad gstreamer1.0-gl
```
