# Браузер (GNOME Web)

**Android.** Тип устройства планшета — `handset`, и WebKit представляется сайтам как `like Android 4.4`. Строку задаёт настройка:
```bash
gsettings set org.gnome.Epiphany.web:/org/gnome/epiphany/web/ user-agent \
  "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/60.5 Safari/605.1.15"
```

Выбрать другой вариант (Mac, Windows, iPad, iPhone, Android или свою строку) можно в приложении «Вид в интернете»: `latte-web-identity` в `/usr/local/bin`, `cc.latte.WebIdentity.desktop` в `/usr/local/share/applications`. Браузер читает настройку при запуске.

**Память.** Epiphany 46 ради миниатюры снимает всю страницу, а не видимую часть. На длинной статье Википедии это больше 700 МБ, и планшету с 2 ГБ памяти их не хватает. `visible-snapshot.patch` исправляет это:
```bash
sudo apt build-dep epiphany-browser     # нужны источники deb-src
apt source epiphany-browser && cd epiphany-browser-46.5
patch -p1 < ~/mipad2-linux/os/browser/visible-snapshot.patch   # путь к этому репозиторию
DEB_BUILD_OPTIONS=nocheck dpkg-buildpackage -b -uc -us
```
Обновление пакета из Ubuntu вернёт прежнее поведение, пока исправление не примут там.

**Скорость.** Прокрутку тормозят скрипты страниц, а не графика: вчетверо меньший экран и другие режимы отрисовки почти ничего не дают. `latte-filters.json` блокирует рекламные сети и счётчики, в том числе российские, которых нет в штатном списке. Лента Хабра: загрузка 7,9 с вместо 10,9 с, прокрутка 22 кадра/с вместо 16 (по одному замеру).
```bash
sudo install -Dm644 os/browser/latte-filters.json /usr/local/share/latte/latte-filters.json
gsettings set org.gnome.Epiphany content-filters "['https://easylist-downloads.adblockplus.org/easylist_min_content_blocker.json', 'file:///usr/local/share/latte/latte-filters.json']"
```

**Видео.** H.264 браузер декодирует видеоблоком сам: поток 1080p60 идёт без пропусков и занимает 61 % одного ядра. Мешают скрипты страниц. Полная страница YouTube начинает видео через 40–45 с и почти не показывает кадров, мобильная — через 15–20 с и даёт около 48 кадров/с в 1080p60. `user-javascript.js` включает мобильную версию штатным параметром самого YouTube, выбранную вручную полную не трогает:
```bash
install -m644 os/browser/user-javascript.js ~/.local/share/epiphany/user-javascript.js
gsettings set org.gnome.Epiphany.web:/org/gnome/epiphany/web/ enable-user-js true
```
Известная проблема: при смене качества на ходу картинка на YouTube иногда замирает, а время идёт (4 запуска из 13).
