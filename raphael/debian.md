# raphael 的 Debian 服务与网络

适用于已有 Debian 根盘的设备。下文 R1 指 `7.3.7-raphael-r1`。手机端安装命令在仓库根目录以 root 执行。更换内核请看[启动手册](boot.md)，现役版本与已知问题见[机型手册](README.md)。

- [电源键](#电源键与关机提示) · [关机采集](#关机采集与服务顺序) · [控制台字体](#首屏与控制台字体)
- [USB 重连](#usb-重连) · [TUN](#tun-隧道) · [Wi-Fi 与待机设置](../docs/server-profile.md)
- [扬声器和双麦](#扬声器音量与板载双麦) · [蓝牙音频](#无桌面蓝牙音频)

## Debian 开关机画面、声音与电源插拔

开机 Tux 来自 initrd。将同一主题装入根系统，Plymouth 即可在关机或重启时唤醒面板并显示 Tux。准备一份本机已能显示 Tux 的 initrd 副本，把路径赋给 `INITRD`。在手机 Debian 的仓库根目录以 root 执行：

```sh
set -eu
apt-get install --no-install-recommends python3 alsa-utils plymouth plymouth-label initramfs-tools-core
stage=$(mktemp -d)
unmkinitramfs "${INITRD:?请指定已验证的 initrd 副本}" "$stage"
theme=$(find "$stage" -type f -path '*/themes/raphael-tux/raphael-tux.plymouth' -print -quit)
test -n "$theme"
dest=/usr/share/plymouth/themes/raphael-tux
install -d "$dest"
for asset in raphael-tux.plymouth raphael-tux.script tux.png; do
    install -m 0644 "$(dirname "$theme")/$asset" "$dest/$asset"
done
plymouth-set-default-theme raphael-tux
test "$(plymouth-set-default-theme)" = raphael-tux
install -Dm 0755 raphael/feedback.py /usr/local/libexec/raphael-feedback
install -m 0644 raphael/raphael-feedback.service /etc/systemd/system/
for action in poweroff reboot; do
    install -Dm 0644 raphael/plymouth-wake.conf "/etc/systemd/system/plymouth-$action.service.d/raphael-wake.conf"
done
systemctl daemon-reload
systemctl enable --now raphael-feedback.service
```

声卡可用时已实听[四种提示音](../docs/phone-interaction-spec.md)，播放后恢复 ALSA 路由。普通重启实屏显示开关机 Tux。拔线等五秒再接回，可用 `journalctl -b -u raphael-feedback` 核对 `played unplug`、`played plug`。启用持久日志后可用 `journalctl -b -1 -u raphael-feedback -u plymouth-reboot` 查上次重启，关机对应 `plymouth-poweroff`。

### 电源键与关机提示

短按电源键切换亮熄屏，默认亮屏 15 秒。按住 3 秒后，屏幕以 U-Boot 同款 JetBrains Mono 16×32 点阵显示 `Release POWER to shut down`，松手后发起关机。首次部署时，在工作站按[字体准备说明](boot.md#自建-u-boot-临时直启-debian)安装 Pillow 并导出 `JETBRAINS_TTF`，生成字体。

```sh
FONT_OUT=$(mktemp -d)
scripts/raphael-boot-art font "$JETBRAINS_TTF" "$FONT_OUT/menu-ascii-16x32.bin"
```

把生成的点阵复制到手机上的私有目录，将手机端 `MENU_FONT` 设为该文件的绝对路径。在手机上的仓库根目录以 root 安装程序和字形。

```sh
install -Dm755 raphael/screen.py /usr/local/sbin/raphael-screen.py
install -Dm644 "$MENU_FONT" /usr/local/share/raphael/menu-ascii-16x32.bin
install -Dm644 raphael/font/OFL.txt /usr/local/share/raphael/OFL.txt
install -Dm644 raphael/raphael-screen.service /etc/systemd/system/raphael-screen.service
systemctl daemon-reload
systemctl enable raphael-screen.service
systemctl restart raphael-screen.service
```

用 `journalctl -b -u raphael-screen` 核对提示和松手顺序。重启后查上次关机用 `-b -1`，先用 `journalctl --list-boots` 核对轮次。[两机验收步骤](../docs/phone-interaction-spec.md#实机验收)

### 关机采集与服务顺序

重启前在工作站执行 `ssh "$ADMIN@$PHONE" sh -s < raphael/observe-shutdown`，记录输出目录。[采集脚本](observe-shutdown)在手机上独立运行，每两秒记录 systemd 任务和不可中断睡眠进程，最多 150 次。重启后对照 `exit.jobs`、`exit.journal` 与工作站的 USB 断开和恢复时间。

**7.4.0 关机顺序。** 声卡已注册时，曾在软件重启中卡住超过 110 秒。提示音已正常退出，提前停止 ADSP 的进程在移除 WCD934x 设备时进入 SLIMbus 运行时恢复路径，同时 `alsactl` 正在访问混音控件。跳过提前停止 ADSP 的对照轮次中，USB 在约 3 秒后断开。

[关机服务](raphael74-shutdown-order.service)等提示音、ALSA 状态保存和音频恢复服务退出后，再[检查音频设备](stop-adsp)。有 Raphael 声卡、SLIMbus 总线上仍有设备或无法读取总线目录时，保留 ADSP 交给系统处理。缺卡且总线为空时才在 `rmtfs` 之前停止 ADSP，避免 modem 退出时等待 ADSP 应答约 22 秒。部署后连续三次缺卡状态的软件重启均正常返回 Debian，USB 分别在约 8、7、8 秒后断开。

更新已运行的服务时用 `daemon-reload` 载入顺序，直接重启该服务会执行停止 ADSP 的检查。

```sh
install -Dm755 raphael/stop-adsp /usr/local/libexec/raphael74-stop-adsp
install -Dm644 raphael/raphael74-shutdown-order.service /etc/systemd/system/raphael74-shutdown-order.service
systemctl daemon-reload
systemctl enable --now raphael74-shutdown-order.service
```

### 首屏与控制台字体

小 Tux 首屏与 U-Boot 菜单共用 JetBrains Mono v2.304 Regular 的 16×32 ASCII 点阵，输出附带 `FONT-LICENSE.txt`。首屏生成器只接受已验证布局的 64 MiB 原机 logo 备份，SHA-256 为 `ddf4084aa073549d5a9f26717f3e32abcb48389218b43bc053056288b6d6e9b8`。以下命令在工作站生成新文件。先按[字体准备说明](boot.md#自建-u-boot-临时直启-debian)导出 `JETBRAINS_TTF`，logo 和控制台字体命令会直接读取 TTF。若要安装 logo，需另行核对设备、logo 分区及候选摘要。[字体上游](https://github.com/JetBrains/JetBrainsMono/tree/v2.304) · [字体许可](font/OFL.txt)

```sh
scripts/raphael-boot-art logo "$ORIGINAL_LOGO" /tmp/raphael-menu-logo.img
sha256sum /tmp/raphael-menu-logo.img
```

生成 Debian 控制台字体时，使用工作站 `console-setup-linux` 提供的基底字体：

```sh
scripts/raphael-boot-art tty-font /usr/share/consolefonts/Lat15-Terminus32x16.psf.gz /tmp/raphael-16x32.psf
```

把生成文件复制到手机的 `/tmp` 后，以 root 执行：

```sh
apt-get install --no-install-recommends kbd
install -Dm 0644 /tmp/raphael-16x32.psf /usr/local/share/consolefonts/raphael-16x32.psf
setfont -C /dev/tty1 /usr/local/share/consolefonts/raphael-16x32.psf
install -d /etc/systemd/system/getty@tty1.service.d
printf '%s\n' '[Service]' 'ExecStartPre=-/usr/bin/setfont -C /dev/tty1 /usr/local/share/consolefonts/raphael-16x32.psf' > /etc/systemd/system/getty@tty1.service.d/raphael-font.conf
systemctl daemon-reload
stty -F /dev/tty1 size   # 73 行、67 列
```

## Debian 服务器优化记录

Wi-Fi 关闭省电后通过 wlan0 访问网关 3/3。PM8150 RTC 的 `hctosys` 为 1，系统注册了 28 个热区。

### USB 重连

在此前接线的三次普通重启中，USB 于 18.8–21.9 秒重新枚举，SSH 于 26.3–29.4 秒恢复。USB NCM 手机端地址为 `172.16.42.1`。现有 Debian 使用 `usb-ncm.service` 启动 gadget，NetworkManager 的 `USB-NCM` 连接负责手机端地址。在采用这一布局的手机上，从仓库根目录安装新版脚本。下次开机时，脚本在关联 NCM 功能与 USB 配置前，按本机 machine-id 派生主机端和设备端各自的固定 MAC。

```sh
install -Dm755 raphael/setup-usb-ncm /usr/local/sbin/setup-usb-ncm.sh
```

维护机的 NetworkManager 配置文件使用 `[connection]` 下的 `autoconnect=true`。旧文件写作 `yes` 时，重新加载会报告布尔值无效。修改后可用 `nmcli connection load /etc/NetworkManager/system-connections/USB-NCM.nmconnection` 重读，并用 `nmcli -g connection.autoconnect connection show USB-NCM` 核对。

在使用 systemd-networkd 的 **Linux 工作站**从仓库根目录执行一次。网卡重新枚举时，networkd 将分配 `172.16.42.2/30`。

```sh
sudo install -m644 network/25-raphael-usb.network /etc/systemd/network/
sudo networkctl reload
```

手动配置时，用 `ip -br link` 找到此次枚举的接口，将接口名赋给 `USB_IF`，再执行：

```sh
sudo ip link set dev "$USB_IF" up
sudo ip address replace 172.16.42.2/30 dev "$USB_IF"
ip route get 172.16.42.1
ssh "$ADMIN@172.16.42.1"
```

`ADMIN` 为手机上已授权的账号。[工作站配置](../network/25-raphael-usb.network)匹配实测的 `cdc_ncm`、`ID_VENDOR=xiaomi-raphael` 和 `ID_MODEL=NCM`。`networkctl status "$USB_IF"` 可核对实际使用的配置文件和地址。

### TUN 隧道

手机独立网络命名空间中的临时 TUN 通过了 32、512、1,400 字节的 IPv4/UDP 双向逐字节比对。另用 OpenSSH 在手机的两个隔离网络命名空间之间建立加密 TUN，两侧路由均指向隧道，两方向各 3 个 1,200 字节 ICMP 负载全部收到。

### 扬声器音量与板载双麦

在手机 Debian 的仓库根目录以 root 执行。沿用上文的 raphael-feedback 服务。板载播放经 TFA9874，软件音量作用于 `raphael_speaker` PCM，最大增益为 0 dB。播放提示音或 WAV 时，程序会打开扬声器路由，结束后恢复。引用原始 `hw:` 设备的应用会直接使用硬件 PCM。

```sh
apt-get install --no-install-recommends python3 alsa-utils util-linux
install -Dm644 raphael/70-raphael-speaker.conf /etc/alsa/conf.d/70-raphael-speaker.conf
install -Dm755 raphael/feedback.py /usr/local/libexec/raphael-feedback
install -Dm755 raphael/volume-keys.py /usr/local/libexec/raphael-volume-keys
install -Dm644 raphael/raphael-volume-keys.service /etc/systemd/system/raphael-volume-keys.service
install -Dm755 raphael/record-mics /usr/local/bin/raphael-record-mics
install -Dm755 raphael/recover-audio /usr/local/libexec/raphael-recover-audio
install -Dm644 raphael/raphael-audio-recovery.service /etc/systemd/system/raphael-audio-recovery.service
systemctl daemon-reload
systemctl enable --now raphael-audio-recovery.service
systemctl restart raphael-feedback
systemctl enable --now raphael-volume-keys
raphael-record-mics 5 > /tmp/raphael-mics.wav
/usr/local/libexec/raphael-feedback play /tmp/raphael-mics.wav
amixer -c Raphael sget 'Raphael Speaker'
```

实测实体音量减将扬声器控件从 20 降至 18，重启后仍为 18。板载双麦使用原厂 `handset-mic` 的 ADC3、ADC1，经 SLIMbus TX0/TX1 录制 48 kHz 双声道。三次普通启动均录满 5 秒，两路均拾到 750/1250 Hz 测试音，无削波，测试后混音控件已还原。

若开机后没有声卡，先核对[现役 Q6 模块及启动条件](hardware.md#q6-声卡修复)。

[恢复服务](raphael-audio-recovery.service)在缺卡且 GLINK 超时时检查 SLIMbus QMI `-110` 或 ADSP 事件超时伴随 codec DAI 缺失，每轮开机最多[重启一次 ADSP](recover-audio)。不要卸载失败的 `slim_qcom_ngd_ctrl`，曾触发 `ida_free` 警告。

- **有声卡但静音。** 曾在两个 ADC 已上电、PCM 为 RUNNING 时录得双路全零。用已知声源录音，执行 `ffmpeg -hide_banner -i /tmp/raphael-mics.wav -af astats -f null -` 检查左右声道峰值。两路均为 `-inf` 时保留该轮录音、混音控件和内核日志。

### 无桌面蓝牙音频

在手机 Debian 的仓库根目录以 root 执行。脚本创建专用账号，启用其用户管理器的开机驻留，WirePlumber 仅管理蓝牙音频。通过 `bluetoothctl` 配对自己的耳机后，用该账号的 `wpctl status -n` 查看实际播放及通话节点。

```sh
apt-get install --no-install-recommends bluez pipewire wireplumber libspa-0.2-bluetooth pipewire-bin dbus-user-session rtkit
raphael/setup-btaudio
bluetoothctl show
uid=$(id -u raphael-btaudio)
runuser -u raphael-btaudio -- env XDG_RUNTIME_DIR="/run/user/$uid" \
    DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$uid/bus" wpctl status -n
```

| AirPods Pro 模式 | R1 实测 |
|---|---|
| `a2dp-sink`（SBC） | 左右声道链路均活动，佩戴者听到提示音。 |
| `headset-head-unit-cvsd`（窄带） | 约 16 秒采样中有 156,452 个非零样本，峰值 4,914。另录 10 秒短句，经 A2DP 回放后可辨认。 |
| `headset-head-unit`（mSBC 宽带） | 已复现两次全零。最近一次耳机保持连接，255,289 个样本全零。通话可选 CVSD。 |

**RTKit 按需启用。** 普通调度已通过播放与窄带录音。若高负载通话出现掉音，可对 `raphael-btaudio` 临时放行 `org.freedesktop.RealtimeKit1.acquire-real-time` 和 `org.freedesktop.RealtimeKit1.acquire-high-priority`，重启该账号的 PipeWire、WirePlumber，在相同负载下比较后决定是否保留。

R1 在 A2DP 实播时，两项 `pkcheck` 均返回 0，两个服务各有一条 `data-loop.0` 获得 `SCHED_RR` 优先级 20。撤回规则并重启服务后，两项检查均返回 1，线程恢复普通调度（TS）。用 `ps -L -u raphael-btaudio -o pid,tid,cls,rtprio,ni,comm` 与 `journalctl -b -u rtkit-daemon -o cat` 对照相同线程 ID。本次只测了授权和调度，延迟与掉音改善仍需测量。
