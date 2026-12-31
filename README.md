# Xiaomi Mi Pad 2 (`latte`) — Linux 7.2 + Ubuntu 24.04

Репозиторий для превращения **Xiaomi Mi Pad 2 (Intel Atom x5-Z8500, Cherry Trail)** в полноценный планшет под управлением **Ubuntu 24.04** с сенсорной оболочкой **Phosh** (Wayland) на базе ядра **Linux 7.2.0** от сообщества [`xiaomi-latte-dev`](https://github.com/xiaomi-latte-dev). Xfce остаётся запасным вариантом.

**Состояние проекта:** [что работает, что нет и что дальше](docs/STATE.md). Для ИИ-агентов и всех, кто продолжает работу: [AGENTS.md](AGENTS.md).

## Что внутри
- **[Прямая загрузка с Secure Boot, без «error 03»](docs/direct-secure-boot.md)** — подписанный образ 7.2, патч профиля ACPI, что работает и источники.
- [`os/phosh/`](os/phosh/README.md) — настройки Phosh.
- [`os/tuning/`](os/tuning/README.md) — ток зарядки, память, видео.
- [Второй монитор для Kubuntu по кабелю](docs/kubuntu-usb-display.md) — [`pc/mipad2-display`](pc/mipad2-display) на компьютере и «Второй экран» на планшете.
- [`os/drawing/`](os/drawing/README.md) — рисование несколькими пальцами без задержек.
- [`os/camera/`](os/camera/README.md) — приложение «Камера»: фото, видео, автофокус (экспериментально).
- [`os/films/`](os/films/README.md) — фильмы: аппаратное декодирование в Celluloid.
- [`os/check/`](os/check/README.md) — «Проверка планшета»: тест экрана, касаний, звука, камер, датчиков и связи.
- [`os/prism/`](os/prism/README.md) — Prism Desktop, кнопки Home Assistant.
- [`os/sensors/`](os/sensors/README.md) — датчик освещённости для Home Assistant.
- [Приложение «Датчики»](os/sensors/latte-sensors.md) — температуры, аккумулятор, зарядка, свет и движение на одном экране.
- [Планшетная клавиатура](os/keyboard/README.md) — экранная клавиатура Phosh с раскладкой как на iPad.
- [Код блокировки](os/lock-pin/README.md) — отдельный цифровой код для экрана блокировки Phosh.
- [Быстрый поворот экрана](os/iio/README.md) — датчик положения опрашивается чаще.
- [Браузер](os/browser/README.md) — блокировка рекламных скриптов и верное определение устройства.
- [YouTube](os/youtube/README.md) — отдельное полноэкранное приложение.
- [Скриншоты](os/shots/README.md) — кнопками или тремя пальцами, с уведомлением и настройками.
- [Приложения Android](os/android/README.md) — Waydroid без Google, запускается по требованию.
- [Крышка чехла](os/screen/latte-screen) — магнитный датчик гасит и включает экран.
- [Русский перевод](os/russian/README.md) — недостающие строки.
- [Погода: сравнение](os/weather/README.md) — прогнозы пяти источников рядом и замер ближайшего аэропорта.
- [Тестовый комплект USB](kernel/build-shim-usb.sh) — отдельный `EFI/ubuntu` с подписанным shim, GRUB, ядром `7.2.0-latte1` и временными модулями. Не заменяет стандартный загрузчик.
- [`kernel/`](kernel/README.md) — бинарный патчер `DSDT.aml` (`FTSC0001` тачскрин + `PCI0.URT1` Bluetooth), initramfs-скрипт, `grub.cfg` (с `mitigations=off`, `usbcore.autosuspend=-1`, `fwsetup` для входа в BIOS) и воспроизводимая сборка standalone `LATTE72.EFI`.
- [`firmware/`](firmware/README.md) — ALSA UCM2 профили для кодека **RT5659** и двух усилителей **TFA9890**, а также `60-keyboard.hwdb` для нижних сенсорных кнопок (`Menu / Home / Back`).
- [`os/`](os/README.md) — скрипт превращения минимальной сборки Ubuntu 24.04 в удобную планшетную ОС:
  - десктоп-утилиты (`mousepad`, `nano`, `ristretto`, `engrampa`, `pavucontrol`, `i965-va-driver` + `ANV_DEBUG`);
  - **`latte-rotate`** — автоповорот экрана (`iio-sensor-proxy`) и ручной переключатель с автоматической перепривязкой тачскрина (`xinput map-to-output`);
  - **`latte-battery` / `latte-power`** — телеметрия и виджет контроллеров `bq25890` + `bq27520`;
  - **`latte-keyboard`** — ручное управление закреплённой клавиатурой через верхнюю панель Xfce;
  - **`latte-home`** — лёгкая GTK3/WebKit2-панель для Home Assistant (аппаратная отрисовка, защита от просадки напряжения);
  - **`latte-usb-mode`** — переключение USB между `host` и `gadget` (USB Ethernet для второго монитора).
- [`docs/`](docs/hardware-and-usb.md) — разбор железа, USB-C / PD-хабов, зарядки, BIOS и разметки eMMC на базе опыта 4PDA (`showtopic=713227`).

## Быстрый старт на планшете с Ubuntu/Xubuntu 24.04
```bash
git clone https://github.com/belikovilia/mipad2-linux.git
cd mipad2-linux
chmod +x os/setup-tablet-os.sh
./os/setup-tablet-os.sh
```

Для входа в BIOS без USB-клавиатуры:
```bash
sudo systemctl reboot --firmware-setup
```

## Благодарности и upstream
- Ядро, прошивки и UCM2: [`xiaomi-latte-dev`](https://github.com/xiaomi-latte-dev) (`Qs315490` и контрибьюторы)
- Ядро 6.14 и установка Xubuntu: [`PlutoKeating/Project.MiPad2Xubuntu`](https://github.com/PlutoKeating/Project.MiPad2Xubuntu)
- Полный список источников: [docs/direct-secure-boot.md](docs/direct-secure-boot.md#источники)
- База знаний сообщества: тема Xiaomi Mi Pad 2 на 4PDA (`showtopic=713227`)
