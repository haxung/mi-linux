# raphael 上的 Debian 服务器

Redmi K20 Pro 维护机运行 Debian 13.8，默认内核为 Linux `7.4.0-raphael-r2`。按住音量减打开 U-Boot 菜单，可选择 `Debian 7.4.0-r2-sdam-rw` 或 `Debian 7.3.7-raphael-r1`。此前的 RAM 候选通过 Wi-Fi、Vulkan 和 1080p30 视频测试。[操作前准备与原厂恢复](../docs/preparation-and-recovery.md)

**适用范围。** 以下流程假定 userdata 已有可启动的 Debian 子目录根。原厂 Android 首装尚未验收。固件和 initrd 由读者在本地准备，U-Boot 菜单点阵由[上游字体](boot.md#自建-u-boot-临时直启-debian)生成。现役 7.4.0 的声卡修复依赖定制 boot，见 [7.4.0 构建与验证](../docs/linux-7.4.md)。

| 起点 | 阅读顺序 |
|---|---|
| 维护现役 7.4.0 | [启动布局](#debian-启动布局与内核包) → [RTC](hardware.md#740-r2-原生-rtc-修复) → [Q6 提前加载](hardware.md#q6-声卡修复) |
| 从源码制作 7.3.7-raphael-r2 | [准备输入](boot.md) → [双入口构建](boot.md#构建并保留两个内核入口) → [RAM 验收](boot.md#从-ram-试启动与验收) |
| 已有 7.3.7-raphael-r1 和历史候选包 | [校验归档](boot.md#校验候选内核包) → [准备文件](boot.md#准备-737-raphael-r2-试启动) → [单入口试验](boot.md#历史候选包单入口示例) |
| 配置服务与排障 | [开关机与电源](debian.md#debian-开关机画面声音与电源插拔) · [关机采集](debian.md#关机采集与服务顺序) · [USB 重连](debian.md#usb-重连) |

## Debian 启动布局与内核包

先用 `findmnt -no SOURCE,FSROOT /` 和 `cat /proc/cmdline` 核对本机布局。维护机的 Debian 根在 userdata 子目录。曾检查的上游 `rootfs.img` 自带 GPT，直接写入 userdata 会覆盖现有布局。[Debian 根盘上游](https://github.com/GavinLiuOnline/xiaomi_raphael_build_rootfs)

| 位置 | 当前布局及回退所需文件 |
|---|---|
| `boot` | Android boot v0 封装的 U-Boot，默认启动 7.4.0，菜单可选 7.3.7。工作站另有升级前的完整 128 MiB 分区备份。 |
| `vendor` | 7.4.0 使用 `/linux-7.4.0/linux.efi`、`/linux-7.4.0/raphael.dtb` 和 `/sdam74rw/initrd.img`。原 `/linux-7.4.0/initrd.img` 仅作离线重建输入。7.3.7 使用 `/trial737/drmva01.efi`、`/trial737/venus01.dtb` 和 `/debian13trial/initrd.img`。 |
| `userdata` | 根为 `/var/lib/raphael-debian-trial/root`，内含板级固件、服务及 `/lib/modules/` 下的 `7.4.0-raphael-r2`、`7.3.7-raphael-r1`。U-Boot 按 GPT 分区名找到 userdata 并传递该卷的 UUID，initrd 根据 `boot=raphaeltrial` 切根。 |

### 版本与回退

| 版本 | 用途 | 验收边界 |
|---|---|---|
| 7.4.0-raphael-r2 | 现役默认入口 | [RTC 偏移读写](hardware.md#原生读写验收)和 [Q6 声卡枚举](hardware.md#q6-声卡修复)通过普通重启和拔线冷启动，录音质量待复测 |
| 7.3.7-raphael-r1 | 菜单回退入口 | 保留原 boot、vendor 文件、根盘模块及固件，见[恢复步骤](boot.md#写为默认及恢复) |
| 7.3.7-raphael-r2 | [公开源码基线](boot.md#公开源码基线)和历史候选包 | 已完成离线构建与包校验，候选 initrd 待 RAM 试启动 |

## 待办与验收

| 状态 | 项目 | 下次如何验收 |
|---|---|---|
| 已复现 | AirPods Pro 的 mSBC 宽带麦克风采样全零。A2DP 播放和 CVSD 窄带采集已通过。 | 固定耳机和声源，切换 CVSD、mSBC，定位宽带模式从哪里开始输出全零，修复后复测采样和语音回听。[蓝牙音频](debian.md#无桌面蓝牙音频) |
| 部分可用 | Sensor Core 已注册，固件写入 `temp.json` 仍被拒绝。 | 验证传感器能否持续输出随动作变化的读数，记录写请求对采样的影响。[传感器注册表](hardware.md#传感器注册表) |
| 待实机验收 | 电池 40% / 80% 限充循环。 | 已有 18 次在 80% 请求暂停 USB 输入的日志，另有 6 次在同一服务运行期间先暂停、后恢复；恢复日志未记录电量。需连续记录上下阈值、电池净电流和充电状态。 |
| 待部署验收 | 原厂 Android 首装 Debian。 | 首装验证根盘、initrd、首次登录和恢复。 |
| 拔线冷启动通过 | 7.4.0 默认入口已启用原生 RTC 偏移读写。 | 后续更换 initrd 时复核 [SDAM 长度和离线时间](hardware.md#740-r2-原生-rtc-修复)。 |
| 冷启动通过 | 跳过 Q6 版本查询后首次启动即注册声卡。 | 更换 boot 或 initrd 后复核[补丁参数](hardware.md#q6-声卡修复)和[播放与录音](debian.md#扬声器音量与板载双麦)。 |
| 已调整 | 7.4.0 关机时先保存 ALSA 状态，有声卡或 SLIMbus 设备时跳过提前停止 ADSP。 | 拔线关机时核对 Tux 到黑屏的时间。[关机采集脚本](observe-shutdown) |

SIM 蜂窝数据按当前范围跳过。

旧版 `7.3.7-raphael-r1` 冷启动还验证了 USB SSH、子目录根挂载、KASLR、四个远程处理器、无线网关和 [Vulkan](check-vulkan) 四帧输出。

## 日常维护

- [Debian 服务与网络](debian.md)涵盖屏幕、按键、关机顺序、USB、扬声器与蓝牙音频。
- [硬件修复与验证](hardware.md)涵盖 RTC、Q6、传感器、图形和视频。
- [通用服务器设置](../docs/server-profile.md)和[冷启动诊断](../skills/phone-coldboot-diagnosis/SKILL.md)适用于两台设备。
