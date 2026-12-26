# Быстрый поворот экрана

`iio-sensor-proxy` 3.5 читает акселерометр раз в 0,7 с, и экран поворачивается с такой же задержкой. Интервал зашит в код, поэтому службу надо собрать заново.

```bash
sudo apt build-dep iio-sensor-proxy     # нужны источники deb-src
apt source iio-sensor-proxy && cd iio-sensor-proxy-3.5
sed -i 's/g_timeout_add (700,/g_timeout_add (150,/' src/drv-iio-buffer-accel.c src/drv-iio-poll-accel.c
meson setup b --prefix=/usr --buildtype=release && ninja -C b src/iio-sensor-proxy
sudo install -Dsm755 b/src/iio-sensor-proxy /usr/local/libexec/latte-iio-sensor-proxy
sudo install -Dm644 os/iio/10-latte.conf /etc/systemd/system/iio-sensor-proxy.service.d/10-latte.conf
sudo systemctl daemon-reload && sudo systemctl restart iio-sensor-proxy
```

После перезапуска службы Phosh теряет датчик. Включите и выключите блокировку поворота в шторке или перезапустите Phosh.
Вернуть штатную службу: удалите `10-latte.conf`, затем `daemon-reload` и `restart`.
