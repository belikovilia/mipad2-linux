# Phosh вместо Xfce

На `7.2.0-latte1` Phosh запускается, верхняя шторка открывается, яркость, громкость и заряд в ней есть. Xfce остаётся запасным вариантом.

| Файл | Куда |
|---|---|
| `phoc.ini` | `/etc/phosh/phoc.ini` |
| `95-phosh.conf` | `/etc/lightdm/lightdm.conf.d/95-phosh.conf` |
| `10-xfce-only.conf` | `~/.config/systemd/user/latte-onboard.service.d/10-xfce-only.conf` |

Чтобы вернуться в Xfce, удалите `/etc/lightdm/lightdm.conf.d/95-phosh.conf` и перезагрузитесь.

В Phosh не нужен Bluetooth-трей: добавьте `NotShowIn=Phosh;` в `/etc/xdg/autostart/blueman.desktop`.
