# Melodee в эмуляторе

[English](USAGE.md#melodee-in-the-vm) · **Русский** · [中文](MELODEE.zh-CN.md)

По умолчанию Melodee использует `hw:I2S,0`, аудиоустройство физического MPC.
В ВМ с прошивкой 1.4.0.8 для стереовоспроизведения и записи используйте `hw:Loopback,0,0`.
Перед запуском остановите штатное приложение и аудиомост, чтобы освободить устройство от
четырёхканального потока. Когда Melodee запустится, снова включите мост, чтобы он подхватил
стереопоток.

Запустите ВМ с прошивкой 1.4.0.8 на macOS или Linux. Выполните команды из корня репозитория,
подставив путь к скачанному ZIP-архиву. [Запуск ВМ](../README.ru.md#прошивка-1408) · [Релиз Melodee 0.10.3](https://github.com/keremimo/melodee-sample/releases/tag/v0.10.3)

```bash
unzip /path/to/Melodee-MPC-Sample-v0.10.3.zip -d out/1.4.0.8/share/melodee-card

MPC_FIRMWARE=1.4.0.8 python3 lab.py ssh 'sh -s' <<'SH'
set -eu
src=/lab/melodee-card/autorun/melodee
run=/run/sample-base-release-emu
mkdir -p "$run"
cp "$src/sample-base" "$run/sample-base"
chmod 755 "$run/sample-base"
printf '%s\n' "$src" > "$run/sd-folder"

systemctl stop ac50.service mpclab-audio.service
systemd-run --collect --unit=melodee-emulator "$run/sample-base" --app melodee \
  --audio-output hw:Loopback,0,0 --audio-input hw:Loopback,0,0 \
  --usb-input off --usb-output off
systemctl start mpclab-audio.service
SH
```

Эти команды запускают Melodee напрямую через SSH в виртуальной машине. Откройте панель
в браузере и кликните по ней, чтобы включить звук. Для проверки положите WAV-файл на
виртуальную SD-карту, загрузите его на пэд в Melodee и нажмите пэд. На 1.4.0.8 проверено
стереовоспроизведение на частоте 44,1 кГц через аудиопоток панели.

## Возврат к штатному приложению

Выполните эту команду из корня репозитория на компьютере, где запущен эмулятор.

```bash
MPC_FIRMWARE=1.4.0.8 python3 lab.py ssh 'systemctl stop melodee-emulator.service mpclab-audio.service; systemctl start ac50.service mpclab-audio.service'
```
