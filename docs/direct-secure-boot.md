# Прямая загрузка Linux с Secure Boot, без «error 03»

Проверено на одном планшете (16 ГБ, 2 ГБ ОЗУ) 22.12.2026.

## Откуда «03»
Предупреждение показывает Android-загрузчик `kernelflinger`, когда запускает чужой `boot`. Если UEFI сам запускает подписанный EFI-образ Linux, `kernelflinger` в цепочке не участвует и предупреждения нет.

## Как устроено
1. Свой ключ и сертификат для подписи. **Закрытый ключ не публикуйте.**
2. Сертификат добавлен в `db`. На этом планшете в `KEK` стоит публичный тестовый ключ Android-IA, поэтому дополнение `db` можно подписать им. Записи добавляются, заводские не удаляются. Из-за общеизвестного ключа Secure Boot здесь не защищает от человека с доступом к планшету.
3. Ядро и командная строка собраны в один образ (UKI): [`kernel/build-uki.sh`](../kernel/build-uki.sh).
4. Образ лежит на ESP (`mmcblk0p7`, всего 32 МБ), для него создана запись `BootXXXX`.
5. Первый запуск только через `efibootmgr --bootnext`. Старая цепочка остаётся первой в `BootOrder`, пока новая не проверена.

Перед изменениями сохраните копии ESP и переменных `db`/`KEK`.

### Новый ключ, если прежнего нет
Нужны `openssl` и `efitools`. Подпись даёт публичный тестовый ключ `KEK` из [projectceladon](https://github.com/projectceladon/device-intel-build/tree/master/testkeys): `KEK.pk8` и сертификат к нему. Сначала сверьте, что его модуль совпадает с сертификатом в `KEK` вашего планшета.
```bash
openssl req -new -x509 -newkey rsa:2048 -nodes -days 3650 -subj "/CN=MiPad2 local Linux/" -keyout sign.key -out sign.pem
openssl pkcs8 -inform DER -nocrypt -in KEK.pk8 -out KEK.key
GUID=77fa9abd-0359-4d32-bd60-28f4e78f784b    # тип владельца записи
cert-to-efi-sig-list -g $GUID sign.pem sign.esl
sign-efi-sig-list -a -g $GUID -k KEK.key -c KEK.x509.pem db sign.esl sign-db-append.auth
# на планшете, после копии прежнего db
sudo chattr -i /sys/firmware/efi/efivars/db-d719b2cb-3d3a-4596-a3bc-dad00e67656f
sudo efi-updatevar -a -f sign-db-append.auth db
```
`-a` дописывает запись, без него `db` будет заменён. Прежние сертификаты остаются, и старый образ продолжит загружаться. Дозапись этим способом проверена в QEMU с ключами планшета. Держите `sign.key` в двух местах.

**Не выполняйте `fastboot oem verified` и не блокируйте загрузчик:** это может стереть `userdata`, где лежит Linux.

## Не вшивайте DSDT override
Адрес области `GNVS` в DSDT зависит от загрузки. В сохранённом DSDT был `0x7B336000`, на живой системе — `0x7B31F000`. С чужим адресом ACPI отдаёт мусорные ресурсы, eMMC не находится, и ядро падает с `Unable to mount root fs`. Заводской DSDT без изменений загружается нормально.

## Два профиля ACPI
DSDT описывает два набора устройств и выбирает их по полю `OSID`:

| | Android (`OSID=4`) | Windows (`OSID=1`) |
|---|---|---|
| Тачскрин | `FTSC0001` | `FTSC1000` |
| Подсветка | `LP855600` | `XMCC0001` |
| Датчик батареи | `TXN27520` в ACPI | создаёт ядро |
| Кодек | `10EC5659:00` | `10EC5659:01` |

`x86-android-tablets` в ядре рассчитан на профиль Windows. В профиле Android адрес `bq27520` уже занят, настройка планшета обрывается с `-EBUSY`, и пропадают звук, яркость и батарея. На `7.2.0-latte1` следом падал `snd_soc_rt5659`, и планшет зависал.

Совет добавить в образ строку `Microsoft`, чтобы BIOS сам сменил профиль, на этой прошивке не помог.

## Патч ядра
[`kernel/patches/latte-osid.patch`](../kernel/patches/latte-osid.patch) для `linux_latte` на `d670848c`:
- на Mi Pad 2 ставит `OSID=1` до первых `_INI` и `_STA`;
- задаёт `aml_end` в `acpi_install_method()`: без этого метод отклонялся с ошибкой;
- отвязывает кодек от освобождённого `fwnode`, если настройка планшета не удалась.

В логе должно быть `Mi Pad 2: OSID 4 -> 1 (AE_OK)`.

[`kernel/patches/latte-display.patch`](../kernel/patches/latte-display.patch) убирает зависание экрана после гашения:
- не даёт выключать панель (`i915.latte_keep_pipe=0` возвращает прежнее поведение), гасит подсветка: [`os/screen/`](../os/screen/latte-screen), [подробности](../os/phosh/README.md#гашение-экрана);
- не ищет монитор на несуществующем DP/HDMI;
- исправляет переполнение 16 бит в расчёте `HS_TX_TIMEOUT` для DSI (зависание это не лечило);
- `lp855x_bl`: `bl_power` начинает гасить подсветку.

## Результат на 7.2.0-latte1

| Что | Статус |
|---|---|
| Динамики и микрофон | ✅ тон 1 кГц записан встроенным микрофоном |
| Яркость | ✅ меняется через GNOME/Phosh |
| Заряд в системе | ✅ `bq27520-0`; оценка ёмкости требует калибровки |
| Bluetooth | ⚠️ адаптер виден, сопряжение не проверялось |
| Тачскрин `FTSC1000` | ✅ работает, несколько касаний одновременно; раскладка кнопок применена |
| Камеры | ⚠️ работают с отдельным патчем, см. [`os/camera`](../os/camera/README.md) |
| Наушники, сон | не проверялись |

## Источники
- [xiaomi-latte-dev/linux_latte](https://github.com/xiaomi-latte-dev/linux_latte) — ядро; [issue 10](https://github.com/xiaomi-latte-dev/linux_latte/issues/10)
- [xiaomi-latte-dev/docs](https://github.com/xiaomi-latte-dev/docs) — UCM, прошивка Bluetooth, кнопки
- [xiaomi-latte-flash_tools, issue 3](https://github.com/xiaomi-latte-dev/xiaomi-latte-flash_tools/issues/3)
- [PlutoKeating/Project.MiPad2Xubuntu](https://github.com/PlutoKeating/Project.MiPad2Xubuntu) — ядро 6.14 и установка Xubuntu
- [projectceladon/device-intel-build](https://github.com/projectceladon/device-intel-build) — тестовые ключи Android-IA
- 4PDA: [установка систем](https://4pda.to/forum/index.php?showtopic=785498&st=1220), [тема планшета](https://4pda.to/forum/index.php?showtopic=713227)
- [systemd](https://github.com/systemd/systemd) — `ukify`, `systemd-stub`, hwdb; [Phosh](https://phosh.mobi/)
