# Ядро Linux 7.2.0 и сборка standalone UEFI (`LATTE72.EFI`)

## Зачем нужен свой EFI-образ
На Xiaomi Mi Pad 2 штатная таблица ACPI DSDT содержит две проблемы для mainline Linux:
1. Тачскрин `FTSC0001` скрывается в `_STA`, если `OSID != 4` (зависит от режима BIOS).
2. В описании Bluetooth UART (`BTH0`) допущена опечатка `PCIO.URT1` вместо `PCI0.URT1`.

Скрипт [`patch-dsdt.py`](patch-dsdt.py) патчит оба места в `DSDT.aml` и пересчитывает контрольную сумму ACPI, а [`build-efi.sh`](build-efi.sh) упаковывает:
- ядро **Linux 7.2.0** из релиза [`xiaomi-latte-dev/linux_latte`](https://github.com/xiaomi-latte-dev/linux_latte) (`v1.2.0`);
- пропатченный `DSDT.aml` (ранний ACPI override в initramfs);
- модули ядра 7.2.0, `BCM4356A2.hcd` и ALSA UCM2 профили (`rt5659` + `tfa9890`);
- меню GRUB с пунктом **UEFI Firmware Settings (BIOS)** для входа в BIOS без клавиатуры.

## Параметры ядра в `grub.cfg`
- `mitigations=off` — заметно снижает накладные расходы CPU на Atom x5-Z8500;
- `usbcore.autosuspend=-1` — предотвращает засыпание USB-клавиатур и хабов;
- `systemd.mask=latte-usb.service` — освобождает USB-контроллер под USB-хост (для работы с ПК предусмотрен второй пункт меню GRUB или скрипт `latte-usb-mode`);
- `intel_iommu=igfx_off i915.modeset=1 i915.enable_guc=0` — стабильная работа встроенной графики Cherry Trail;
- `fbcon=rotate:1` — горизонтальная консоль при загрузке.
