# Prism Desktop

Кнопки Home Assistant, проект [lasselian/prism-desktop](https://github.com/lasselian/prism-desktop). Проверена версия 1.9.2.

AppImage распаковывается через `--appimage-extract` в `/opt/prism-desktop`. Скрипт запуска включает собственное зашифрованное хранилище токена: иначе программа ждёт, пока вы придумаете пароль для связки ключей. Это слабее системной связки, токен доступен программам того же пользователя.

В `~/.config/PrismDesktop/config.json` полезны `"language": "ru"`, `"pin_window": true`, `"border_effect": "None"`. Занимает около 175 МБ памяти.

```bash
sudo install -m755 os/prism/latte-prism /usr/local/bin/latte-prism
sudo install -m644 os/prism/prism-desktop.desktop /usr/local/share/applications/
sudo rm -f /usr/local/share/applications/cc.latte.Prism.desktop   # прежний ярлык
```

`latte-prism` нужен из-за Phosh: закрытие только прячет окно Prism в системный трей, которого там нет, а каждый новый запуск создаёт ещё одну копию. Скрипт возвращает окно уже запущенной копии сигналом `SIGUSR1`. Нужны `xwininfo` и `xprop` из пакета `x11-utils`. Имя ярлыка совпадает с классом окна, чтобы Phosh связал их. Запуск с нуля занимает около 5 секунд.
