# Фильмы

Плеер — Celluloid (`sudo apt install celluloid i965-va-driver-shaders`). Без настроек он декодирует процессором.

```bash
sudo install -Dm644 mpv.conf /usr/local/share/latte/mpv.conf
K=io.github.celluloid-player.Celluloid
gsettings set $K mpv-config-enable true
gsettings set $K mpv-config-file file:///usr/local/share/latte/mpv.conf
for t in x-matroska webm x-msvideo quicktime mp2t mpeg; do xdg-mime default io.github.celluloid_player.Celluloid.desktop video/$t; done
```

1080p, 24 кадра/с, загрузка плеера в процентах одного ядра из четырёх:

| Формат | Процессор | С `mpv.conf` |
|---|---|---|
| H.264, 8 Мбит/с | 143 % | 34 % |
| HEVC 8 бит, 5 Мбит/с | не измерялось | 34 % |
| HEVC 10 бит, 5 Мбит/с | 210 %, 19 пропущенных кадров за 10 с | 190 %, без пропусков |

10-битный HEVC видеоблок не декодирует: такие файлы идут на пределе, лучше брать обычные 8-битные.
Место в фильме запоминается. Android перед фильмом лучше закрыть: он занимает около 700 МБ из 2 ГБ.
