# Скриншоты

- **Громкость вниз + питание** одновременно. Громкость при этом не меняется, экран не гаснет.
- **Три пальца сверху вниз.** Начинать надо ниже верхней панели, иначе откроется шторка.

После снимка экран вспыхивает, звучит затвор и появляется уведомление. По нажатию на него снимок открывается в «Просмотре» ([`os/camera`](../camera/README.md)). Приложение «Скриншоты» включает и выключает каждый способ, вспышку, уведомление, выбирает формат и папку, снимает через 3 секунды.

Снимает сам Phosh (`org.gnome.Shell.Screenshot`). `latte-keys` держит кнопки громкости у себя и передаёт их через виртуальную клавиатуру: «громкость вниз» ждёт питания до 0,2 с. Если служба остановится, ядро вернёт кнопки системе. Жест и кнопку питания читает `latte-screen` ([`os/screen`](../screen)).

```bash
sudo install -m755 os/shots/latte-keys os/shots/latte-shot os/shots/latte-shot-settings os/screen/latte-screen /usr/local/bin/
sudo install -Dm644 os/shots/latte_shots.py /usr/local/lib/latte/latte_shots.py
sudo install -m644 os/shots/cc.latte.shots.gschema.xml /usr/share/glib-2.0/schemas/ && sudo glib-compile-schemas /usr/share/glib-2.0/schemas
sudo install -m644 os/shots/cc.latte.Shots.desktop /usr/local/share/applications/
sudo install -m644 os/screen/91-latte-screen.rules /etc/udev/rules.d/ && sudo udevadm control --reload
sudo install -m644 os/shots/latte-keys.service /etc/systemd/system/ && sudo systemctl enable --now latte-keys
systemctl --user restart latte-screen
```
