# Linux 7.4.0 构建与验证

本页适用于已有可回退系统的维护者。先保存两个入口的 boot、模块、设备树、initrd 和根卷参数。新内核与旧内核即使同名也可能使用不同的签名密钥或模块 ABI。遇到同名模块目录，先在独立根盘副本试验，切勿覆盖现役目录。

## 构建内核

在工作站仓库根目录运行。按[工具清单](preparation-and-recovery.md#按任务准备工具)准备依赖。离线核对环境使用 LLVM 19.1.7、pahole 1.30，cmi 还使用 Rust 1.100.1 和 bindgen 0.71.1。先核对 [kernel.org 的签名摘要清单](https://cdn.kernel.org/pub/linux/kernel/v7.x/sha256sums.asc)中 `linux-7.4.tar.xz` 的条目。以下摘要来自本地归档，下载脚本仅比对摘要。若签名或条目无法验证，停止构建。

```sh
set -eu
umask 077
VERSION=7.4.0
SOURCE_SHA256=59e4a4492710120c2bbbb4308a230137d40e5c3addfda656ef443153f02c5db6
BUILD_OUT=$(mktemp -d)/linux74
scripts/download-build-kernel both "$VERSION" "$SOURCE_SHA256" "$BUILD_OUT"
```

只构建一台时，将 `both` 换成 `cmi-fedora` 或 `raphael`。输出目录必须不存在。已有干净源树时，按机型分别运行 `scripts/build-kernel "$TARGET" "$LINUX_SRC" "$OUTPUT" 7.4.0`，脚本会修改源树。省略版本仍按 7.3.7 处理。

| 目标 | 7.4 适配 | 应检查的输出 |
|---|---|---|
| cmi-fedora | [补丁](../cmi/linux-7.4.patch)更新 MDSS 声明和 Kona 电源域映射，不再套用旧的 hci-serdev 关闭补丁。沿用 [cmi 配置](../cmi/config)，DRM KMS helper 改为内建，增加 QMI TMD 模块。 | `cmi-fedora/Image` 和 `cmi-fedora/install/lib/modules/7.4.0` |
| raphael | 在固定摘要的板级差分上跳过不适用的旧变更，[补丁](../raphael/linux-7.4.patch)适配 DTB 清单、Venus、充电和 ADSP。沿用 [raphael 配置](../raphael/config)。 | `raphael/linux.efi`、`raphael/raphael.dtb` 和 `raphael/install/lib/modules/7.4.0-raphael-r2` |

### cmi 的 IPsec 检查

```sh
kernel="$BUILD_OUT/cmi-fedora"
for opt in XFRM_USER INET_ESP INET6_ESP XFRM_ESP FS_VERITY; do
    grep -Fx "CONFIG_$opt=y" "$kernel/build/.config" || exit 1
done
test "$(find "$kernel/install/lib/modules/7.4.0" -name '*.ko' | wc -l)" -eq 173
```

`#3` 是[维护机保留版](../cmi/README.md#当前保留版)的构建号。新构建需自行保存 build ID、签名材料和镜像摘要。此处只生成内核和模块，7.3.7 打包示例尚未用此版本完成首装复验。按[升级与回退](../cmi/boot.md#已有-linux-的升级与模块回退)核对同批 initramfs、J2 设备树和 boot v2，在手机上运行 [ESP 测试](../cmi/README.md#ipsec)。启用 verity 后，旧 7.3.7 入口的读盘能力仍待复测。

### raphael 的 RTC 和 Q6

基础构建不自动应用 SDAM 和 Q6 试验补丁。先阅读 [RTC 输入限制](../raphael/hardware.md#重建-rtc-试验镜像)。脚本绑定原始 initrd 摘要并比对原模块。缺少匹配输入或比对失败时停止。另用独立的同批源码和构建目录[编译 q6core.ko](../raphael/hardware.md#q6-声卡修复)。

下例只适用于已按[维护机布局](../raphael/README.md#debian-启动布局与内核包)备齐两套文件的设备。将 `SDAM_INITRD` 指向主入口 initrd 的可信离机副本，`Q6_MODULE` 指向同批带 skip_version 的模块，`UBOOT_ARCHIVE` 指向[固定归档](../raphael/boot.md#自建-u-boot-临时直启-debian)。按同页说明准备 Pillow 并导出 `JETBRAINS_TTF`。重建 RTC 时把主入口改成本轮独立的 vendor 路径。除 U-Boot 构建工具外还需 kmod、initramfs-tools-core、zstd、GNU cpio 和 xxd。使用普通用户在私有目录操作。

```sh
set -eu
UBOOT_OUT=$(mktemp -d)/uboot
RAPHAEL_KERNEL_RELEASE=7.4.0-r2-sdam-rw \
RAPHAEL_KERNEL_FILE=/linux-7.4.0/linux.efi \
RAPHAEL_DTB_FILE=/linux-7.4.0/raphael.dtb \
RAPHAEL_INITRD_FILE=/sdam74rw/initrd.img \
RAPHAEL_FALLBACK_KERNEL_RELEASE=7.3.7-raphael-r1 \
RAPHAEL_FALLBACK_KERNEL_FILE=/trial737/drmva01.efi \
RAPHAEL_FALLBACK_DTB_FILE=/trial737/venus01.dtb \
RAPHAEL_FALLBACK_INITRD_FILE=/debian13trial/initrd.img \
    scripts/build-raphael-uboot "$UBOOT_ARCHIVE" "$UBOOT_OUT" --q6 "$SDAM_INITRD" "$Q6_MODULE"
(cd "$UBOOT_OUT" && sha256sum -c SHA256SUMS)
cpio -it < "$UBOOT_OUT/q6/overlay.cpio"
```

[生成器](../scripts/make-raphael-q6-overlay)只打入 `q6core.ko` 和前置加载命令后的 `scripts/init-top/ORDER`。[U-Boot 扩展](../raphael/uboot-q6.c)在主入口核对 initrd 的 SHA-256，匹配后在内存中追加 CPIO。摘要不符时停止本次启动，回退入口沿用自己的 initrd。更新 initrd 后须重建 boot。`--q6` 与 `--usb-log` 互斥。仅从 [RAM 试启动](../raphael/boot.md#从-ram-试启动与验收)，分别核对回退、RTC、`skip_version=Y`、声卡和 PCM。保留原定制 boot。

## 验证边界

本次在工作站从干净源码应用补丁，两套板级源树与留存版本一致。已核对内核版本、cmi 的 173 个模块路径，编译相关驱动对象及 raphael DTB，并交叉构建带 Q6 的 U-Boot。主机模拟覆盖摘要匹配、篡改拒绝、回退和 ESP 计数判断。尚未完成两套内核全量构建及新产物的实机验证。各机型手册中的 RAM、普通重启和拔线冷启动记录均来自此前镜像。
