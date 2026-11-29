# 在模拟器中运行 Melodee

[English](USAGE.md#melodee-in-the-vm) · [Русский](MELODEE.ru.md) · **中文**

Melodee 默认使用 MPC 真机上的音频设备 `hw:I2S,0`。在运行 1.4.0.8 固件的虚拟机中，
请通过 `hw:Loopback,0,0` 进行立体声播放和录音。启动 Melodee 前，先停止原厂应用和音频桥，
释放原有四声道音频流占用的设备。Melodee 启动后重新开启音频桥，使其接入立体声音频流。

在 macOS 或 Linux 上启动运行 1.4.0.8 固件的虚拟机。在仓库根目录执行下面的命令，并将 ZIP 路径
替换为下载文件的实际路径。[启动虚拟机](../README.zh-CN.md#固件-1408) · [Melodee 0.10.3 发布页](https://github.com/keremimo/melodee-sample/releases/tag/v0.10.3)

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

这些命令通过 SSH 直接在虚拟机中启动 Melodee。打开浏览器面板并点击一次以启用声音。
要验证播放，请将 WAV 文件放入虚拟 SD 卡，在 Melodee 中把它载入鼓组打击垫，然后按下该打击垫。
在 1.4.0.8 上已通过浏览器面板的音频流验证 44.1 kHz 立体声播放。

## 恢复原厂应用

在运行模拟器的电脑上，从仓库根目录执行以下命令。

```bash
MPC_FIRMWARE=1.4.0.8 python3 lab.py ssh 'systemctl stop melodee-emulator.service mpclab-audio.service; systemctl start ac50.service mpclab-audio.service'
```
