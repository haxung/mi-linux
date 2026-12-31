# 用小米 10 Pro 和 Redmi K20 Pro 搭建 Linux 服务器

> [!WARNING]
> **整卷写入 userdata 会覆盖该分区的全部数据。** cmi 首装时，数据在写入 `userdata.ext4` 这一步就被覆盖。两台设备执行清除用户数据的原厂线刷前，也应先将照片、应用数据和恢复备份保存到电脑或外部介质，并验证备份可读。

本项目将小米 10 Pro 和 Redmi K20 Pro 用作可通过 SSH 管理的 Linux 服务器。仓库提供源码、配置、增量补丁、构建工具和实机记录。读者自行[下载并解压匹配的原厂线刷包](docs/preparation-and-recovery.md#去哪里下载线刷包)，在本地生成所需文件。镜像、固件、模块、字体点阵和个人恢复包均不随仓库分发。[来源与许可](SOURCES.md)

## 现役系统与构建基线

| 机型 | 维护机默认入口 | 菜单回退入口 | 仓库源码构建 |
|---|---|---|---|
| 小米 10 Pro 国行 J2（cmi） | Fedora Server 45 · [7.4.0 #3 IPsec](cmi/README.md#当前保留版) | 7.3.7，根卷启用 verity 后尚未复测 | 7.3.7、7.4.0 |
| Redmi K20 Pro（raphael） | Debian 13.8 · 7.4.0-raphael-r2，含 [RTC](raphael/hardware.md#740-r2-原生-rtc-修复) 和 [Q6](raphael/hardware.md#q6-声卡修复) 修复 | 7.3.7-raphael-r1 | 7.3.7、7.4.0（均为 r2） |

两台维护机的默认入口均已通过普通重启和拔线冷启动。cmi 的同机恢复包 slim-r1 仅通过离线校验。raphael 的 Vulkan 和 1080p30 测试来自此前的 RAM 候选，Q6 修复版已验证声卡枚举。[raphael 验收范围](raphael/README.md#待办与验收)

下方安装示例沿用 7.3.7。[Linux 7.4.0 构建与验证](docs/linux-7.4.md)单列 cmi 的 IPsec 检查和 raphael 的 RTC、Q6 试验。两机的实机记录只对应当时的维护机镜像。

## 选择安装或升级路径

| 设备与起点 | 操作入口 |
|---|---|
| 小米 10 Pro 国行 J2（`cmi`），已取得为这台手机制作的 Fedora 恢复包 | [校验镜像、设置管理员、恢复并首次登录](cmi/use-image.md) |
| cmi J2，准备从 Android 安装 Fedora Server | 公开仓库没有通用 Fedora 刷机包。按[完整 J2 构建说明](cmi/boot.md#制作镜像)制作 Fedora 板级内核、启动镜像和自己的根盘。从干净检出到全功能首刷仍待实机验证。 |
| cmi J2，已运行 Fedora | 日常更新使用 DNF。更换板级内核前先保存配套模块，再[试启动并验证回退](cmi/boot.md#已有-linux-的升级与模块回退)。 |
| Redmi K20 Pro / Mi 9T Pro（`raphael`），准备从 Android 安装 Linux | 从原厂系统首装 Debian 尚待验收。[现有布局与所需组件](raphael/README.md#debian-启动布局与内核包) |
| raphael，已运行 Debian | 更换板级内核时，先核对[启动布局与内核包](raphael/README.md#debian-启动布局与内核包)，保存旧 boot 和它引用的文件，再按[双入口流程](raphael/boot.md#构建并保留两个内核入口)从 RAM 试启动。 |

### 已安装系统的日常维护

| 机型 | 服务与网络 | 硬件与验证 |
|---|---|---|
| [cmi](cmi/README.md) | [Fedora 软件、音频和根盘精简](cmi/fedora.md) | [板级调试](cmi/hardware.md) · [迁移记录](cmi/validation.md) |
| [raphael](raphael/README.md) | [Debian 开关机、USB 和音频](raphael/debian.md) | [RTC、Q6、图形与视频](raphael/hardware.md) |

两机共用[无线、亮屏与耗电设置](docs/server-profile.md)和[按键与电源验收](docs/phone-interaction-spec.md)。

## 刷机前

先按[刷机准备与恢复](docs/preparation-and-recovery.md)核对授权、解锁状态、电量、工作站工具和匹配的原厂线刷包。确认能重新进入 Fastboot 或 recovery，并能按标签、容量和文件系统识别目标分区。

1. 在物理 Fastboot 运行 `fastboot devices`，将目标序列号设为本地环境变量 `ANDROID_SERIAL`，再用 `fastboot -s "$ANDROID_SERIAL" getvar product` 核对代号。相近型号或不同面板需要单独验证。
2. [备份并校验 boot](docs/preparation-and-recovery.md#备份并校验-boot-分区)，离机保存个人文件、待覆盖分区、启动配置和本机校准数据。升级时保留旧内核、模块、initrd 和 DTB。校准、基带身份和密钥分区仅供原设备恢复。

## 启动后如何验收

- **核对内核与根盘。** 通过 USB SSH 执行 `uname -r`、`findmnt -no SOURCE,FSROOT /` 和 `systemctl --failed`，确认实际运行的内核版本、根分区及服务状态。
- **单独验证 Wi-Fi。** 用 `ip -4 route show default dev wlan0` 查看无线网关，再执行 `ping -I wlan0 -c 3 网关地址`，确保测试流量经无线接口发出。
- **分别测试重启与冷启动。** 普通重启后拔掉所有线。两机按住电源键约 3 秒，看到 `Release POWER to shut down` 后松手。确认熄屏，等约 30 秒再按键开机，复核内核和网络。[按键与电源验收](docs/phone-interaction-spec.md)

## 升级板级内核

两机都从 userdata 的 ext4 子目录切根，升级时沿用本机根卷。先离机备份完整 boot 和两个入口依赖的文件。

| 机型 | 启动链 | 回退所需材料 |
|---|---|---|
| cmi | Android boot v2 → U-Boot → FIT → booti，ABL 提供设备树 | 旧 boot、配套签名模块和固件。重建双入口另需原始 Linux boot v2 |
| raphael | Android boot v0 → U-Boot → vendor 上的 EFI、DTB、initrd | 旧 boot、它实际引用的 vendor 文件、模块和固件 |

在 Linux 工作站准备[内核构建依赖](docs/preparation-and-recovery.md#按任务准备工具)以及 curl、tar 和 xz。将 `VERSION` 设为 `7.3.7`，`SOURCE_SHA256` 设为从可信渠道取得的 `linux-7.3.7.tar.xz` 摘要，`BUILD_OUT` 指向仓库外或 `out/` 下尚不存在的绝对路径。

单机操作直接进入下方机型手册。两机一起构建时只运行一次：

```sh
VERSION=7.3.7
scripts/download-build-kernel both "$VERSION" "$SOURCE_SHA256" "$BUILD_OUT"
```

`both` 会分别解包并构建 `cmi-fedora` 和 `raphael`。继续机型手册时跳过重复的下载命令，沿用同一组变量。已有独立干净源树可用 [scripts/build-kernel](scripts/build-kernel)，另支持基础版 `cmi`。`JOBS` 控制并发。保留源码、构建配置、签名材料和回退文件，先从 RAM 验证两个入口，再决定是否切换默认 boot。

- [cmi 升级与回退](cmi/boot.md#已有-linux-的升级与模块回退)
- [raphael 双入口构建](raphael/boot.md#构建并保留两个内核入口)

## 反馈问题

请注明机型、固件、系统与内核模块版本，是普通重启还是拔线冷启动，以及从哪一步开始出现异常。日志通常只需首个错误及其前后几行，保留相对启动时间有助于判断驱动和服务的启动顺序。

公开反馈前，请移除设备序列号、MAC、SSID、IP 地址、分区 UUID、SSH 身份及账号。完整系统日志、会话导出、根盘镜像和分区备份请留在本地。

提交文档改动前，可在仓库根目录运行 [scripts/check-docs](scripts/check-docs)。它用 Git 和 Python 3.8+ 检查相对文件链接与标题锚点，并用 `sh -n`、`bash -n` 检查标注了语言的示例语法。脚本不会运行示例或访问外部链接。

## 风险与许可

这是社区维护的实验性移植。写错机型或分区、写入时断电，都可能导致数据丢失、设备无法启动，甚至需要专业维修。充电、散热、无线和关机行为也可能随硬件及固件而异。请自行评估风险。项目按现状提供，在适用法律允许的范围内不作担保。厂商和上游项目均未为本移植提供官方支持。

项目原创中文文档和标注 MIT 的文件采用 MIT 许可证。复制或分发这些材料或其中的实质性部分时，请保留版权与许可声明。内核驱动、设备树和第三方补丁的署名与许可见各组件说明。[MIT 许可证](LICENSE) · [组件来源与许可](SOURCES.md) · [cmi 设备树参考来源与署名](SOURCES.md#cmi-设备树差分的来源)
