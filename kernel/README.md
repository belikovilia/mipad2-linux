# Ядро Linux 7.2.0 и сборка standalone UEFI (`LATTE72.EFI`)

> **Не используйте DSDT override из этого раздела на внутреннем загрузчике.** Адрес `GNVS` в сохранённом DSDT может не совпасть с текущим, и тогда ядро не найдёт eMMC. Рабочий вариант: [прямая загрузка](../docs/direct-secure-boot.md) и [`patches/latte-osid.patch`](patches/latte-osid.patch).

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

## Тест с USB через Ubuntu shim, не заменяя TOUCH2

Для пробы используется `linux_latte` на ревизии
[`d670848c`](https://github.com/xiaomi-latte-dev/linux_latte/commit/d670848c66af7fde32365146b433189b442454a7)
с исправлением зависания i915 при повороте и гашении дисплея.
Сборка из корня исходников ядра (Clang/LLVM 19, LLD, make, flex, bison,
libelf, libssl, bc, zstd, kmod, компилятор C для хоста):

```bash
export ARCH=x86 LLVM=-19 KCFLAGS="-march=slm -mtune=slm"
make O=../out xiaomipad2_defconfig
scripts/config --file ../out/.config --set-str LOCALVERSION "-latte2" -d LOCALVERSION_AUTO
scripts/kconfig/merge_config.sh -m -O ../out ../out/.config /path/to/mipad2-linux/kernel/android.config   # приложения Android
make O=../out olddefconfig
make O=../out -j4 bzImage modules
make O=../out INSTALL_MOD_PATH="$(realpath ..)/stage" modules_install
```

С Secure Boot ядро загружает только подписанные модули. Модули камеры собираются отдельно, их надо подписать после `strip`:
`../out/scripts/sign-file sha512 ../out/certs/signing_key.pem ../out/certs/signing_key.x509 модуль.ko`.

Для упаковки нужны Ubuntu amd64 shim-signed, grub-efi-amd64-signed,
grub-common, BusyBox static amd64, cpio, gzip, kmod, openssl, sbsigntool,
file и Python 3. Из репозитория mipad2-linux:

```bash
OUT_DIR=/path/to/empty-staging STOCK_DSDT=/path/to/original/DSDT.aml \
KERNEL_IMAGE=/path/to/out/arch/x86/boot/bzImage \
MODULES_DIR=/path/to/stage/lib/modules/7.2.0-latte2 \
SIGN_KEY=/protected/key.pem SIGN_CERT=/protected/cert.pem \
bash kernel/build-shim-usb.sh
```

Скрипт не регистрирует ключей и не записывает разделы. В копию для USB
входит только открытая часть сертификата. Только после проверки резервной копии
скопируйте каталог `EFI/ubuntu` на FAT32 с незанятым путём. Для ручного старта
выберите `EFI/ubuntu/shimx64.efi` на USB. Прошивка должна доверять shim, а при
включённой проверке shim должен доверять сертификату подписавшего ядро.
Не заменяйте заводские ключи. Отказ в проверке подписи — повод остановиться.

Первый пункт использует i915, второй — диагностический `nomodeset`.
Оба используют **уже установленную** Xubuntu на `/dev/mmcblk0p13`, с записью
в корневую ФС; это не Live USB. Модули нового ядра видны из tmpfs только
до перезагрузки. AtomISP пока отключён. Проверяйте на устройстве `uname -r`,
состояние счётчика батареи и аудио, Wi-Fi, тач и автоповорот. Для возврата
выключите планшет, отсоедините флешку и запустите прежнюю систему.

## Параметры ядра в `grub.cfg` standalone-образа LATTE72.EFI
- `mitigations=off` — заметно снижает накладные расходы CPU на Atom x5-Z8500;
- `usbcore.autosuspend=-1` — предотвращает засыпание USB-клавиатур и хабов;
- `systemd.mask=latte-usb.service` — освобождает USB-контроллер под USB-хост (для работы с ПК предусмотрен второй пункт меню GRUB или скрипт `latte-usb-mode`);
- `intel_iommu=igfx_off i915.modeset=1 i915.enable_guc=0` — стабильная работа встроенной графики Cherry Trail;
- `fbcon=rotate:1` — горизонтальная консоль при загрузке.
