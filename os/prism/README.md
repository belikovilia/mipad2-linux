# Prism Desktop

Кнопки Home Assistant, проект [lasselian/prism-desktop](https://github.com/lasselian/prism-desktop). Проверена версия 1.9.2.

AppImage распаковывается через `--appimage-extract` в `/opt/prism-desktop`. Скрипт запуска включает собственное зашифрованное хранилище токена: иначе программа ждёт, пока вы придумаете пароль для связки ключей. Это слабее системной связки, токен доступен программам того же пользователя.

В `~/.config/PrismDesktop/config.json` полезны `"language": "ru"`, `"pin_window": true`, `"border_effect": "None"`. Занимает около 175 МБ памяти.

```bash
sudo apt install fonts-droid-fallback   # иначе вместо китайских названий устройств квадратики
sudo install -m755 os/prism/latte-prism os/prism/latte-prism-scale /usr/local/bin/
sudo install -m644 os/prism/PrismDesktop.desktop /usr/local/share/applications/
sudo rm -f /usr/local/share/applications/{cc.latte.Prism,prism-desktop}.desktop   # прежние ярлыки
```

`latte-prism` решает три задачи:

- **Чёткость.** Сам Prism в сеансе Wayland включает XWayland, и Phosh растягивает его картинку вдвое. Скрипт запускает его прямо под Wayland.
- **Размер.** Долгое нажатие на иконку → «Размер окна»: от 80 до 160 %. Крупнее настройки Prism не помещаются на экран, а выпадающие списки открываются в стороне. Значение лежит в `~/.config/latte-prism-scale`.
- **Возврат окна.** Закрытие только прячет окно в системный трей, которого в Phosh нет, а каждый новый запуск создаёт ещё одну копию. Скрипт возвращает окно уже запущенной копии сигналом `SIGUSR1`. Открытое окно Phosh поднимает сам, для этого имя ярлыка совпадает с классом окна.

Запуск с нуля занимает около 5 секунд.
