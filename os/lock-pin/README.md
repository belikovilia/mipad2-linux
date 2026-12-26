# Код блокировки

Экран блокировки Phosh показывает цифровую клавиатуру, а принимает пароль учётной записи. `latte-pin` добавляет к нему отдельный цифровой код. Пароль на экране блокировки тоже продолжает работать; `sudo` и SSH код не принимают.

```bash
sudo install -m755 os/lock-pin/latte-pin /usr/local/bin/
sudo install -m644 os/lock-pin/cc.latte.Pin.desktop /usr/local/share/applications/
sudo install -m644 os/lock-pin/phosh.pam /etc/pam.d/phosh
```

Код задаётся в приложении «Код блокировки». В `~/.config/latte-pin.json` лежит только его хеш с солью. Удалить код можно там же. Чтобы убрать всё, удалите `/etc/pam.d/phosh`.

Буквенный пароль на экране блокировки вводится после нажатия на значок клавиатуры слева от нуля.
