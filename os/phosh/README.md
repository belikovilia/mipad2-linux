# Phosh вместо Xfce

На `7.2.0-latte1` Phosh запускается, верхняя шторка открывается, яркость, громкость и заряд в ней есть. Xfce остаётся запасным вариантом.

| Файл | Куда |
|---|---|
| `phoc.ini` | `/etc/phosh/phoc.ini` |
| `latte-oom.conf` | `/etc/systemd/user/sm.puri.Phosh.service.d/latte-oom.conf` |
| `95-phosh.conf` | `/etc/lightdm/lightdm.conf.d/95-phosh.conf` |
| `10-xfce-only.conf` | `~/.config/systemd/user/latte-onboard.service.d/` и `latte-rotate.service.d/` |

Чтобы вернуться в Xfce, удалите `/etc/lightdm/lightdm.conf.d/95-phosh.conf` и перезагрузитесь.

Для проверки звука в «Настройках» нужен модуль PulseAudio: `sudo apt install libcanberra-pulse`. Без него она молчит.

В Phosh не нужен Bluetooth-трей: добавьте `NotShowIn=Phosh;` в `/etc/xdg/autostart/blueman.desktop`.

## Кнопка закрытия окна
У окон Phosh по умолчанию нет крестика, и окна вроде «О программе» закрыть нечем. Вернуть его:
```bash
gsettings set org.gnome.desktop.wm.preferences button-layout 'appmenu:close'
```
Phosh сбрасывает эту настройку при каждом запуске; плагин `latte-windows` ниже возвращает крестик сам. Кнопки «свернуть» нет: phoc сворачивать окна не умеет. Её заменяет сенсорная кнопка «Домой» под экраном.

## Окна, которые можно двигать
Плагин [`latte-windows`](shade/latte-windows.c) добавляет в шторку плитку «Окна». Включена: приложения открываются окнами, их можно тянуть за заголовок и менять размер. Выключена: всё снова на весь экран. Приложение, развёрнутое раньше, станет окном, когда вы потянете его за заголовок. После перезапуска Phosh режим выключен. Сборка и установка такие же, как у `latte-shade`:
```bash
gcc -shared -fPIC -O2 $(pkg-config --cflags gtk+-3.0) os/phosh/shade/latte-windows.c -o libphosh-plugin-latte-windows.so $(pkg-config --libs gtk+-3.0)
sudo install -m644 libphosh-plugin-latte-windows.so /usr/lib/x86_64-linux-gnu/phosh/plugins/
gsettings set sm.puri.phosh.plugins quick-settings "['latte-shade', 'latte-windows']"
```

## Автояркость и показания в шторке
Плагин [`latte-shade`](shade/latte-shade.c) добавляет в шторку плитку «Автояркость» и строку под ползунком яркости: слева освещённость с датчика в люксах, справа яркость в процентах и сколько берёт подсветка. Мощность не измеряется на ходу, а считается по таблице [`latte-backlight-power`](shade/latte-backlight-power): она снята датчиком тока батареи, полная яркость — около 0,9 Вт. Пока шторка закрыта, плагин ничего не читает.

```bash
sudo apt install gcc pkg-config libgtk-3-dev
gcc -shared -fPIC -O2 $(pkg-config --cflags gtk+-3.0) os/phosh/shade/latte-shade.c -o libphosh-plugin-latte-shade.so $(pkg-config --libs gtk+-3.0)
sudo install -m644 libphosh-plugin-latte-shade.so /usr/lib/x86_64-linux-gnu/phosh/plugins/
sudo install -m644 os/phosh/shade/latte-backlight-power /etc/latte-backlight-power
gsettings set sm.puri.phosh.plugins quick-settings "['latte-shade']"
```
Phosh ищет плагины при запуске, поэтому после установки выйдите из сеанса и войдите снова. Проверено на Phosh 0.38. Убрать: `gsettings reset sm.puri.phosh.plugins quick-settings`.

## Гашение экрана
После выключения панели она в 20–40 % случаев не включалась: конвейер DSI вставал на четвёртом кадре, и помогала только перезагрузка. Причина не найдена. [`latte-display.patch`](../../kernel/patches/latte-display.patch) запрещает выключать панель, а [`latte-screen`](../screen/latte-screen) гасит подсветку:
- кнопка питания гасит и включает экран;
- подсветка сенсорных кнопок под экраном горит и гаснет вместе с ним;
- касание тёмного экрана только будит его, приложение этого касания не видит;
- время до гашения: `gsettings set org.gnome.desktop.session idle-delay 300`, 0 отключает.

Чтобы кнопку не обрабатывал ещё и GNOME:
```bash
gsettings set org.gnome.settings-daemon.plugins.power power-button-action nothing
```
Расход с погашенной подсветкой выше, чем с выключенной панелью. Насколько, не измерено.

## Оформление Ubuntu
```bash
sudo apt install --no-install-recommends yaru-theme-gtk yaru-theme-icon yaru-theme-sound ubuntu-wallpapers
gsettings set org.gnome.desktop.interface gtk-theme Yaru-dark
gsettings set org.gnome.desktop.interface icon-theme Yaru-dark
gsettings set org.gnome.desktop.interface cursor-theme Yaru
gsettings set org.gnome.desktop.interface font-name 'Ubuntu Sans 10'
gsettings set org.gnome.desktop.background picture-uri file:///usr/share/backgrounds/warty-final-ubuntu.png
gsettings set org.gnome.desktop.background picture-uri-dark file:///usr/share/backgrounds/warty-final-ubuntu.png
```

## Русский интерфейс
Минимальный образ Ubuntu вырезает все переводы при установке пакетов. Скопируйте `zz-keep-ru` в `/etc/dpkg/dpkg.cfg.d/zz-keep-ru`; у пакетов, поставленных раньше, перевод вернётся после `sudo apt install --reinstall <пакет>`.

В Mobile Settings 0.38 русского перевода нет. [`ru.po`](../mobile-settings/ru.po) — перевод из свежей версии проекта (Vladimir Vaskov, Artur So), подогнанный под 0.38:
```bash
sudo apt install gettext
msgfmt os/mobile-settings/ru.po -o phosh-mobile-settings.mo
sudo install -m644 phosh-mobile-settings.mo /usr/share/locale/ru/LC_MESSAGES/
```
Обновление пакета файл не удаляет.

Русских названий городов для «Погоды» в Ubuntu тоже нет, они берутся из исходников libgweather:
```bash
curl -fLo ru.po https://gitlab.gnome.org/GNOME/libgweather/-/raw/4.4.2/po-locations/ru.po
msgfmt ru.po -o libgweather-4.0-locations.mo
sudo install -m644 libgweather-4.0-locations.mo /usr/share/locale/ru/LC_MESSAGES/
```

## Звук через Bluetooth и видео
```bash
sudo apt install pulseaudio-module-bluetooth gstreamer1.0-libav gstreamer1.0-plugins-bad gstreamer1.0-gl
```
