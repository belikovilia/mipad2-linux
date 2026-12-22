# Firmware & ALSA UCM2 для Xiaomi Mi Pad 2 (`latte`)

Файлы адаптированы из [`xiaomi-latte-dev/docs`](https://github.com/xiaomi-latte-dev/docs).

## Что здесь лежит
- `alsa-ucm2/` — конфигурация ALSA UCM2 для кодека **RT5659** и двух усилителей **TFA9890** (`cht-bsw-rt5659`: динамики, наушники, микрофон гарнитуры, встроенный микрофон).
- `udev/60-keyboard.hwdb` — исправление емкостных кнопок под экраном (`Menu`, `Home`, `Back`); `61-latte-keys.hwdb` — то же для профиля ACPI Android.

## Бинарные прошивки (скачиваются с upstream)
Крупные бинарные файлы не хранятся в этом репозитории и берутся из `xiaomi-latte-dev/docs/fix_file`:
- **Bluetooth (`BCM4356A2.hcd`)** → `/lib/firmware/brcm/BCM4356A2.hcd`
- **Wi-Fi NVRAM (`brcmfmac4356-pcie.Xiaomi Inc-Mipad2.txt`)** → `/lib/firmware/brcm/brcmfmac4356-pcie.txt`
- **AtomISP камера (`shisp_2401a0_v21.bin`)** → `/lib/firmware/shisp_2401a0_v21.bin`
