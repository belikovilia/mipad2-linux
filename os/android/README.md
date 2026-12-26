# Приложения Android (Waydroid)

Android 13 (LineageOS 20, образ без Google) запускается в контейнере рядом с Phosh. Значок называется «Android», установленные приложения появляются в общем меню. APK ставится открытием файла или командой `waydroid app install файл.apk`.

- **Нужно ядро `7.2.0-latte2`**, параметры в [`kernel/android.config`](../../kernel/android.config). На `latte1` Android выключается сразу после старта: образ запускает 32-битные службы, а `CONFIG_IA32_EMULATION` там выключен.
- На 2 ГБ памяти Android занимает примерно 500–600 МБ и часть подкачки, запуск длится около минуты. Включён режим малой памяти, автозапуска нет.
- `latte-android-windows` открывает каждое окно Android на весь экран и останавливает Android через минуту после закрытия последнего окна.
- `latte-android-prepare` запускается перед каждым стартом контейнера и возвращает то, что стирают обновления Waydroid: сеть через nftables, название устройства, MAC, камеры.
- **Нужен исправленный phoc**, см. [ниже](#исправленный-phoc). С обычным 0.38 камера Android роняет всю оболочку.
- Приложения только для ARM не запустятся: переводчика команд в образе нет.

```bash
sudo curl -fsSL https://repo.waydro.id/waydroid.gpg -o /usr/share/keyrings/waydroid.gpg
echo "deb [signed-by=/usr/share/keyrings/waydroid.gpg] https://repo.waydro.id/ noble main" | sudo tee /etc/apt/sources.list.d/waydroid.list
sudo apt update && sudo apt install --no-install-recommends waydroid dnsmasq-base
sudo systemctl disable --now lxc lxc-net waydroid-container
sudo install -Dm644 os/android/latte-waydroid.conf /etc/systemd/system/waydroid-container.service.d/latte-waydroid.conf
sudo install -Dm644 os/android/waydroid.desktop /usr/local/share/applications/Waydroid.desktop
sudo install -m755 os/android/latte-android-prepare /usr/local/sbin/
sudo apt install gcc libwayland-dev    # окна на весь экран
wayland-scanner client-header os/android/wlr-foreign-toplevel-management-unstable-v1.xml toplevel.h
wayland-scanner private-code os/android/wlr-foreign-toplevel-management-unstable-v1.xml toplevel.c
gcc -O2 -I. os/android/latte-android-windows.c toplevel.c -o latte-android-windows -lwayland-client
sudo install -m755 latte-android-windows /usr/local/bin/
sudo install -m644 os/android/latte-android-windows.service /etc/systemd/user/
sudo systemctl daemon-reload && systemctl --user daemon-reload && systemctl --user enable --now latte-android-windows
sudo waydroid init -s VANILLA    # около 1 ГБ
# в раздел [properties] файла /var/lib/waydroid/waydroid.cfg: ro.config.low_ram = true
sudo systemctl start waydroid-container && sudo waydroid upgrade -o
# при запущенном Android: русский язык
sudo waydroid shell -- setprop persist.sys.locale ru-RU
```

## Камера
Android в Waydroid понимает только USB-камеры с MJPEG, а ISP планшета даёт NV12 через одно устройство на оба сенсора. Между ними стоят две виртуальные камеры `v4l2loopback`: `/dev/video10` — основная, `/dev/video11` — фронтальная. `latte-android-camera` включает сенсор, только когда приложение Android открыло камеру. Экспозиция, цвет и поворот берутся из [`os/camera`](../camera/README.md).

Работают фото и видео 1280×960 и переключение камер. Видео кодирует процессор, поэтому выходит примерно 8 кадров в секунду.

Модуль `v4l2loopback` 0.15.4 с правкой [`v4l2loopback-mjpeg.patch`](v4l2loopback-mjpeg.patch) собирается вместе с ядром и подписывается его ключом: при Secure Boot другой не загрузится. Готовый кладётся в `/lib/modules/7.2.0-latte2/updates/`, затем `sudo depmod`.

```bash
sudo install -m644 os/android/latte-android-camera.conf /etc/modprobe.d/
sudo install -m755 os/android/latte-android-camera /usr/local/bin/
sudo install -m644 os/android/latte-android-camera.service /etc/systemd/user/ && systemctl --user daemon-reload
sudo install -Dm644 os/android/external_camera_config.xml /var/lib/waydroid/overlay/vendor/etc/external_camera_config.xml
sudo apt install gcc-multilib && os/android/build-gbm-wrapper.sh out && sudo mkdir -p /usr/local/lib/latte-android && sudo cp -r out/lib out/lib64 /usr/local/lib/latte-android/
sudo install -m755 os/android/latte-android-patch /usr/local/sbin/
sudo latte-android-patch    # при запущенном Android, потом закрыть его и открыть снова
```

`latte-android-patch` кладёт в overlay копии частей Android и меняет только их, сам образ остаётся прежним:

| Что было | Причина | Правка |
|---|---|---|
| Android падает при открытии камеры | превью идёт в YV12, который драйвер crocus не показывает | YCbCr 4:2:0 |
| Обе камеры «внешние», переключатель не работает | библиотека USB-камер не различает стороны | основная и фронтальная |
| Служба камеры падает на каждом снимке | буфер JPEG выделяется шириной 4096, а открывается одной строкой, и драйвер читает за его концом | прослойка [`latte-gbm-wrapper.c`](latte-gbm-wrapper.c) |
| Нет режима «Видео» | в образе нет подходящих настроек записи | свой `media_profiles_V1_0.xml` |

После обновления образа удалите `/var/lib/waydroid/overlay/vendor/lib`, `lib64` и `etc/media_profiles_V1_0.xml`, запустите Android и повторите `latte-android-patch`. Если библиотека изменилась, сценарий скажет об этом и ничего не тронет.

## Название устройства и MAC
Приложение «Android: устройство» меняет производителя, модель и MAC-адрес, которые видят приложения Android. По умолчанию это Xiaomi Mi Pad 2. Выбор хранится в `/etc/latte/android.json` и действует после перезапуска Android.

MAC относится к внутренней сети Android: роутер видит адрес самого планшета. Проверку Google (Play Integrity) это не проходит: в образе нет служб Google, а заверить устройство может только Google.

```bash
sudo install -m755 os/android/latte-android-identity /usr/local/bin/
sudo install -m644 os/android/cc.latte.AndroidIdentity.desktop /usr/local/share/applications/
sudo install -m644 os/android/cc.latte.android.policy /usr/share/polkit-1/actions/
```

## Исправленный phoc
В phoc 0.38 две ошибки, и обе закрывают весь сеанс: обращение к освобождённой памяти, когда приложение быстро включает и выключает запрет гашения экрана (так делает камера Android), и запрос полного экрана без указания монитора. Правка — [`phoc-android.patch`](../phosh/phoc-android.patch):

```bash
sudo apt install devscripts && sudo apt build-dep phoc && apt source phoc && cd phoc-0.38.0+ds
patch -p1 < ../mipad2-linux/os/phosh/phoc-android.patch
dch --local +latte 'Android windows' && dpkg-buildpackage -b -uc -us
sudo apt install ../phoc_*latte1_amd64.deb    # действует после перезапуска сеанса
```

Источники: [Waydroid](https://docs.waydro.id/), образы — [ota.waydro.id](https://ota.waydro.id/), [minigbm](https://github.com/waydroid/android_external_minigbm), [v4l2loopback](https://github.com/v4l2loopback/v4l2loopback), [phoc](https://gitlab.gnome.org/World/Phosh/phoc).
