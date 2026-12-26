# YouTube

Отдельное приложение: мобильная страница YouTube на весь экран, без браузера вокруг. Куки свои, поэтому вход в аккаунт нужен отдельный.

```bash
sudo apt install gir1.2-webkit-6.0
sudo install -m755 latte-youtube /usr/local/bin/latte-youtube
sudo install -Dm644 cc.latte.YouTube.desktop /usr/local/share/applications/cc.latte.YouTube.desktop
sudo install -Dm644 cc.latte.YouTube.svg /usr/local/share/icons/hicolor/scalable/apps/cc.latte.YouTube.svg
```

- Назад: провести пальцем от левого края или кнопка «Назад».
- Ссылки на другие сайты открываются в браузере.
- Во время видео экран не гаснет.
- Почему мобильная версия и сколько кадров она даёт: [`../browser`](../browser/README.md).
