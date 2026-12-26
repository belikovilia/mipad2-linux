# Планшетная экранная клавиатура

Клавиатура Phosh ([phosh-osk-stub 0.38](https://gitlab.gnome.org/guidog/phosh-osk-stub), GPL-3.0-or-later) сделана для телефона. Патч [`latte-osk.patch`](latte-osk.patch) приближает её к клавиатуре iPad. Меняются русская и английская раскладки, остальные только становятся выше.

- «Стереть» справа вверху, «Ввод» справа от букв, два Shift, запятая и точка рядом с буквами, ряды сдвинуты.
- Клавиши выше: 66 точек вместо 50.
- Цифра или знак из угла клавиши: сдвинуть букву вниз или подержать. На «е» долгое нажатие предлагает «5» и «ё».
- Двойное касание Shift включает заглавные буквы насовсем, Shift при этом подчёркнут.
- Можно печатать двумя руками: новая буква не теряет ту, что ещё нажата. Раньше учитывался только первый палец.
- Небольшой сдвиг пальца во время нажатия больше не отменяет букву.
- Глобус переключает язык, долгое нажатие на него открывает меню: языки, терминал, эмодзи.
- Кнопка справа внизу прячет клавиатуру. Вернуть её: долгое нажатие на полоску внизу экрана или касание другого поля.
- Долгое нажатие на пробел двигает курсор, как и раньше.

## Настройки
Приложение «Клавиатура»: высота клавиш, время удержания, знаки сдвигом вниз, раскладки, выключение. Всё, кроме раскладок и выключателя, хранится в схеме `cc.latte.osk` и действует сразу.

## Сборка
```bash
sudo apt build-dep phosh-osk-stub     # нужны источники deb-src
git clone --branch v0.38.0 --depth 1 https://gitlab.gnome.org/guidog/phosh-osk-stub.git
cd phosh-osk-stub
git apply ../os/keyboard/latte-osk.patch
meson setup build --prefix=/usr && ninja -C build
sudo install -s -m755 build/src/phosh-osk-stub /usr/local/bin/latte-osk
```

## Установка
Прежняя клавиатура остаётся в системе. Выбор действует со следующего запуска Phosh.
```bash
sudo install -m755 os/keyboard/latte-keyboard-settings /usr/local/bin/
sudo install -m644 os/keyboard/cc.latte.Keyboard.desktop /usr/local/share/applications/
sudo install -m644 os/keyboard/cc.latte.osk.gschema.xml /usr/share/glib-2.0/schemas/ && sudo glib-compile-schemas /usr/share/glib-2.0/schemas
sudo install -Dm644 os/keyboard/sm.puri.Phosh.LatteOsk.desktop /usr/local/share/latte-osk/sm.puri.Phosh.LatteOsk.desktop
sudo update-alternatives --install /usr/share/applications/sm.puri.OSK0.desktop Phosh-OSK /usr/local/share/latte-osk/sm.puri.Phosh.LatteOsk.desktop 40
```
Вернуть прежнюю:
```bash
sudo update-alternatives --set Phosh-OSK /usr/share/phosh-osk-stub/sm.puri.Phosh.OskStub.desktop
```
