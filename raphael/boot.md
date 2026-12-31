# raphael 内核构建与启动验收

先核对[本机启动布局](README.md#debian-启动布局与内核包)，备份 boot、vendor 引用文件和模块。在工作站仓库根目录执行构建命令，手机端操作单独标明。

> [!WARNING]
> 默认构建未启用 `--q6`，不含现役 7.4.0 的 [Q6 提前加载扩展](hardware.md#q6-声卡修复)。即使指定同一 EFI、DTB 和 initrd，也不能恢复该功能。保留原定制 boot。

| 已有输入 | 操作顺序 |
|---|---|
| 独立源码树 | [构建内核](#公开源码基线) → [准备 U-Boot](#自建-u-boot-临时直启-debian) → [双入口](#构建并保留两个内核入口) |
| 需要下载源码 | [准备 U-Boot](#自建-u-boot-临时直启-debian) → [下载并构建双入口](#构建并保留两个内核入口) |
| 历史候选包 | [校验归档](#校验候选内核包) → [准备试启动](#准备-737-raphael-r2-试启动) → [单入口示例](#历史候选包单入口示例) |
| 已有候选 boot | [RAM 验收](#从-ram-试启动与验收) → [写入条件与恢复](#写为默认及恢复) |

## 公开源码基线

下列产物和候选包均为 `7.3.7-raphael-r2`。现役 `7.4.0-raphael-r2` 另按 [7.4.0 流程](../docs/linux-7.4.md)准备移植源码、SDAM 模块和定制 U-Boot。本文的 R1 指 `7.3.7-raphael-r1`。

从仓库根目录使用全新的 Linux v7.3.7 源树和输出目录构建：

```sh
scripts/build-kernel raphael "$LINUX_SRC" "$OUT"
```

产物为 `$OUT/linux.efi`、`$OUT/raphael.dtb`、`$OUT/install/lib/modules/7.3.7-raphael-r2`。源码 DTB 包含[固件布局](firmware-layout.dtsi)与 [Venus 编码窗口](venus-encoder-iova.dtsi)。ADSP 使用板级 `adsp.mbn`，modem 使用配套 `modem.mdt` 及分段固件。以 `rmtfs -s` 启动 modem 的服务通过 [wait-modem-suppliers](wait-modem-suppliers) 等待 IPA、Wi-Fi 和 rmtfs 设备就绪。[来源与署名](../SOURCES.md)

## 自建 U-Boot 临时直启 Debian

以下命令在工作站的仓库根目录执行。准备 GNU make、主机 C 工具链、patch、`gcc-aarch64-linux-gnu`、bison、flex、bc、swig、Python 3 开发头文件、pyelftools、setuptools、Pillow、OpenSSL 和 GnuTLS 开发头文件、xxd、device-tree-compiler、gzip 及 AOSP mkbootimg。构建工具校验固定的板级源码归档并编译[直启环境](debian-uboot.env)。

从 [JetBrains Mono v2.304](https://github.com/JetBrains/JetBrainsMono/tree/v2.304) 取得 `fonts/ttf/JetBrainsMono-Regular.ttf`。设置 `JETBRAINS_TTF` 为其绝对路径，执行 `export JETBRAINS_TTF`。所有 raphael U-Boot 构建均需此环境变量。脚本校验 TTF 的 SHA-256，使用 Pillow 在本地渲染 16×32 点阵，并随输出保存 OFL 许可。

将 `UBOOT_ARCHIVE` 设为固定版本源码归档的绝对路径。若尚未下载，在仓库根目录执行，下载到独立临时目录：

```sh
set -eu
UBOOT_ARCHIVE="$(mktemp -d)/raphael-uboot-src.tar.gz"
curl -fL https://codeload.github.com/GavinLiuOnline/xiaomi_raphael_uboot/tar.gz/b5e36b80ecf58b00f4f4245cf411d73ed36832d5 -o "$UBOOT_ARCHIVE"
```

## 构建并保留两个内核入口

> [!WARNING]
> 本例要求已有不同版本的可用入口。通用 U-Boot 缺少 [Q6 提前加载扩展](hardware.md#q6-声卡修复)，请勿用它覆盖现役定制 boot。

日常 Debian 软件包通过 APT 更新。U-Boot 从 vendor 的固定路径加载板级内核和 initrd，Debian 的通用内核包更新不会切换这两个菜单入口。板级内核按下列流程升级。

按[板级内核构建说明](../README.md#升级板级内核)设置版本、源码摘要和输出目录。用 `findmnt -no UUID,FSROOT /` 记录 userdata UUID 和 FSROOT，离机备份现有 boot、两个入口的 vendor 启动文件和配套模块。`WORKING_INITRD` 指向已核验的工作 initrd 副本。按 [U-Boot 构建准备](#自建-u-boot-临时直启-debian)设置 `UBOOT_ARCHIVE`，将 `UBOOT_OUT` 指向尚不存在的新目录。

根据已有产物选择一条路径，避免向同一目录重复下载。

| 已有产物 | 下一步 |
|---|---|
| [独立源码构建](#公开源码基线) | 设置 `KERNEL_OUT="$OUT"`，跳到[制作 initrd](#制作-initrd-和双入口-boot) |
| 首页 `both` 构建 | 设置 `KERNEL_OUT="$BUILD_OUT/raphael"`，跳到[制作 initrd](#制作-initrd-和双入口-boot) |
| 尚未构建 | 执行下面的下载命令 |

```sh
set -eu
VERSION=7.3.7
scripts/download-build-kernel raphael "$VERSION" "$SOURCE_SHA256" "$BUILD_OUT"
KERNEL_OUT="$BUILD_OUT/raphael"
```

### 制作 initrd 和双入口 boot

```sh
set -eu
VERSION=7.3.7
KERNEL_RELEASE="$VERSION-raphael-r2"
scripts/build-raphael-initrd "$WORKING_INITRD" "$KERNEL_OUT" \
    "$KERNEL_OUT/initrd.img" "$KERNEL_RELEASE"
(cd "$KERNEL_OUT" && sha256sum linux.efi raphael.dtb initrd.img > SHA256SUMS)
```

制作 initrd 需要 Python 3 和 kmod。脚本沿用原 initrd 中的早期模块及其依赖，其余模块在切根后加载。

若目标根已有同名模块目录，停止并核对版本与备份，避免覆盖工作入口。将新版模块从 `$KERNEL_OUT/install/lib/modules/$KERNEL_RELEASE` 装入同一 Debian 根中的对应版本目录。把经过摘要校验的三个启动文件放入 vendor 上独立的 `/linux-$VERSION/`。只在新目录中部署，卸载重挂后用同批 `SHA256SUMS` 读回校验。`PREVIOUS_EFI`、`PREVIOUS_DTB` 和 `PREVIOUS_INITRD` 取当前工作版实际使用的 vendor 绝对路径，`PREVIOUS_RELEASE` 取该版的 `uname -r`。构建出的镜像自动启动新版，音量减菜单会列出 Debian 和各自的内核版本。

```sh
RAPHAEL_KERNEL_RELEASE="$KERNEL_RELEASE" \
RAPHAEL_FALLBACK_KERNEL_RELEASE="$PREVIOUS_RELEASE" \
RAPHAEL_KERNEL_FILE="/linux-$VERSION/linux.efi" \
RAPHAEL_DTB_FILE="/linux-$VERSION/raphael.dtb" \
RAPHAEL_INITRD_FILE="/linux-$VERSION/initrd.img" \
RAPHAEL_FALLBACK_KERNEL_FILE="$PREVIOUS_EFI" \
RAPHAEL_FALLBACK_DTB_FILE="$PREVIOUS_DTB" \
RAPHAEL_FALLBACK_INITRD_FILE="$PREVIOUS_INITRD" \
    scripts/build-raphael-uboot "$UBOOT_ARCHIVE" "$UBOOT_OUT"
```

保留 `UBOOT_OUT`，直接进入 [RAM 试启动与验收](#从-ram-试启动与验收)，分别测试默认和回退入口。

## 历史候选包

### 校验候选内核包

以下摘要对应此前的 7.3.7 R2 候选包，适用于已有 Debian 根盘的试用。工作站已核对 EFI 内嵌配置、DTB 固件路径及 IOVA 窗口、594 个 arm64 模块的版本和依赖，并从源码包还原了编译源树。

从维护者取得同一版本的二进制包和源码包，放在同一目录。将 `PACKAGE_DIR` 设为该目录，在仓库根目录运行下列命令。[raphael 候选包摘要](SHA256SUMS)用于校验收到的归档，二进制包内的 `SOURCE.sha256` 用于核对配套源码。

```sh
set -eu
packages=$(realpath -- "${PACKAGE_DIR:?请设置两个归档所在的目录}")
name=raphael-debian-7.3.7-r2
scripts/verify-image "$packages/$name.tar.zst" raphael/SHA256SUMS
scripts/verify-image "$packages/$name-source.tar.zst" raphael/SHA256SUMS
unpack=$(mktemp -d)
tar --zstd -xf "$packages/$name.tar.zst" -C "$unpack"
(cd "$unpack/raphael" && sha256sum -c SHA256SUMS)
(cd "$packages" && sha256sum -c "$unpack/SOURCE.sha256")
tar --zstd -xf "$packages/$name-source.tar.zst" -C "$unpack"
(cd "$unpack/$name-source" && sha256sum -c SHA256SUMS)
```

### 准备 7.3.7-raphael-r2 试启动

此流程适用于已能启动 R1 的 Debian 子目录根。先在 R1 中记录 `findmnt -no UUID,FSROOT /` 的两项值，供试启动后比对。将当前 boot、它实际引用的 vendor 文件和 R1 模块保存到机外并校验。取其中的工作 initrd 作为 `R1_INITRD`。维护机的路径见[启动布局](README.md#debian-启动布局与内核包)。

在 Linux 工作站从仓库根目录执行，沿用上一节的 `unpack`。需要 GNU cpio、zstd、unmkinitramfs 和 lsinitramfs。[构建脚本](../scripts/build-raphael-initrd)从 R1 initrd 提取本机已验证的 `scripts/raphaeltrial`、固件和早期用户空间，将 R1 模块树替换为候选包内带依赖索引的 R2 模块树。它检查配置中的 UFS、PHY 和 ext4 内建支持、面板模块、GPU 固件及 U-Boot 的 128 MiB 大小限制。工作站已用维护机的 R1 initrd 和已校验的 R2 包跑通此步骤。重新解包后，切根脚本和早期固件与 R1 副本一致，594 个模块与 R2 包一致。此产物待实机 RAM 试启动。

```sh
set -eu
trial=$(mktemp -d)
scripts/build-raphael-initrd "${R1_INITRD:?请设置原机工作 initrd 副本的路径}" "$unpack/raphael" "$trial/initrd.img"
cp "$unpack/raphael/linux.efi" "$unpack/raphael/raphael.dtb" "$trial/"
(cd "$trial" && sha256sum linux.efi raphael.dtb initrd.img > SHA256SUMS)
```

在目标 Debian 根的 `/lib/modules` 下解开已校验的 `modules.tar.gz`，确认新目录名为 `7.3.7-raphael-r2`，保留原 R1 模块目录。若 `rmtfs.service` 使用 `/usr/local/libexec/wait-modem-suppliers`，备份后换成包内兼容两版的脚本。在核实已挂载的 vendor 分区上新建 `/trial737r2/`，将工作站 `$trial` 内的三个文件和清单复制进去。同步、卸载再重新挂载 vendor，在该目录运行 `sha256sum -c SHA256SUMS`，三项均匹配后再按 [U-Boot 构建准备](#自建-u-boot-临时直启-debian)和[历史候选包单入口示例](#历史候选包单入口示例)构建。

### 历史候选包单入口示例

仅用于[已部署到 /trial737r2/ 的 7.3.7-raphael-r2 候选包](#准备-737-raphael-r2-试启动)。在仓库根目录执行。双入口或 RTC 试验已有自己的 `UBOOT_OUT`，直接跳到下一节。

```sh
set -eu
UBOOT_OUT="$(mktemp -d)/uboot"
RAPHAEL_KERNEL_FILE=/trial737r2/linux.efi RAPHAEL_DTB_FILE=/trial737r2/raphael.dtb \
    RAPHAEL_INITRD_FILE=/trial737r2/initrd.img \
    scripts/build-raphael-uboot "$UBOOT_ARCHIVE" "$UBOOT_OUT"
```

## 试启动与恢复

### 从 RAM 试启动与验收

确认工作 boot 和它引用的文件均有离机备份，若 cust 有 EFI 目录也一并保存。在工作站仓库根目录沿用本次构建的 `UBOOT_OUT`。进入原厂 Fastboot，用 `fastboot devices` 核对并设置本次的 `ANDROID_SERIAL`。

```sh
set -eu
: "${ANDROID_SERIAL:?请设置已核对的 Fastboot 序列号}"
export ANDROID_SERIAL
(cd "$UBOOT_OUT" && sha256sum -c SHA256SUMS)
BOOT_IMAGE="$UBOOT_OUT/raphael-debian-uboot.img"
BOOT_SHA256=$(awk '$2 == "raphael-debian-uboot.img" {print $1}' "$UBOOT_OUT/SHA256SUMS")
scripts/raphael-fastboot trial "$BOOT_IMAGE" "$BOOT_SHA256"
```

在手机 Debian 中以 root 设置以下变量，取值来自启动前的记录。双入口需再次从 RAM 启动并手选回退版，验收时改用该入口的版本和 DTB。

| 变量 | 来源 |
|---|---|
| `EXPECTED_RELEASE` | 默认入口取 `KERNEL_RELEASE`，回退取 `PREVIOUS_RELEASE`，历史候选为 `7.3.7-raphael-r2`，RTC 试验为 `7.4.0-raphael-r2` |
| `ROOT_UUID`、`ROOT_FSROOT` | 原系统 `findmnt -no UUID,FSROOT /` 的两列 |
| `EXPECTED_DTB` | 从工作站传入手机、已核对摘要的本次入口 DTB 副本 |

```sh
set -eu
test "$(uname -r)" = "${EXPECTED_RELEASE:?请设置预期内核版本}"
test "$(findmnt -no UUID /)" = "${ROOT_UUID:?请设置原 userdata UUID}"
test "$(findmnt -no FSROOT /)" = "${ROOT_FSROOT:?请设置原 Debian 根路径}"
tr ' ' '\n' < /proc/cmdline | grep -Fx raphael.uboot=direct-v1
tr ' ' '\n' < /proc/cmdline | grep -Fx boot=raphaeltrial
test -s "/lib/modules/$EXPECTED_RELEASE/modules.dep.bin"
```

U-Boot 会填写启动参数和随机种子。对带有 Venus IOVA 节点的入口，用 device-tree-compiler 的 fdtget 比较以下属性。其他布局应选择该入口特有的稳定属性核对。

```sh
node=/reserved-memory/venus-secure-nonpixel-iova
expected=$(fdtget -t x "${EXPECTED_DTB:?请设置已校验的候选 DTB 路径}" "$node" iommu-addresses)
actual=$(fdtget -t x /sys/firmware/fdt "$node" iommu-addresses)
test -n "$expected"
test "$actual" = "$expected"
```

手选入口还应确认 `raphael.uboot_menu=volume-down`。复测 USB SSH、无线网关、[Vulkan](check-vulkan)和[四项 1080p30 视频比对](hardware.md#venus-视频)。用 `journalctl -k -b -g KASLR` 检查 `KASLR enabled`，用 `systemd-run --wait --pipe chrt -r 1 true` 验证实时调度。菜单系列共用 `raphael.uboot_revision=debian-2`，保留本次试启动镜像的摘要。[U-Boot 随机数修复](uboot-prng.patch)

**实体按键菜单。** 平时四秒后自动直启 Debian。要进菜单，松开电源键，按住音量减，等首屏的 `Hold VOL- for U-Boot menu` 变为 `Release VOL- to open menu` 后松手。音量键选择 Debian 内核、`Restart` 或 `Shutdown`，短按电源确认。手选 Debian 时命令行包含 `raphael.uboot_menu=volume-down`。加载失败回到 U-Boot 时，屏幕显示失败步骤或 vendor 路径，五秒后返回菜单。维护机拔线实测：手选 Restart 后重新出现首屏，手选 Shutdown 后黑屏保持 30 秒，随后按键开机、上下导航并选择 Start Debian。进入 Debian 后确认了手选标记，整轮菜单操作前后扬声器控件均为 10/20。需要早期串口日志时，用新的输出目录在构建命令末尾加 `--usb-log`，准备工作站的 USB ACM 读取权限；此诊断版会等待工作站连接。

### 写为默认及恢复

**RTC 试验和需要保留定制 Q6 功能的维护机跳过写入。** 仅当目标入口、根挂载、DTB、原有功能和回退路径均通过验收，且已核对离机备份并获准写入时，回到原厂 Fastboot。重新核对并导出本次 `ANDROID_SERIAL`，在工作站沿用 RAM 验收时的镜像和摘要：

```sh
scripts/raphael-fastboot install "$BOOT_IMAGE" "$BOOT_SHA256"
```

重启后再次确认入口、DTB 和根目录，并按镜像实际长度逐字节比对 boot 读回。单独验收拔线冷启动。回退前核对原 boot 引用的 vendor 文件、根盘模块和固件，需要时先从离机备份恢复。回退时，在原厂 Fastboot 核对 product 及完整 boot 备份的摘要，执行 `fastboot -s "$ANDROID_SERIAL" flash boot "$ORIGINAL_BOOT"`，成功后再执行 `fastboot -s "$ANDROID_SERIAL" reboot`。
