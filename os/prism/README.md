# Prism Desktop

Кнопки Home Assistant, проект [lasselian/prism-desktop](https://github.com/lasselian/prism-desktop). Проверена версия 1.9.2.

AppImage распаковывается через `--appimage-extract` в `/opt/prism-desktop`. Ярлык включает собственное зашифрованное хранилище токена: иначе программа ждёт, пока вы придумаете пароль для связки ключей. Это слабее системной связки, токен доступен программам того же пользователя.

В `~/.config/PrismDesktop/config.json` полезны `"language": "ru"`, `"pin_window": true`, `"border_effect": "None"`. Занимает около 175 МБ памяти.
