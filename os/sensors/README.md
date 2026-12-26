# Датчик освещённости для Home Assistant

Приложение «Датчики» со всеми датчиками планшета описано отдельно: [`latte-sensors.md`](latte-sensors.md).

`latte-lux` отдаёт `{"lux": 19.7}` по адресу `http://<IP планшета>:8765/illuminance`. Сервис только читает датчик, доступен из локальной сети, логин и токен Home Assistant на планшете не нужны.

```bash
sudo install -m755 os/sensors/latte-lux /usr/local/bin/latte-lux
sudo install -m644 os/sensors/latte-lux.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now latte-lux
```

**Через интерфейс:** интеграция Scrape, адрес `http://<IP планшета>:8765/`, селектор `#lux`, класс «освещённость», единица `lx`.

**Через YAML:** добавьте [`home-assistant.yaml`](home-assistant.yaml) в `configuration.yaml` и перезапустите его. Закрепите за планшетом адрес в роутере, иначе датчик отвалится при смене IP.
