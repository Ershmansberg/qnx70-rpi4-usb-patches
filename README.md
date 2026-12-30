# QNX 7.0 Raspberry Pi 4 USB xHCI / VL805 Patches

Patches and bring-up helpers for using the stock QNX Neutrino 7.0 USB stack
(`devu-hcd-xhci.so` + `io-usb-otg`) with the BCM2711 PCIe root complex and
VL805 xHCI controller on Raspberry Pi 4 (`aarch64le`).

No QNX SDK binaries, third-party SDK sources, firmware or keys are included.
All binary patches operate on a local copy of the stock QNX 7.0 files and
verify the expected instruction words before modifying anything.

## Contents

- `patches/patch-xhci70.py` — binary patch for stock QNX 7.0 `devu-hcd-xhci.so`:
  replaces six 64-bit MMIO stores (`str x`) to xHCI operational/runtime
  registers with pairs of 32-bit stores (low, then high), using code stubs in
  the unused `xhci_dump_evtring()` area at `0x5aa0`.
  Patched sites:
  - `0x4998` — `do_cmd` CRCR abort write;
  - `0x4ba4` — `cmdring_create` CRCR;
  - `0x653c` — `evtring_create` ERDP;
  - `0x65d0` — `evtring_create` ERSTBA;
  - `0x6d48` — `evt_handler` ERDP;
  - `0xc640` — `xhci_controller_start` DCBAAP.
- `patches/patch-usb70.py` — binary patch for stock QNX 7.0 `io-usb-otg`:
  changes the non-PCI controller mapping size at `0x20e54` from `0x1000` to
  `0x10000` (QNX 7.0 `io-usb-otg` has no `iosize=` option; VL805 xHCI needs
  registers up to `0x3000`).
- `patches/qnx70-transport-vusb.patch` — patch for a QNX-targeted USB client
  transport `src/transport_posix.cpp`: adds `<sys/neutrino.h>` and uses
  `cp.vusb = 0x0110` for `_NTO_VERSION < 710` (QNX 7.0 `usbd_connect` returns
  `EPROGMISMATCH 275` with `0x1000`), keeping `0x1000` for 7.1/8.0.
- `src/pcie-vl805.c` — BCM2711 PCIe root complex + VL805 bring-up utility:
  root complex init and link training, outbound window CPU `0x600000000` →
  PCI `0xf8000000` (64 MB), inbound RAM window PCI 0 → CPU 0 (4 GB, DMA
  address == CPU physical), root bridge setup, VL805 BAR0/command programming,
  and VideoCore mailbox tag `0x00030058`/`0x00100000` firmware reset when
  config `0x50` is zero.
- `scripts/usb_start.sh` — QNX 7.0 startup script (`pcie-vl805 -v`,
  `io-usb-otg -d xhci ioport=0x600000000,irq=175`, `waitfor`, `usb`).
- `tools/usbprobe70.cpp` — minimal libusbdi probe verifying `usbd_connect`
  with `vusb=0x0110` on QNX 7.0.
- `LICENSE`.

## Usage

Run from the repository root (paths below are examples; use your own QNX 7.0
target path):

```powershell
# 1. Patch stock QNX 7.0 HCD DLL and USB server
python patches\patch-xhci70.py <qnx700>\target\qnx7\aarch64le\lib\dll\devu-hcd-xhci.so out\devu-hcd-xhci.so
python patches\patch-usb70.py  <qnx700>\target\qnx7\aarch64le\sbin\io-usb-otg        out\io-usb-otg
```

Place the patched files in the IFS (replacing the stock ones).

Build `pcie-vl805` with the QNX 7.0 target headers (QNX 7.1 host gcc targeting
7.0, matching the default QNX 7.0 build flow):

```powershell
aarch64-unknown-nto-qnx7.1.0-gcc -std=gnu99 -O2 -D_QNX_SOURCE ^
    -isystem <qnx700>\target\qnx7\usr\include ^
    -static-libgcc -Wl,-dynamic-linker,/usr/lib/ldqnx-64.so.2 ^
    src\pcie-vl805.c -o pcie-vl805
```

Apply the transport patch inside the corresponding USB client SDK source tree:

```sh
patch -p1 < patches/qnx70-transport-vusb.patch
```

Start USB on the board (after boot/SSH):

```sh
ksh /proc/boot/usb_start.sh < /dev/null > /tmp/usb_start.log 2>&1
tail -20 /tmp/usb_start.log
/sbin/usb
```

Expected result: `/sbin/pcie-vl805 -v` brings up PCIe/VL805; `io-usb-otg`
starts with `ioport=0x600000000,irq=175`; `usb` shows the hub and connected
devices.

## Notes

- `patch-xhci70.py` assumes the exact stock QNX 7.0 binary layout and aborts
  if any expected word differs; `patch-usb70.py` likewise checks the `mov`
  instruction before patching.
- The `pcie-vl805.c` source uses only public BCM2711/VL805 hardware
  information (root complex registers, VL805 BAR programming, VideoCore
  mailbox protocol) and QNX 6/7 device-memory APIs.
- `usb_start.sh` uses `/sbin/...` paths for the IFS layout of the reference
  QNX 7.0 image; adjust paths if your image places utilities elsewhere.

## Verified on hardware

On Raspberry Pi 4 with QNX Neutrino 7.0 (`aarch64le`):
- patched `devu-hcd-xhci.so` and `io-usb-otg` start VL805 xHCI;
- `usb` enumerates the USB2 hub `2109:3431` and four keys `1bc0:0055`;
- QNX 7.0 USB tests pass (4 devices detected, HID ALL OK, direct/API tests
  rc=0, probe OK, D2C rc=0).

## License

Apache License 2.0 (`LICENSE`).

---

# QNX 7.0 Raspberry Pi 4: патчи USB xHCI / VL805

Патчи и утилиты для работы штатного USB-стека QNX Neutrino 7.0
(`devu-hcd-xhci.so` + `io-usb-otg`) с PCIe root complex BCM2711 и xHCI VL805
на Raspberry Pi 4 (`aarch64le`).

Бинарники QNX SDK, исходники сторонних SDK, прошивки и ключи в репозиторий не
входят. Все бинарные патчи работают с локальной копией штатных файлов QNX 7.0
и проверяют ожидаемые слова инструкций до изменений.

## Состав

- `patches/patch-xhci70.py` — патч штатного `devu-hcd-xhci.so` QNX 7.0:
  заменяет шесть 64-битных MMIO store (`str x`) в operational/runtime
  регистры xHCI на пары 32-битных store (сначала low, затем high); заглушки
  размещаются в неиспользуемом коде `xhci_dump_evtring()` по адресу `0x5aa0`.
  Патчатся:
  - `0x4998` — запись CRCR в `do_cmd` (abort);
  - `0x4ba4` — CRCR в `cmdring_create`;
  - `0x653c` — ERDP в `evtring_create`;
  - `0x65d0` — ERSTBA в `evtring_create`;
  - `0x6d48` — ERDP в `evt_handler`;
  - `0xc640` — DCBAAP в `xhci_controller_start`.
- `patches/patch-usb70.py` — патч штатного `io-usb-otg` QNX 7.0: меняет размер
  маппинга non-PCI контроллера в `0x20e54` с `0x1000` на `0x10000` (в 7.0
  `io-usb-otg` нет опции `iosize=`; VL805 xHCI требует регистры до `0x3000`).
- `patches/qnx70-transport-vusb.patch` — патч USB-транспорта для QNX
  (`src/transport_posix.cpp`): добавляет `<sys/neutrino.h>` и выставляет
  `cp.vusb = 0x0110` при `_NTO_VERSION < 710` (QNX 7.0 `usbd_connect`
  возвращает `EPROGMISMATCH 275` с `0x1000`), оставляя `0x1000` для 7.1/8.0.
- `src/pcie-vl805.c` — утилита инициализации BCM2711 PCIe RC + VL805:
  инициализация RC и тренировка линка, outbound окно CPU `0x600000000` →
  PCI `0xf8000000` (64 МБ), inbound RAM окно PCI 0 → CPU 0 (4 ГБ, DMA-адрес
  равен физическому), настройка root bridge, BAR0/command VL805 и сброс
  прошивки VL805 через VideoCore mailbox (`tag 0x00030058`, value `0x00100000`)
  при `config 0x50 == 0`.
- `scripts/usb_start.sh` — скрипт запуска на QNX 7.0 (`pcie-vl805 -v`,
  `io-usb-otg -d xhci ioport=0x600000000,irq=175`, `waitfor`, `usb`).
- `tools/usbprobe70.cpp` — минимальный пробник libusbdi для проверки
  `usbd_connect` с `vusb=0x0110` на QNX 7.0.
- `LICENSE`.

## Использование

Из корня репозитория (пути ниже — пример, используйте свой путь к target QNX 7.0):

```powershell
# 1. Пропатчить штатные devu-hcd-xhci.so и io-usb-otg QNX 7.0
python patches\patch-xhci70.py <qnx700>\target\qnx7\aarch64le\lib\dll\devu-hcd-xhci.so out\devu-hcd-xhci.so
python patches\patch-usb70.py  <qnx700>\target\qnx7\aarch64le\sbin\io-usb-otg        out\io-usb-otg
```

Положить пропатченные файлы в IFS вместо штатных.

Сборка `pcie-vl805` с заголовками таргета QNX 7.0 (host gcc 7.1 на таргет 7.0):

```powershell
aarch64-unknown-nto-qnx7.1.0-gcc -std=gnu99 -O2 -D_QNX_SOURCE ^
    -isystem <qnx700>\target\qnx7\usr\include ^
    -static-libgcc -Wl,-dynamic-linker,/usr/lib/ldqnx-64.so.2 ^
    src\pcie-vl805.c -o pcie-vl805
```

Применить патч транспорта в дереве исходников соответствующего USB-клиентского SDK:

```sh
patch -p1 < patches/qnx70-transport-vusb.patch
```

Запуск USB на плате (после загрузки/SSH):

```sh
ksh /proc/boot/usb_start.sh < /dev/null > /tmp/usb_start.log 2>&1
tail -20 /tmp/usb_start.log
/sbin/usb
```

Ожидаемый результат: `/sbin/pcie-vl805 -v` поднимает PCIe/VL805;
`io-usb-otg` стартует с `ioport=0x600000000,irq=175`; `usb` показывает хаб и
подключённые устройства.

## Примечания

- `patch-xhci70.py` рассчитан на точную раскладку штатного бинарника QNX 7.0
  и аварийно завершается при несовпадении ожидаемых слов; `patch-usb70.py`
  также проверяет инструкцию `mov` перед патчем.
- `pcie-vl805.c` использует только публичную информацию о BCM2711/VL805
  (регистры root complex, программирование BAR VL805, mailbox VideoCore) и
  API device-memory QNX.
- `usb_start.sh` использует пути `/sbin/...` для раскладки эталонного образа
  QNX 7.0; при другой раскладке поправьте пути.

## Проверено на железе

На Raspberry Pi 4 под QNX Neutrino 7.0 (`aarch64le`):
- пропатченные `devu-hcd-xhci.so` и `io-usb-otg` запускают xHCI VL805;
- `usb` перечисляет USB2-хаб `2109:3431` и 4 ключа `1bc0:0055`;
- USB-тесты для QNX 7.0 проходят (4 устройства, HID ALL OK, direct/API
  rc=0, probe OK, D2C rc=0).

## Лицензия

Apache License 2.0 (`LICENSE`).
