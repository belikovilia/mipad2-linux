# Приложения Android (Waydroid)

Android 13 (LineageOS 20, образ без Google) запускается в контейнере рядом с Phosh. Значок называется «Android», установленные приложения появляются в общем меню. APK ставится открытием файла или командой `waydroid app install файл.apk`.

- **Нужно ядро `7.2.0-latte2`**, параметры в [`kernel/android.config`](../../kernel/android.config). На `latte1` Android выключается сразу после старта: образ запускает 32-битные службы, а `CONFIG_IA32_EMULATION` там выключен.
- На 2 ГБ памяти Android занимает примерно 500–600 МБ и часть подкачки, запуск длится около минуты. Включён режим малой памяти, автозапуска нет.
- `latte-android-idle` останавливает Android через минуту после закрытия последнего его окна.
- Сеть идёт через nftables: `latte-waydroid.conf` правит строку в сценарии Waydroid при каждом запуске, поэтому обновление пакета её не ломает.
- Приложения только для ARM не запустятся: переводчика команд в образе нет.

```bash
sudo curl -fsSL https://repo.waydro.id/waydroid.gpg -o /usr/share/keyrings/waydroid.gpg
echo "deb [signed-by=/usr/share/keyrings/waydroid.gpg] https://repo.waydro.id/ noble main" | sudo tee /etc/apt/sources.list.d/waydroid.list
sudo apt update && sudo apt install --no-install-recommends waydroid dnsmasq-base
sudo systemctl disable --now lxc lxc-net waydroid-container
sudo install -Dm644 os/android/latte-waydroid.conf /etc/systemd/system/waydroid-container.service.d/latte-waydroid.conf
sudo install -Dm644 os/android/waydroid.desktop /usr/local/share/applications/Waydroid.desktop
sudo install -m755 os/android/latte-android-idle /usr/local/bin/
sudo install -m644 os/android/latte-android-idle.service /etc/systemd/user/
sudo systemctl daemon-reload && systemctl --user daemon-reload && systemctl --user enable --now latte-android-idle
sudo waydroid init -s VANILLA    # около 1 ГБ
# в раздел [properties] файла /var/lib/waydroid/waydroid.cfg: ro.config.low_ram = true
sudo systemctl start waydroid-container && sudo waydroid upgrade -o
# при запущенном Android: русский язык
sudo waydroid shell -- setprop persist.sys.locale ru-RU
```

Источники: [Waydroid](https://docs.waydro.id/), образы — [ota.waydro.id](https://ota.waydro.id/).
