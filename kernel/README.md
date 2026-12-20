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

## Компактный вариант для внутреннего ESP: LATTEGRUB.EFI

Если рядом с рабочим `TOUCH2.EFI` мало места, на ESP нужен только
`EFI/Xubuntu/LATTEGRUB.EFI`. Ядро, initrd и меню лежат на ext4.
Предполагается корень на `/dev/mmcblk0p13` с systemd и без отдельного /boot.
Проверьте разметку и UUID файловых систем через `lsblk -f` (не PARTUUID).

Сборка в Linux с grub-efi-amd64-bin, grub-common, cpio, file, Python 3,
dpkg и статическим BusyBox amd64. Подставьте свои пути и UUID:

```bash
ROOT_UUID='<UUID ext4>' ESP_UUID='<UUID FAT>' \
STOCK_DSDT=/path/to/original/DSDT.aml \
KERNEL_DEB=/path/to/linux-image-7.2.0.deb \
BUSYBOX_AMD64=/bin/busybox bash kernel/build-native.sh
(cd build/native && sha256sum -c SHA256SUMS)
```

Скрипт проверяет пакет v1.2.0 по SHA-256 и не пишет на разделы планшета.
Сохраните резервную копию ESP и меню. Целевые пути: `/boot/vmlinuz-7.2.0`,
`/boot/initrd-7.2.0.img`, `/boot/grub/grub.cfg`. Содержимое архива модулей
предназначено для `/lib/modules/`, затем нужен `depmod -a 7.2.0`.
Прошивка Bluetooth и профили ALSA устанавливаются отдельно.

Сначала проверьте однократный запуск из UEFI. Образ не подписан.
При отклонении файла прошивкой меню GRUB и его Fallback недоступны.
Не удаляйте исходный загрузчик `EFI/Xubuntu/TOUCH2.EFI`.
В QEMU/OVMF проверен переход из GRUB в initramfs 7.2.0 до проверки DMI,
не загрузка реального планшета и не работа периферии.

## Параметры ядра в `grub.cfg` standalone-образа LATTE72.EFI
- `mitigations=off` — заметно снижает накладные расходы CPU на Atom x5-Z8500;
- `usbcore.autosuspend=-1` — предотвращает засыпание USB-клавиатур и хабов;
- `systemd.mask=latte-usb.service` — освобождает USB-контроллер под USB-хост (для работы с ПК предусмотрен второй пункт меню GRUB или скрипт `latte-usb-mode`);
- `intel_iommu=igfx_off i915.modeset=1 i915.enable_guc=0` — стабильная работа встроенной графики Cherry Trail;
- `fbcon=rotate:1` — горизонтальная консоль при загрузке.
