# Погода: сравнение

Прогнозы нескольких источников рядом: сейчас, пять дней и график температуры на двое суток. Сверху медиана по источникам, разброс между ними и последний замер ближайшего аэропорта.

| Источник | Откуда |
|---|---|
| Yr | [MET Norway](https://api.met.no/) |
| ECMWF, ICON, GFS | три модели через [Open-Meteo](https://open-meteo.com/) |
| WWO | World Weather Online через [wttr.in](https://wttr.in/), прогноз на три дня |
| Аэропорт | METAR с [aviationweather.gov](https://aviationweather.gov/) |

Ключи не нужны. Город берётся первый из приложения «Погода» GNOME; источникам уходят его координаты, округлённые до 0,01°. Прогноз обновляется, если ему больше 15 минут и окно стало активным, или кнопкой слева вверху. Источник, который не ответил, просто не показывается.

```bash
sudo install -m755 os/weather/latte-weather /usr/local/bin/
sudo install -m644 os/weather/cc.latte.Weather.desktop /usr/local/share/applications/
latte-weather --dump   # то же текстом
```
