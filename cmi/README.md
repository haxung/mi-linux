# 小米 10 Pro（cmi J2）上的 Fedora Server

国行 J2 维护机当前从 Android boot v2 启动 U-Boot 和 Linux 7.4.0 #3 IPsec 修复版，进入 Fedora Server 45 文本控制台，可通过 USB SSH 和 Wi-Fi 管理。[实机功能与已知问题](#当前保留版)

**版本范围。** 首装流程使用 7.3.7，现役内核的移植补丁和构建入口见 [Linux 7.4.0](../docs/linux-7.4.md)。仓库没有通用 Fedora 刷机包，从干净检出到完整首刷尚待实机验证。

| 起点 | 操作入口 |
|---|---|
| 已取得同机恢复包 | [校验镜像、设置管理员与首次登录](use-image.md) |
| 从 Android 首装 | [准备工具和离机备份](../docs/preparation-and-recovery.md) → [制作镜像](boot.md#制作镜像) → [设置管理员](use-image.md#在写盘前设置管理员) |
| 已运行 Fedora | [软件更新](boot.md#软件更新和增编模块) · [升级与回退](boot.md#已有-linux-的升级与模块回退) · [启动后检查](#启动后检查)。沿用现有 userdata |
| 排查硬件或服务 | [Fedora 配置](fedora.md) · [板级补丁与外设](hardware.md) · [迁移验收记录](validation.md) |

## 启动和恢复架构

| 层次 | 当前实现 | 维护时的边界 |
|---|---|---|
| 原厂 ABL 与 boot | ABL 接受 Android v2，按机型选 Kona DTB 并应用原厂 overlay 24，再把控制权交给 U-Boot。 | 只在国行小米 10 Pro J2 验证。Linux 设备树与 U-Boot 自己用于读键、绘图的控制设备树分别维护。 |
| U-Boot 与 FIT | 菜单轮询实体音量减，支持默认启动、手选 Fedora、重启和关机。引导时停止 watchdog，从 FIT 取 Image 和 initramfs，通过 booti 交接。 | Fedora 用户空间的软件包更新不会替换 boot 分区中的 U-Boot 或内核。 |
| initramfs 与根盘 | [Fedora init](fedora-init.in) 加载 UFS，固定等待 `/dev/sda34`，核对 `PARTNAME=userdata` 和文件系统 UUID，挂载其 ext4，校验 Fedora 子目录根标记、系统身份及 systemd 后切根。 | 量产 Android 底包、Fedora 官方 ARM 磁盘镜像都不能直接提供本机的根标记、签名模块和板级固件。 |
| Fedora 用户空间 | systemd 多用户文本目标，SELinux Enforcing。NetworkManager 管理无线，板级服务建立 USB NCM。7.4.0 #3 和新建根盘使用标准版本模块目录。早期 7.3.7 音频试验另有专用模块树。GPU 使用原厂 ZAP，视频和音频 DSP 各有配套固件。 | 同为 7.3.7 的两套模块也可能有不同签名或 build ID。备份 boot、配套模块、固件和服务；个人根盘另行备份。 |

## 启动后检查

进入 Fedora 后先[核对根挂载、登录与网络](use-image.md#确认试启动结果并设为默认)。下列检查在手机上运行，应以本次实际内核配置为准。

### fs-verity 与 ALSA 序列器

公开配置内建 `CONFIG_FS_VERITY=y`，未启用 fs-verity 内置签名验证。已有系统需要启动新内核。ext4 还要求目标卷具有 `verity` 特性，更新内核不会修改卷特性，也不会自动保护已有文件。试启动后可在 Fedora 只读检查内核和根卷，已开启该卷特性时，第二条命令的输出包含独立的 `verity` 字段。

```sh
zgrep '^CONFIG_FS_VERITY=y$' /proc/config.gz
sudo env LC_ALL=C tune2fs -l "$(findmnt -nro SOURCE --nofsroot /)" | grep '^Filesystem features:'
```

试启动后用以下命令验收，`aconnect` 由 `alsa-utils` 提供。

```sh
sudo depmod -a "$(uname -r)"
sudo modprobe snd_seq
test -c /dev/snd/seq && aconnect -l
```

### IPsec

公开配置将 XFRM 用户空间接口和 IPv4、IPv6 的 ESP 支持编入内核。试启动后运行以下命令，确认三个选项均为 `y`。在手机的仓库根目录运行 [check-ipsec](check-ipsec) 可继续测试双栈 ESP。需 root、iproute2、iputils、OpenSSL 和可读的 /proc/config.gz。脚本创建两个临时网络命名空间和一次性密钥，退出时清理命名空间。密钥经标准输入交给 ip，不记录到日志。测试不涉及外部 VPN 或 IKE。

```sh
zgrep -E '^CONFIG_(XFRM_USER|INET_ESP|INET6_ESP)=y$' /proc/config.gz
sudo cmi/check-ipsec
```

## 无线和服务器软件

按[服务器无线配置](../docs/server-profile.md#长期无线连接)设置 Wi-Fi 省电和自动重连。Fedora 根盘的软件取舍、七包卸载事务、PackageKit 缓存清理和实机复核见[cmi Fedora 软件审查](fedora.md#cmi-fedora-软件审查)。

## 当前保留版

**小米 10 Pro 国行 J2 · Fedora Server 45 aarch64 · Linux 7.4.0 #3 IPsec 修复版 · Adreno 650**。默认启动进入 Fedora 文本控制台。以下硬件功能记录沿用 7.3.7 的验收，7.4.0 的复测范围见默认 boot 段。完整恢复镜像绑定本机根卷，仅供同机维护。

**当前安装状态。** 维护机继续使用精简后的原 Fedora 根目录，已安装的 RPM 清单与 slim-r1 一致。另建的 slim-r1 根盘已通过离线校验，尚未写入手机或从该根盘冷启动。

**默认 boot。** 音量减菜单显示 `Fedora Server 7.4.0` 和 `Fedora Server 7.3.7`，倒计时自动启动 7.4.0。7.4.0 仅保留 IPsec 修复版。用 `uname -v` 核对构建号 `#3`。该版沿用原 U-Boot 和设备树，内核构建 ID 为 `f24018bc4b65675d16ee8c303a3ceca52bfef5d4`。写入后按镜像长度读回 126,930,944 字节，与候选镜像逐字节一致，SHA-256 为 `305606a33b5e79e361ba4309edb2e1c2a520693873798133f1c94df27d4da5d7`。仅在同一台维护机上执行 `sudo head -c 126930944 /dev/disk/by-partlabel/boot | sha256sum` 比对。

**IPsec 验收。** Fastboot RAM 试启动、写入后的普通重启和拔线冷启动均核对了内核构建 ID、173 个签名模块和[三个内建选项](#ipsec)。在手机上的两个临时网络命名空间之间用 veth 测试 ESP 传输模式，使用 AES-GCM 和手动配置的安全关联。IPv4、IPv6 各发出 3 个 ping 请求，均收到 3 个应答，两端双向 ESP 报文计数均增长。此次未测试外部 VPN 对端或 IKE 协商。开启 `verity` 的 userdata 根卷可正常读写，受保护的测试文件拒绝写入。ALSA 序列器、USB SSH、屏幕、音量键、扬声器和 Docker 服务正常，无线网关 3/3 可达。冷启动后蓝牙已上电，SELinux Enforcing，无失败的 systemd 单元。

**根卷 verity。** 在 7.4.0 下用 e2fsprogs 1.47.4 在线开启了维护机 userdata 卷的 `verity` 特性。根卷上的临时文件成功启用保护、读取摘要并拒绝写入，重新打开后内容一致。普通文件仍可追加写入，抽查的六个已有文件摘要不变。开启后的启动验证见上方 IPsec 验收。保留的 7.3.7 未编入 fs-verity，不能依赖它读取受保护文件，其启动兼容性尚未复测。

### 7.3.7 硬件验收摘要

下表记录早期 7.3.7 的实测结果。对应的驱动版本见[早期模块记录](validation.md#早期根盘模块)。

| 功能 | J2 实测范围 |
|---|---|
| 引导、屏幕与实体键 | 默认普通重启进入 Fedora tty1，SELinux Enforcing。Fedora 菜单版已实测居中 Hold / Release VOL− 提示、松键进菜单、音量键上下、电源键确认。菜单移动后两路功放增益保持原值。系统内音量键可同时调节双功放，电源键短按亮熄屏，闲置约 15 秒熄屏。 |
| 网络与容器 | USB NCM SSH、QCA6390 Wi-Fi 自动重连、无线网关连通。关闭 Wi-Fi 省电后，重连仍能取得 DHCP 租约。Podman Netavark 中的 v2rayA 2.5.17 实测 TUN 自动路由、HTTP 代理和 UDP DNS 重定向。 |
| 板载声音 | 双扬声器分端出声。较早的 Fedora 默认版在一次拔线关机、手动开机、接线过程中实听到四种提示音。最终双麦路由以 48 kHz 双声道连续录音 20 秒。另一次双音测试中，两路均拾音且无削波。 |
| 蓝牙 | AirPods Pro 配对、AAC 左右声道实听通过；HFP/mSBC 麦克风以 16 kHz 单声道采集 24 秒，有有效信号。首次切换通话模式曾遇传输错误。当前 HCI 模块通过三轮普通重启，六次初始化全部完成，变速应答告警和 UART 帧错误均为零。经典和低功耗蓝牙扫描通过，耳机播放与通话采集记录来自较早版本。 |
| 图形与视频 | Mesa 报告 FD650，EGL/GLES 绘制三角形并读回正确像素，GPU 运行时休眠后可再绘制。Fedora 原生 RPM `cmi-ffmpeg-8.1.3-4.fc45.aarch64` 提供 `ffmpeg` 命令；Iris 硬编 H.264、HEVC 并封装 AAC 音轨，320×240 样本的软硬解逐帧摘要相同。 |
| 时钟、温度与省电 | 维护机在[按本机计数器校准 RTC](hardware.md#fedora-j2-的-rtc-与-soc-温度候选)后，可在网络校时前从 PM8150 RTC 取得系统时间。实测 25 个 SoC 热区和 1 个电池热区。三个 CPU 调频域运行 schedutil，八核均有空闲状态计数增长。充电策略配置为 80% 暂停、50% 恢复，本次保留版尚未实测完整阈值循环。 |

### 已知问题与验收边界

**冷启动复测。** 按[两机验收步骤](../docs/phone-interaction-spec.md#实机验收)拔线关机，开机后核对启动 ID、蓝牙模块 build ID、Wi-Fi 网关和蓝牙上电状态。

- **延迟探测的 10 项设备。** 三轮重启中活动 SPMI 控制器均已绑定，剩余项目包括六个 GPIO 稳压器、显示和触摸供电、`regulator-dbb1` 与 `smp2p-npu`。下一步逐个核对依赖与使用方，确定哪些外设受影响。[设备树与节点清单](hardware.md#j2-的-spmi-与霍尔输入)
- **SoundWire 首次录音告警仍可复现。** 单独启用 ADC1 或 ADC4，TX 控制器均报告 `SWR read enable valid mismatch`（`0x200`）。端口号、字长和通道映射已修正；连续采集通过，告警的硬件原因仍未确定。[逐端口验证](hardware.md#j2-双麦录音的端口与通道修正)
- **PSCI 模式切换仍被固件拒绝。** 启动时请求平台协调（PC）模式返回 `-3 / DENIED`。八核可进入已登记的空闲状态，整机仅列出 `s2idle`。集群是否进入更深状态、拔线待机功耗和固件拒绝原因均未证实。
- **关机画面与插线唤醒。** 关机 Tux 服务已正常退出，仍需单独确认画面。USB 全程接入时曾由 CBL 再次唤醒，完全关机后插线启动待测。
- **实体外设。** 用磁铁靠近、移开验证霍尔开关的 `SW_LID` 上报；用蓝牙耳机复测 AAC 播放与 HFP/mSBC 麦克风；用有线耳机检查插拔后的阻抗、类型与实体按键。
- **长期与专项验证。** 当前组合还缺少编译与归档并发长测。早期候选在该负载下曾出现 RCU 停滞或意外重启。Vulkan、受控高温降频、整机深度休眠及 80% 停充、50% 恢复的完整循环也待实测。

构建依据与历次验证分别见 [Fedora 迁移](validation.md#fedora-server-迁移验收)、[RTC 与热区](hardware.md#fedora-j2-的-rtc-与-soc-温度候选)、[GPU 与原厂 ZAP 固件](hardware.md#fedora-j2-的-adreno-650-与启动告警试验)、[音频、QRTR 与蓝牙修正](hardware.md#fedora-j2-的-soundwireqrtr-与蓝牙启动告警)。
