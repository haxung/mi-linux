# 刷机准备与恢复原厂 Android

## 开始前要满足什么条件

记录手机原来的型号、销售地区和系统版本。只操作自己拥有或获授权维护、Bootloader 已解锁、能进入物理 Fastboot 的设备。用可传数据的线直连电脑，保证充足电量，断开其他待刷设备。确认离机备份可读，并在覆盖 userdata 前准备并解压匹配的完整原厂线刷包。cmi 首刷需要国行 J2 和对应面板；raphael 的 Debian 板级包供已有 Debian 根盘的设备升级，从原厂首装仍待验证。

## 按任务准备工具

| 任务与运行位置 | 必需的软件、运行库或输入 |
|---|---|
| 电脑取得预构建包 | GNU tar、zstd、sha256sum。Linux 工作站使用 USB 还需设备访问权限；Windows 需要对应 USB 驱动。使用 Android SDK Platform-Tools 中的 fastboot；recovery 的 sideload 流程另用 adb。[Google Platform-Tools](https://developer.android.com/tools/releases/platform-tools) |
| cmi 准备 Fedora 根盘 | e2fsprogs（含 debugfs）、libext2fs、util-linux、Python 3；从原厂 ROM 提取固件需 simg2img、lpunpack 和 mtools。rsync、policycoreutils（setfiles）、Fedora Server ARM Raw 及签名校验文件、保留 UID/GID、ACL、扩展属性与 SELinux 标签的根盘导出工具，另备本机 userdata 和 boot 的可恢复副本。[Fedora 根盘与引导](../cmi/README.md#启动和恢复架构) |
| cmi 制作启动负载 | 目标根卷条件、同批 Linux Image、DTB、签名模块、aarch64 BusyBox 与 musl、cpio、gzip、kmod、U-Boot 交叉工具链。完整 J2 模式另需 cpp、dtc、fdtoverlay、rsvg-convert、Pillow 和可编译目标用户程序的 aarch64 C 工具链。[输入与顺序](../cmi/boot.md#准备构建输入) |
| raphael 已有 Debian 上升级 | 可用的 U-Boot、vendor 引导文件、userdata 上的 Debian 根，配套的模块、固件及支持本机切根布局的 initrd。先保存完整 boot 并核对实际挂载。用已验证的 7.3.7 R1 initrd 制作 7.3.7 R2 initrd 时，工作站需要 Bash、unmkinitramfs、lsinitramfs、GNU cpio、tar 和 zstd。源码构建模式另需 Python 3 和 kmod。制作 U-Boot 需 Pillow 和 JetBrains Mono v2.304 Regular。[启动布局](../raphael/README.md#debian-启动布局与内核包) |
| 从源码编译内核 | 每台机型使用独立的 Linux v7.3.7 或 [v7.4 源树](linux-7.4.md)、Git、GNU make、LLVM/Clang、LLD、llvm-strip、bc、bison、flex、OpenSSL 与 libelf 开发文件、pahole、kmod。cmi Fedora 配置启用了 Rust，另需与 Kbuild 配套的 rustc、Rust 库源码、bindgen 与 libclang。7.3.7 流程使用 LLVM 23，7.4.0 的离线核对使用 LLVM 19.1.7。QEMU 仅用于模拟验证。 |
| 完整恢复 Android | 已解压的匹配地区 Fastboot ROM，物理 Fastboot 通道。可使用 Windows 版小米 Mi Flash 配合驱动，或使用包内明确提供并已核对的非回锁线刷脚本。 |

## 去哪里下载线刷包

请自行从厂商渠道取得有权使用的 Fastboot ROM，保存在仓库外的私有目录。下表对应本项目涉及的两种地区版本。核对设备自己的地区、代号和防回滚要求再选包。国行 Redmi K20 Pro 应另取匹配国行的版本；EEA 这一行仅供欧洲版 Mi 9T Pro。cmi 用来提取启动材料的固定版本，也应与具体设备允许恢复的版本分别核对。

| 设备与地区 | 原厂 Fastboot ROM |
|---|---|
| cmi 国行 · OS1.0.9.0.TJACNXM | [小米 CDN 下载 · cmi 中国版 TGZ](https://cdnorg.d.miui.com/OS1.0.9.0.TJACNXM/cmi_images_OS1.0.9.0.TJACNXM_20250821.0000.00_13.0_cn_071b4e417d.tgz) |
| raphael EEA · V12.5.1.0.RFKEUXM | [小米 CDN 下载 · raphael 欧洲版 TGZ](https://cdnorg.d.miui.com/V12.5.1.0.RFKEUXM/raphael_eea_global_images_V12.5.1.0.RFKEUXM_20210626.0000.00_11.0_eea_8ee14b40c4.tgz) |

准备好完整的 Fastboot TGZ 后，执行 `gzip -t "$ROM_TGZ"` 检查传输完整性，再用 `tar -tzf "$ROM_TGZ"` 检查目录。发布方提供摘要时一并核验。在 Linux 工作站上，以普通用户将已核实来源的原厂包解压到新目录。设 `ROM_TGZ` 为压缩包绝对路径，`ROM_IMAGES` 为解压后的 images 目录。

```sh
set -eu
umask 077
ROM_DIR=$(mktemp -d)
tar -xzf "$ROM_TGZ" --no-same-owner -C "$ROM_DIR"
ROM_IMAGES=$(find "$ROM_DIR" -mindepth 1 -maxdepth 2 -type d -name images)
test -d "$ROM_IMAGES"
```

这里只解压文件，不执行包内刷机脚本。cmi 打包需要指定国行版本，raphael 已有 Debian 的内核升级沿用本机配套固件，通常只需为恢复准备线刷包。OTA、recovery ZIP、本项目 Linux 升级包各有用途，均不能作为 Mi Flash 的完整 ROM 目录。

## 备份并校验 boot 分区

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

## 刷写失败后怎样恢复

| 发生在哪一步 | 优先恢复路径 |
|---|---|
| cmi 只执行过 fastboot boot，旧根盘和旧模块目录均完好 | 重新进入物理 Fastboot 并正常重启，回到原默认内核。 |
| cmi 临时试启动前已替换同版本模块，USB SSH 不通 | 在 recovery 挂载 userdata，按[同版本模块回退](../cmi/boot.md#已有-linux-的升级与模块回退)恢复旧模块目录，再启动旧 boot。 |
| cmi 已替换 boot，但 Linux userdata 完好 | 验证机外备份的 SHA-256，在 Fastboot 再核对 product 为 cmi，将本机备份刷回 boot，恢复对应旧模块后重启。 |
| raphael 新内核启动失败 | 先核对原 boot 引用的 vendor 文件和 Debian 模块，若已替换则成套恢复。RAM 试验后重启原 boot，已写入候选时从物理 Fastboot 恢复本机已校验的完整 boot。现役 7.4.0 的 [Q6 提前加载](../raphael/hardware.md#q6-声卡修复)依赖原定制 boot。 |
| 已覆盖 userdata，要回到原有 Linux | 进入物理 Fastboot 或可信 recovery，核对机型和原分区布局。先校验同机离机备份的摘要，恢复原 userdata 卷，再恢复与它配套的 boot。raphael 还要核对并还原被改过的 vendor 启动文件。重启后核对根挂载、内核版本和登录。只有文件级备份时，按原布局重建根卷、恢复文件并配对 initrd 所用的 UUID 和根标记。 |
| 决定返回原厂 Android | 使用下面与机型、地区匹配的完整线刷流程。原用户数据另从个人备份恢复。 |

**完整线刷将清除现有 Linux 根盘、容器和用户数据。**

1. 手机进入物理 Fastboot，执行 `fastboot devices`、`fastboot -s "$ANDROID_SERIAL" getvar product`。核对唯一目标、销售地区、ROM 版本和包内的机型检查。遇到机型或防回滚检查失败就停止，保留错误原文。
2. 在 Mi Flash 选择**含 images 子目录和线刷脚本的 ROM 根目录**，刷新设备列表并核对目标。选择 **clean all（清除全部）**，执行前再次核对选项；**clean all and lock / flash_all_lock** 会重新锁定 Bootloader。使用包内脚本时先阅读其机型、版本、擦除和锁状态处理，只运行适用的清除全部且保持现有解锁状态的脚本。
3. 启动写入后保持供电和 USB 连接，等待所有分区成功完成。进入 Android 初始设置后核对机型、版本与存储，再恢复个人备份。
4. 若提示分区不匹配、写入失败或重复返回 Fastboot，记录首个失败分区、错误文字和所用包版本；重新核对目标与连接。若 Fastboot 和 recovery 均不可达，应联系厂商维修渠道。原厂校准、基带身份和设备密钥只从本机可信备份恢复。
