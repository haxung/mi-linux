# 用小米 10 Pro 和 Redmi K20 Pro 搭建 Linux 服务器

> [!WARNING]
> **整卷写入 userdata 会覆盖该分区的全部数据。** cmi 首装时，数据在写入 `userdata.ext4` 这一步就被覆盖。两台设备执行清除用户数据的原厂线刷前，也应先将照片、应用数据和恢复备份保存到电脑或外部介质，并验证备份可读。

本项目将小米 10 Pro 和 Redmi K20 Pro 用作可通过 SSH 管理的 Linux 服务器。仓库提供板级补丁、镜像制作工具、恢复步骤和实机验证记录。

**小米 10 Pro 国行 J2（cmi）** 默认运行 Fedora Server 45 aarch64 和 Linux 7.4.0。U-Boot 加载对应 FIT，并从 userdata 的 ext4 子目录进入 Fedora。已验证普通重启、拔线冷启动、USB SSH 和 Wi-Fi。菜单保留 Fedora Server 7.3.7。另行重建的同机恢复包 slim-r1 已通过离线校验，尚待从该根盘实机启动。[cmi 实机功能与已知问题](cmi/README.md#当前保留版)

**Redmi K20 Pro（raphael）** 维护机默认运行 Debian 13.8 和 Linux `7.4.0-raphael-r2`。7.4.0 的 RAM 候选通过 Wi-Fi、Vulkan 和 1080p30 视频测试，写入默认入口后已验证普通重启。菜单保留 Debian `7.3.7-raphael-r1`。板载声卡仍可能在启动时缺失。[raphael 待办与验收](raphael/README.md#待办与验收)

## 选择安装或升级路径

| 设备与起点 | 操作入口 |
|---|---|
| 小米 10 Pro 国行 J2（`cmi`），已取得为这台手机制作的 Fedora 恢复包 | [校验镜像、设置管理员、恢复并首次登录](cmi/use-image.md) |
| cmi J2，准备从 Android 安装 Fedora Server | 公开仓库没有通用 Fedora 刷机包。按[完整 J2 构建说明](cmi/README.md#制作镜像)制作 Fedora 板级内核、启动镜像和自己的根盘。从干净检出到全功能首刷仍待实机验证。 |
| cmi J2，已运行 Fedora | 日常更新使用 DNF。更换板级内核前先保存配套模块，再[试启动并验证回退](cmi/README.md#已有-linux-的升级与模块回退)。 |
| Redmi K20 Pro / Mi 9T Pro（`raphael`），准备从 Android 安装 Linux | 从原厂系统首装 Debian 尚待验收。[现有布局与所需组件](raphael/README.md#debian-启动布局与内核包) |
| raphael，已运行 Debian | 更换板级内核时，先核对[启动布局与内核包](raphael/README.md#debian-启动布局与内核包)，保存旧 boot 和它引用的文件，再用 [U-Boot 从 RAM 试启动](raphael/README.md#自建-u-boot-临时直启-debian)。 |

[服务器无线、亮屏与耗电设置](docs/server-profile.md)

## 刷机前

开始前备齐[工作站工具、原厂线刷包与恢复材料](docs/preparation-and-recovery.md)。只操作自己拥有或获授权维护且 Bootloader 已解锁的设备。

1. **确认机型。** 准备 Linux 工作站和支持数据传输的 USB 线。让手机进入物理 Fastboot，运行 `fastboot devices`，将目标设备的序列号设为本地环境变量 `ANDROID_SERIAL`，再用 `fastboot -s "$ANDROID_SERIAL" getvar product` 核对代号。相近型号或不同面板需要单独验证。
2. **准备恢复途径。** 保证电量充足，备好与机型及地区匹配的原厂恢复包。确认手机能再次进入 Fastboot 或 recovery，并能按标签、容量和文件系统识别目标分区。
3. **做好离机备份。** 将个人文件、即将覆盖的分区、原启动配置和本机校准数据存到另一台设备。升级内核还应保留旧内核、模块、initrd 和 DTB。校准、基带身份和密钥分区仅供原设备恢复。

<details>
<summary>如何备份并校验 boot 分区</summary>

在可信 recovery 或 Linux 的 root 会话中，通过 `/dev/disk/by-partlabel` 或 `/dev/block/by-name` 找到 boot。用 `readlink -f` 和 `lsblk -o NAME,SIZE,PARTLABEL,MOUNTPOINTS` 对照原厂分区表。将已核实的分区路径赋给 `BOOT_DEVICE`，将外部介质上新建的备份目录赋给 `BACKUP`，然后运行：

```sh
(
    set -eu
    test -b "$BOOT_DEVICE"
    test -d "$BACKUP"
    cd "$BACKUP"
    test ! -e boot.before.img
    dd if="$BOOT_DEVICE" of=boot.before.img bs=4M conv=fsync
    test "$(wc -c < boot.before.img)" = "$(blockdev --getsize64 "$BOOT_DEVICE")"
    sha256sum boot.before.img > boot.before.sha256
    sha256sum -c boot.before.sha256
)
```

复制到另一台电脑后，在备份目录再次执行 `sha256sum -c boot.before.sha256`。raphael 还需分别备份 cust、vendor 和个人根盘数据。校验刷入结果时，按镜像的实际字节数读回并计算摘要，分区末尾可能含有填充数据。

</details>

## 启动后如何验收

- **核对内核与根盘。** 通过 USB SSH 执行 `uname -r`、`findmnt -no SOURCE,FSROOT /` 和 `systemctl --failed`，确认实际运行的内核版本、根分区及服务状态。
- **单独验证 Wi-Fi。** 用 `ip -4 route show default dev wlan0` 查看无线网关，再执行 `ping -I wlan0 -c 3 网关地址`，确保测试流量经无线接口发出。
- **分别测试重启与冷启动。** 先正常重启一次，再拔掉所有充电线。使用新版按键服务时，cmi 按住电源键约 3 秒即松手，raphael 长按约 5 秒关机。观察屏幕是否自行熄灭，黑屏 30 秒后按键开机，再次核对内核版本和联网状态。运行中的长按关机由 Linux 服务处理，关机后的按键启动由固件处理。判断关机结果时，请结合实屏表现和下一次启动记录，SSH 断开只说明连接已中止。

## 反馈问题

请注明机型、固件、系统与内核模块版本，是普通重启还是拔线冷启动，以及从哪一步开始出现异常。日志通常只需首个错误及其前后几行，保留相对启动时间有助于判断驱动和服务的启动顺序。

公开反馈前，请移除设备序列号、MAC、SSID、IP 地址、分区 UUID、SSH 身份及账号。完整系统日志、会话导出、根盘镜像和分区备份请留在本地。

## 风险与许可

这是社区维护的实验性移植。写错机型或分区、写入时断电，都可能导致数据丢失、设备无法启动，甚至需要专业维修。充电、散热、无线和关机行为也可能随硬件及固件而异。请自行评估风险。项目按现状提供，在适用法律允许的范围内不作担保。厂商和上游项目均未为本移植提供官方支持。

项目原创中文文档和标注 MIT 的文件采用 MIT 许可证。复制或分发这些材料或其中的实质性部分时，请保留版权与许可声明。内核驱动、设备树和第三方补丁的署名与许可见各组件说明。[MIT 许可证](LICENSE) · [组件来源与许可](SOURCES.md) · [cmi 设备树参考来源与署名](SOURCES.md#cmi-设备树差分的来源)

## 升级板级内核

在 Linux 工作站准备对应机型手册列出的 LLVM 构建依赖，以及 curl、tar 和 xz。使用可信渠道取得 Linux 源码归档的 SHA-256，调用[下载与构建脚本](scripts/download-build-kernel)：

```sh
scripts/download-build-kernel both "$VERSION" "$SOURCE_SHA256" "$BUILD_OUT"
```

`VERSION` 填三段版本号，例如 `7.3.7` 或 `7.4.0`。目标可用 `both`、`cmi-fedora`、`raphael` 或基础版 `cmi`。脚本保留校验后的归档、补丁后源码和构建产物，`JOBS` 控制并发。已有源树可用 `scripts/build-kernel`。手册以 7.3.7 为构建基线，维护机的 7.4.0 使用单独移植的板级补丁。

按机型手册制作双入口，默认启动候选，菜单保留已验收版。RAM 试启动时保留三版文件及旧 boot 备份，并测试默认和回退两个入口。切换默认 boot 后，分别验收重启与拔线冷启动。核对现役入口和恢复备份的引用后，可清理最早一版独占的模块及启动文件。

构建输出放在仓库外或 `out/`。验收后可清理能重新生成的构建目录，并保留部署与回退所需的镜像、模块、摘要和备份。

- [cmi 升级与回退](cmi/README.md#已有-linux-的升级与模块回退)
- [raphael 双入口构建](raphael/README.md#构建并保留两个内核入口)
