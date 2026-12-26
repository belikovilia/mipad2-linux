# Браузер (GNOME Web)

**Android.** Тип устройства планшета — `handset`, и WebKit представляется сайтам как `like Android 4.4`. Строку задаёт настройка:
```bash
gsettings set org.gnome.Epiphany.web:/org/gnome/epiphany/web/ user-agent \
  "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/60.5 Safari/605.1.15"
```

**Скорость.** Прокрутку тормозят скрипты страниц, а не графика: вчетверо меньший экран и другие режимы отрисовки почти ничего не дают. `latte-filters.json` блокирует рекламные сети и счётчики, в том числе российские, которых нет в штатном списке. Лента Хабра: загрузка 7,9 с вместо 10,9 с, прокрутка 22 кадра/с вместо 16 (по одному замеру).
```bash
sudo install -Dm644 os/browser/latte-filters.json /usr/local/share/latte/latte-filters.json
gsettings set org.gnome.Epiphany content-filters "['https://easylist-downloads.adblockplus.org/easylist_min_content_blocker.json', 'file:///usr/local/share/latte/latte-filters.json']"
```
