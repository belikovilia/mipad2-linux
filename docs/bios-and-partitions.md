# BIOS (UEFI) и разметка eMMC на Xiaomi Mi Pad 2

## Вход в BIOS без клавиатуры
Штатный UEFI Mi Pad 2 (`MIPad-P4.X64.0043.R03.1603071414`) поддерживает флаг `OsIndicationsSupported = 0x61` (`EFI_OS_INDICATIONS_BOOT_TO_FW_UI`).
Это позволяет перезагрузиться прямо в настройки BIOS из Linux без нажатия `F2` на внешней клавиатуре:

```bash
sudo systemctl reboot --firmware-setup
```

Также пункт `UEFI Firmware Settings (BIOS)` добавлен в `kernel/grub.cfg` (`fwsetup`).

## Рекомендуемые настройки BIOS для Linux
- `BOM Config` → **Windows**
- `UEFI Secure Boot` → **Disable**
- `BootTime Log` → `Enable`
- `PXE ROM` → `Disable`
- `S5-Charging Driver` / `Critical Battery Limit` → оставить по умолчанию.

> **Предупреждение (по опыту 4PDA):** не прошивайте модифицированный «разлоченный» `magic-bios` без веской причины — на нём часто ломается оффлайн-зарядка и режется доступная ОЗУ/скорость заряда.

## Разметка eMMC при отказе от Android
Если Linux изначально развёрнут поверх стандартной таблицы разделов Android (на `mmcblk0p13` — `android_data`), на 16 ГБ версии неиспользуемыми остаются:
- `mmcblk0p11` (`android_system`, ~1,9 ГБ)
- `mmcblk0p12` (`android_cache`, ~256 МБ)

**Важно:** не удаляйте и не перезаписывайте разделы `android_bootloader`, `android_bootloader2`, `android_boot`, `android_recovery` и `ANDROIDIA` (`mmcblk0p7`, ESP), если не делаете полную переразметку под чистую схему `boot + system` из `xiaomi-latte-flash_tools` — эти разделы обеспечивают аварийный вход в Fastboot / DnX.

Освободить ~2,15 ГБ (`p11` + `p12`) без риска для загрузчика можно, отформатировав их в `ext4` и примонтировав (например, под `/var/cache` или `/srv`), либо объединив смежные разделы при оффлайн-обслуживании.
