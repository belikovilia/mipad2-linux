# Mi Pad 2 как проводной второй монитор (Kubuntu / KDE Plasma Wayland)

Передача картинки идёт по сети поверх USB Ethernet (`latte-usb`), без видеовхода. Планшет выступает VNC-клиентом (`xtigervncviewer`).

## На планшете
Переключите USB-контроллер в режим Ethernet-гаджета (`10.77.42.2/30`):
```bash
sudo latte-usb-mode gadget
```
*(Чтобы вернуть режим USB-хоста для клавиатур/флешек: `sudo latte-usb-mode host`.)*

## На ПК (Kubuntu / KDE Wayland)
1. Установите `krfb`: `sudo apt install krfb`.
2. Подключите планшет напрямую кабелем передачи данных (без OTG-хаба). Найдите интерфейс с MAC `02:77:42:00:00:01` через `ip -br link`.
3. Настройте статический адрес `10.77.42.1/30` без шлюза и DNS:
   ```bash
   nmcli connection add type ethernet ifname ИНТЕРФЕЙС con-name MiPad2 \
     802-3-ethernet.mac-address 02:77:42:00:00:01 \
     ipv4.method manual ipv4.addresses 10.77.42.1/30 ipv4.never-default yes ipv6.method disabled
   nmcli connection up MiPad2
   ping -c 3 10.77.42.2
   ```
4. Ограничьте фаерволом порт TCP `5901` только для `10.77.42.2` на этом интерфейсе.
5. Запустите виртуальный монитор с одноразовым паролем:
   ```bash
   password=$(openssl rand -hex 4)
   printf '%s\n' "$password"
   krfb-virtualmonitor --name MiPad2 --resolution 1440x1080 --port 5901 --password "$password"
   unset password
   ```
6. На планшете подключитесь к `10.77.42.1::5901`:
   ```bash
   xtigervncviewer -FullScreen -Shared 10.77.42.1::5901
   ```
