# cmi 的 Fedora Server 配置与维护

本页适用于已能启动 Fedora Server 45 的 J2。首次安装和内核升级见[机型手册](README.md)，板级驱动问题见[硬件调试](hardware.md)，历史实测见[迁移验收](validation.md)。

- 网络与显示见[服务器设置](../docs/server-profile.md)和[容器网络与音频](#容器网络声音与媒体实现)。
- 音频见[蓝牙耳机](#fedora-server-的蓝牙耳机)和[板载声卡配置](#alsa-ucm-声卡配置)。
- 软件维护见[媒体 RPM](#fedora-原生构建-cmi-ffmpeg)、[软件审查](#cmi-fedora-软件审查)和[根盘精简](#cmi-j2-根盘精简)。

## Fedora Server 的蓝牙耳机

在已能通过 `bluetoothctl show` 看到板载控制器的 J2 上，Fedora Server 45 的 root SSH 会话默认没有 PipeWire 音频服务。为无桌面的服务器创建独立的蓝牙音频服务账号，让用户管理器在开机时运行。WirePlumber 配置只装入该账号的主目录，内置扬声器继续由现有 ALSA 服务管理。配置依据见 [WirePlumber 的无桌面蓝牙说明](https://pipewire.pages.freedesktop.org/wireplumber/daemon/configuration/bluetooth.html)。

以下命令从仓库根目录以 root 执行。需要 `bluez`、`pipewire`、`wireplumber` 和 `pipewire-utils`。先检查 `getent passwd cmi-btaudio`，下例的 `useradd` 用于首次创建专用账号。耳机通话还需要与运行内核配套的 RFCOMM 模块；缺失时 BlueZ 会报告 `RFCOMM server failed … Protocol not supported`。模块清单包含 `net/bluetooth/rfcomm/rfcomm.ko`，在已有系统补装同版签名模块后先执行 `depmod -a "$(uname -r)"`。

```sh
modprobe rfcomm
useradd --system --user-group --create-home --home-dir /home/cmi-btaudio \
  --shell /usr/sbin/nologin cmi-btaudio
bt_home=/home/cmi-btaudio
install -d -o cmi-btaudio -g cmi-btaudio -m700 "$bt_home/.config" \
  "$bt_home/.config/wireplumber" "$bt_home/.config/wireplumber/wireplumber.conf.d"
install -o cmi-btaudio -g cmi-btaudio -m600 cmi/90-cmi-bluetooth-audio.conf \
  "$bt_home/.config/wireplumber/wireplumber.conf.d/"
restorecon -RF "$bt_home"
loginctl enable-linger cmi-btaudio
systemctl start "user@$(id -u cmi-btaudio).service"
systemctl --user --machine=cmi-btaudio@.host enable --now pipewire.service wireplumber.service
bluetoothctl show
```

检查本机已注册 Audio Source、Audio Sink 和 Handsfree Audio Gateway。配对指定耳机后，以音频服务账号查看输出节点；`wpctl status -n` 会列出已连接耳机的 `bluez_output` 名称。以下函数也可用于 `bt_audio pw-play --target "$sink" sample.wav`，其中 `sink` 取自实际列表，样片须对服务账号可读。

```sh
bt_audio() {
  bt_runtime=/run/user/$(id -u cmi-btaudio)
  runuser -u cmi-btaudio -- env XDG_RUNTIME_DIR="$bt_runtime" \
    DBUS_SESSION_BUS_ADDRESS="unix:path=$bt_runtime/bus" "$@"
}
bt_audio wpctl status -n
```

**J2 实测。** AirPods Pro 完成绑定，AAC 立体声播放两轮交替样片，左右耳听辨通过。切换到 HFP/mSBC 后，实际耳机输入节点进入运行状态；16 kHz 单声道连续采集 24 秒，取得非零电平。首次切换期间出现过蓝牙传输错误，第二轮稳定采样窗口未再记录同类错误。测试结束恢复 AAC 播放。内置麦克风的独立验证见[双麦初次启用](hardware.md#双麦初次启用)。

## ALSA UCM 声卡配置

Fedora 的 `alsa-ucm` 提供了 SM8250 RB5 的配置。J2 使用独立的[声卡匹配文件](ucm2/conf.d/sm8250/cmi-speakers.conf)和 [HiFi 配置](ucm2/Qualcomm/cmi/HiFi.conf)，由板级文件生成器安装。已有根盘在仓库根目录以 root 执行以下命令。保留 `cmi-speakers.service` 设置的路由和现有音量。

```sh
for profile in Qualcomm/cmi/HiFi.conf conf.d/sm8250/cmi-speakers.conf; do
    install -Dm644 "cmi/ucm2/$profile" "/usr/share/alsa/ucm2/$profile"
    restorecon "/usr/share/alsa/ucm2/$profile"
done
```

J2 实测通过 ALSA UCM API 激活 `HiFi`，同时启用 `Speaker` 与 `Mic`，在同一进程打开返回的播放 PCM 0 和采集 PCM 2。双麦均在 48 kHz 双声道采样中按顺序收到 750 Hz、1250 Hz 测试音。使用临时状态文件保存、恢复，两个命令均正常退出且标准错误为空。

## 容器网络、声音与媒体实现

**TUN 虚拟网卡。** cmi 7.3.7 将 TUN 编译为模块。当前源码构建的[模块清单](targets)包含 `drivers/net/tun.ko`。已有系统可用 `modinfo -n tun` 检查安装路径；缺失时补装与运行内核同批构建、签名的模块，执行 `depmod -a "$(uname -r)"` 和 `modprobe tun`。维护机的 `/dev/net/tun` 已通过隔离网络命名空间内的 UDP 双向收发测试，并在 `/etc/modules-load.d/cmi-tun.conf` 中配置了 `tun` 以便开机加载。代理应用的路由和实际连接需在其运行环境中另行验证。

**Fedora 的 v2rayA TUN 与 DNS。** J2 上的 v2rayA 2.5.17 能建立 `tun0` 并转发 TCP，但早期 7.3.7 配置未启用 `CONFIG_NFT_REDIR`，其 nftables DNS 重定向规则安装失败。当前配置将该选项设为模块，并在模块清单中增加 `net/netfilter/nft_redir.ko`。已有 7.3.7 系统使用同版签名模块，安装后执行 `depmod -a 7.3.7`；可用 `modinfo -n nft_redir` 确认路径。实测 nftables 首次创建 redirect 规则时可按需加载。

实机测试使用独立网络命名空间的 Podman 容器、`/dev/net/tun`、`NET_ADMIN` 和本地测试节点。通过应用 API 启用 TUN 自动路由后，表 2020 指向 `tun0`，DNS 重定向规则生效，经代理的 HTTP 内容与 UDP 53 查询的应答均符合预期。停用代理后，`tun0` 和通向表 2020 的策略规则均已撤销。此测试使用 Fedora 的 Netavark 后端，原 CNI 容器及个人节点需按实际部署另验。[上游镜像和网络模式说明](https://github.com/v2rayA/v2rayA)

**无线地址。** 迁移到 Fedora 时，维护机沿用了指定 Wi-Fi 连接原有的 DHCP 客户端标识和地址偏好。新装系统默认由 DHCP 服务器分配地址。NetworkManager 1.58.1 重连时抓到 DHCPREQUEST 在选项 50 申请 `.121`，DHCPACK 返回同一地址，网关测试 3/3。[地址偏好脚本](nm-dhcp-hint)供使用内部 DHCP 后端的同版本系统选用。将其装为 `/etc/NetworkManager/dispatcher.d/91-cmi-dhcp-hint`（root 属主，0755），在 `/etc/cmi-dhcp-hints/` 创建以所选连接 UUID 命名的空文件。在已启用的 wlan0 连接上，脚本取当前租约 IPv4 地址的前三段，将末段固定为 121。若该地址在租约子网内，且与网关、网络地址及广播地址均不同，脚本会在识别出预期的租约缓存时为下次连接写入该地址。最终租约由 DHCP 服务器决定。它依赖此版本的内部租约缓存格式，升级 NetworkManager 后应再次抓包验证。

**关机画面。** [关机显示程序](shutdown-screen)和[systemd 单元](cmi-shutdown-screen.service)使用正在运行的 cmi framebuffer。将程序装到 `/usr/local/libexec/cmi-shutdown-screen`，将 U-Boot 美术工具生成的 `fit/tux.ppm` 和 `fit/COPYING-logo` 装到 `/usr/local/share/cmi/`，单元装到 `/etc/systemd/system/`。可先执行 `/usr/local/libexec/cmi-shutdown-screen --preview` 显示三秒并恢复 tty，随后用 `systemctl enable cmi-shutdown-screen.service` 启用。图像由 Linux 的 Tux SVG 按 432×528 像素直接渲染。原作者为 Larry Ewing，矢量版由 Garrett LeSage、IFo Hancroft 绘制和整理。

**扬声器和麦克风。** J2 原厂 vendor 同时包含多套音频配置。`/etc/audio_platform_info_intcodec.xml` 和 `/etc/mixer_paths_overlay_static.xml` 中的双功放路径与实机 CS35L41（I²C 地址 0x40、0x42）相符。扬声器使用 `TERT_MI2S_RX`，原厂配置为双声道、`S24_LE`；手持麦克风使用 `TX_CDC_DMA_TX_3`，经过 SoundWire 和 WCD938x 的 ADC。通用 `audio_platform_info.xml` 另列有 WSA 扬声器路径，移植时须核对具体板型。

**开机与关机提示音。** 在有 `cmi-speakers.service` 和 `aplay` 的 Fedora 根盘上，用 `python3 cmi/make-boot-tones.py "$OUT"` 在已有输出目录生成低音量的三声升调和三声降调。将两个 WAV 装到 `/usr/local/share/cmi/`，将 [cmi-boot-tones.service](cmi-boot-tones.service) 装到 `/etc/systemd/system/`，执行 `systemctl daemon-reload` 和 `systemctl enable --now cmi-boot-tones.service`。首次启用会立即播放升调。普通启动时服务等待扬声器路由就绪，重启或关机时在扬声器服务停止前播放降调。早期 RAM 试启动结束时，现场听到 Fedora 关机的降调，随后听到旧系统开机的升调。后来将 Fedora 写为默认后，在[迁移验收](validation.md#fedora-server-迁移验收)记录的拔线冷启动中，Fedora 的关机降调和开机升调均已实听验证。样片格式为 48 kHz、双声道、16 位 PCM。[样片生成脚本](make-boot-tones.py)

**电源插拔音。** 配套的 [cmi_charge](cmi_charge.c) 增加只读 `usb_present` 属性，通过 `/sys/bus/platform/drivers/cmi-charge/*/usb_present` 查看接线状态。用同一套样片生成脚本生成 `plug.wav` 和 `unplug.wav`，装入同一声音目录。将[监测程序](power-tones.py)装到 `/usr/local/libexec/cmi-power-tones.py`，将[服务](cmi-power-tones.service)装到 `/etc/systemd/system/`，执行 `systemctl daemon-reload` 和 `systemctl enable --now cmi-power-tones.service`。监测器用启动时的接线状态建立基线，连续两次读到同一新状态才播放。电量或限充闸门变化本身不会触发声音。

复核时可按以下顺序检查。

1. 查看 `/sys/class/remoteproc/remoteproc*/name` 和同目录的 `state`，确认音频 DSP 进入 `running`。检查 APR 总线是否枚举 Q6ASM、Q6AFE、Q6ADM。
2. 查看两颗功放 I²C 设备的 `driver` 链接、内核探测日志和 `/sys/kernel/debug/asoc/components`。若板级声卡正在等待组件，查看 `/sys/kernel/debug/devices_deferred`。
3. 用 `aplay -l` 确认内置播放 PCM，再用低音量样片验证实际出声。录音另需接通 WCD938x 和采集路由，用 `arecord -l` 及录制样片单独验收。开机、关机和外部电源插拔提示音依赖扬声器路径。

### Fedora 原生构建 cmi-ffmpeg

在 Fedora Server 45 aarch64 构建根安装 `rpm-build`、`redhat-rpm-config` 和 `dnf5-plugins`。将 `FFMPEG_ARCHIVE` 指向已验证上游签名的 FFmpeg 8.1.3 源码 tar.xz，`VMAF_ARCHIVE` 指向 [VMAF v3.2.1 源码](https://github.com/Netflix/vmaf/archive/refs/tags/v3.2.1.tar.gz)。

```bash
top=$(mktemp -d)
mkdir -p "$top/SOURCES" "$top/SPECS"
cp "$FFMPEG_ARCHIVE" "$top/SOURCES/ffmpeg-8.1.3.tar.xz"
cp cmi/ffmpeg-v4l2-nv12.patch cmi/ffmpeg-iris-mux.patch \
   cmi/0001-avcodec-liboapvenc-fix-build-with-openapv-1.1.patch \
   cmi/ffmpeg-codec-choice.diff "$top/SOURCES/"
cp cmi/cmi-ffmpeg.spec "$top/SPECS/"
cp "$VMAF_ARCHIVE" "$top/SOURCES/v3.2.1.tar.gz"
printf '5df7386911bc15fd1ca783132528748d219768ae4fc5f8e0b61184f041648092  %s\n' \
    "$top/SOURCES/v3.2.1.tar.gz" | sha256sum -c - || exit 1
dnf builddep "$top/SPECS/cmi-ffmpeg.spec"
rpmbuild --define "_topdir $top" -ba "$top/SPECS/cmi-ffmpeg.spec"
```

规格使用 Fedora 的 LAME、Xvid、OpenSSL 和本地编译的静态 VMAF 库。

该 RPM 提供 `/usr/bin/cmi-ffmpeg`、指向它的 `/usr/bin/ffmpeg`、`ffprobe` 和 `ffplay`。[Iris 封装补丁](ffmpeg-iris-mux.patch)处理 MP4、MKV 文件头和编码输出缓冲，并为 H.264、HEVC 硬件编码声明板卡支持的 NV12 输入。FFmpeg 库使用 `-cmi` 后缀，与其他程序依赖的发行版库分别管理。更新时使用新构建的 cmi RPM。安装前可用 `dnf5 --assumeno install ./cmi-ffmpeg-版本.aarch64.rpm` 检查替换事务；将示例文件名改为实际产物。

```sh
ffmpeg -i input.mkv -c:v h264_v4l2m2m -b:v 4M -c:a aac output.mp4
ffprobe -v error -show_streams output.mp4
```

## cmi Fedora 软件审查

Fedora Server 通过 tty 和 SSH 提供管理入口。NetworkManager 使用 wpa_supplicant 管理 QCA6390 的认证、重连、DHCP 和路由，板级服务独立建立 USB NCM 连接，供无线失联时管理。

精简前，维护机上已安装的 RPM 合计约 3.32 GiB。用 `df` 查看共享 userdata 时，已用空间还包括其他根目录、日志、缓存和业务数据。主机没有 GNOME Shell、Plasma、GCC、Clang、rpm-build 或 kernel-devel。保留源 RPM 供独立构建环境使用。

| 组件 | 当前用途和取舍 |
|---|---|
| NetworkManager、Wi-Fi 插件、wpa_supplicant、sshd、firewalld、chronyd | 无线常驻、远程管理、访问控制和校时。模拟卸载 NetworkManager 会影响 84 个包并移除现用 Wi-Fi 插件，应保留。 |
| qcom-firmware、板级固件、ALSA、BlueZ、PipeWire、WirePlumber、Mesa、cmi-ffmpeg | 这些组件分别服务于无线、DSP、提示音、耳机和无桌面硬件加速。LLVM 运行库与 GCC/Clang 工具链用途不同。 |
| Podman、Netavark、nftables | 已验证的 v2rayA 容器网络和 DNS 重定向依赖该路径。容器镜像与主机 RPM 分开统计。 |
| uboot-images-armv8 | Fedora 通用 ARM 镜像集合。当前 U-Boot 实际来自 Android boot 分区。单独模拟删除涉及 1 包、447 MiB。已随下述七包事务移除。 |
| NVIDIA、Intel、AMD 等非本板固件 | AMD、Intel、NVIDIA 的 GPU 固件、Intel NPU 固件和两套 Intel Wi-Fi 固件，共 6 包、228 MiB。需要外接相应设备时应保留其驱动固件。 |
| Cockpit | cockpit.socket 已启用并监听 TCP 9090。纯 SSH 管理时可选关闭该 socket。模拟删除 cockpit 涉及 6 包、约 5 MiB，主要取舍是是否提供 Web 管理。 |
| Fedora 通用 kernel-core 7.2.11、kernel-modules | 正在运行的是板级 7.3.7。模拟删除涉及 4 包、402 MiB。此次未验证内核 RPM 删除脚本、后续更新或恢复流程。 |
| glibc-all-langpacks | 单包约 227 MiB。模拟删除连带 initial-setup、anaconda 等共 68 包，需先确定保留哪些 locale 以及首启流程。 |
| Avahi、ModemManager、smartd、fwupd | 均观察到服务运行。是否需要局域网发现、蜂窝、磁盘监测和固件管理取决于部署；运行状态本身不足以判定可删除。 |

审查读取了已安装软件、systemd 状态、监听端口、文件系统占用及设备驱动，用 DNF 的 --cacheonly、--assumeno 分组模拟卸载。所列空间为各自事务的估算，不能简单相加。

## cmi J2 根盘精简

[fedora-slim](fedora-slim) 在已配置根标记的 Fedora 45 aarch64 系统内运行，维护七个可移除包的清单。默认检查已安装的子集，并用 RPM 验证反向依赖。以下命令从仓库根目录执行，`apply` 由 root 运行，在 DNF 列出事务后确认。若包含所列包之外的移除项，请在 DNF 提示时取消。七项都已移除时再次执行会直接返回。

```sh
cmi/fedora-slim check
cmi/fedora-slim apply
```

实机移除通用 U-Boot 镜像与六个外设固件包，RPM 安装大小合计减少约 675 MiB。J2 从 boot 分区启动，QCA6390、高通蓝牙和板级覆盖目录中使用的固件及链接目标均已核对。复测覆盖无线网关、USB SSH、蓝牙上电、播放和录音设备注册、FD650 离屏绘制，以及 H.264 和 HEVC 各 16 帧的软硬解摘要比对。容器检查覆盖 Netavark 与 TUN 节点。

**精简版根盘。** 同机候选从已验证的 Fedora Server 45-1.4 aarch64 官方根卷重建，按实机清单补齐经 Fedora 验签的发行包和对应的自建 cmi-ffmpeg，叠加现用签名模块、板级程序及固件。已核对候选根盘的 RPM 清单与实机一致，板级普通文件的内容与留档一致。已核对 initramfs 的 UUID 与子目录条件、SELinux 标签和 systemd 服务；压缩件解开后与原始 ext4 逐字节一致，并通过只读 e2fsck。这份 slim-r1 根盘已通过离线验收，尚未写入维护机。现用账号、无线凭据和业务容器数据仍在维护机原卷上。整卷恢复前先将所需数据另行备份，并在镜像工作副本中配置管理员，启动后再设置自己的无线连接。

### 已精简实机的复核与缓存占用

在工作站从仓库根目录运行以下命令。`cmi` 为已配置的 SSH 别名，`BUNDLE` 指向解开的同机恢复包。脚本从手机的 RPM 数据库生成按 C locale 排序的清单，比较包名、版本、发行号和架构。

```sh
ssh cmi 'bash -s -- manifest' < cmi/fedora-slim > live-rpms.txt &&
cmp live-rpms.txt "$BUNDLE/packages.txt"
```

实机清单比对通过。维护机在 PackageKit 空闲时清除其仓库索引，回收约 88 MiB。PackageKit 可在下次查询时重建索引。同样的维护操作可在 J2 以 root 执行 `cmi/fedora-slim clean-packagekit`。该命令要求 PackageKit 空闲，清理期间临时阻止其启动；遇到额外挂载、其他缓存目录或 RPM 文件会退出。清理范围限于 PackageKit 的缓存，DNF 离线索引和系统日志可继续使用。清理后 NetworkManager 和 sshd 均为 active，systemd 失败服务数为 0。
