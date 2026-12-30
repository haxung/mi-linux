# 小米 10 Pro（cmi J2）上的 Fedora Server

国行 J2 维护机当前从 Android boot v2 启动 U-Boot 和 Linux 7.4.0，进入 Fedora Server 45 文本控制台，可通过 USB SSH 和 Wi-Fi 管理。[实机功能与已知问题](#当前保留版)

- 已取得**同机恢复包**：从[校验恢复包与设置管理员](use-image.md)开始。
- 只有源码、准备首装：先备份 boot 和 userdata，备好[工作站工具和原厂恢复包](../docs/preparation-and-recovery.md)，再按下文准备镜像。公开仓库尚无通用 Fedora 刷机包，完整源码首刷待验。
- 已有可用 Fedora 根盘：直接看[升级与模块回退](#已有-linux-的升级与模块回退)。继续使用当前系统无需重刷 userdata。

## 制作镜像

以下命令在 Linux 工作站的仓库根目录运行。先把 `OUT` 设置为源码树外新建的私有目录的绝对路径，把 `LAYOUT` 设置为 `$OUT/layout`。下文的输入变量均使用绝对路径，可以指向已校验的本地下载缓存。新建根卷时先确定 `ROOT_UUID` 和 `ROOT_ID`；两者会写入本地镜像。复用既有根卷时从该卷读取 UUID 和标记。下面的完整板级配置面向国行 J2 和 Linux v7.3.7；原有的 `build-kernel cmi` 仍提供基础构建。

### 准备构建输入

| 变量 | 内容与来源 |
|---|---|
| `LINUX_SRC` | 独立、干净的 Linux stable v7.3.7 源树，构建会在其中应用补丁。工具包括 LLVM/LLD、Rust 与 bindgen（配置启用了 Rust）、pahole、kmod、OpenSSL 和 Kbuild 主机依赖。[组件来源](../SOURCES.md) |
| `STOCK_BOOT`、`STOCK_DTBO` | 从国行 OS1.0.9.0.TJACNXM Fastboot ROM 的 images 目录提取 boot.img、dtbo.img。打包器核对两者摘要。[原厂包及机型](../docs/preparation-and-recovery.md#去哪里下载线刷包) |
| `ALPINE_ROOT` | 用于制作早期启动环境的 Alpine aarch64 目录。只取其中的 `usr/bin/busybox` 和 `lib/ld-musl-aarch64.so.1`（若为链接，应指向该发行版的库）。切根后运行 Fedora Server。BusyBox 需要 mount、blkid、insmod 和 switch_root 等 applet。[Alpine 配方](../SOURCES.md) |
| `UBOOT_ARCHIVE`、`JETBRAINS_TTF` | 板级 U-Boot 固定版本的 tar.gz 和 JetBrains Mono v2.304 的 `fonts/ttf/JetBrainsMono-Regular.ttf`。另需 GNU make、aarch64-linux-gnu-gcc（含目标 libc 开发头）、dtc、fdtoverlay、cpp、patch、bison、flex、bc、swig、OpenSSL/GnuTLS 开发头、Python 3 开发头、pyelftools、setuptools、Pillow、rsvg-convert。两项输入由脚本核对摘要。[U-Boot 归档](https://codeload.github.com/GavinLiuOnline/xiaomi_raphael_uboot/tar.gz/b5e36b80ecf58b00f4f4245cf411d73ed36832d5) · [字体](https://github.com/JetBrains/JetBrainsMono/tree/v2.304) |

### 提取 J2 板级固件

在工作站解开同一份国行 ROM 后，将 `ROM_IMAGES` 设为其 images 目录。下面使用 AOSP 的 simg2img、lpunpack、mtools 和 e2fsprogs，从镜像文件提取固件。命令只操作本机工作目录。已解出同版本固件的读者可直接设置 `MODEM_FW`、`VENDOR_FW`，两个目录分别包含 adsp/venus 文件和 a650_zap.elf。

```sh
set -eu
MODEM_FW="$OUT/modem-firmware"
VENDOR_FW="$OUT/vendor-firmware"
mkdir "$MODEM_FW" "$VENDOR_FW" "$OUT/logical"
# 此版 ROM 的 FAT 声明容量为 448 MiB，发布文件省略了末尾空扇区。
cp --sparse=always "$ROM_IMAGES/NON-HLOS.bin" "$OUT/modem.fat"
test "$(stat -c %s "$OUT/modem.fat")" -eq 287338496
truncate -s 448M "$OUT/modem.fat"
mcopy -i "$OUT/modem.fat" '::/image/adsp.mdt' '::/image/adsp.b*' \
    '::/image/venus.mdt' '::/image/venus.b*' "$MODEM_FW/"
simg2img "$ROM_IMAGES/super.img" "$OUT/super.raw"
lpunpack -p vendor "$OUT/super.raw" "$OUT/logical"
(cd "$VENDOR_FW" && debugfs -R 'dump /firmware/a650_zap.elf a650_zap.elf' "$OUT/logical/vendor.img")
test -s "$VENDOR_FW/a650_zap.elf"
```

### 配对根盘与 initramfs

`ROOT_ID` 是 1–128 字符的单个目录名，以字母或数字开头，余下可含字母、数字、连字符与下划线。`ROOT_UUID` 使用小写标准 UUID。新卷可在本机用 `uuidgen -r` 生成。先构建内核及同批签名模块，再将两项根卷标识写入 Fedora initramfs。工作站需要 cpio、gzip、readelf、kmod。

```sh
set -eu
scripts/build-kernel cmi-fedora "$LINUX_SRC" "$OUT/kernel"
MODULE_DIR="$OUT/kernel/install/lib/modules/7.3.7"
cmi/make-initramfs.sh "$ALPINE_ROOT" "$MODULE_DIR" "$OUT/initramfs.gz" \
    --fedora-subdir "$ROOT_UUID" "$ROOT_ID"
```

保留本次构建的源码、`$OUT/kernel/build` 和对应的编译工具版本，以便给同一内核增编模块。Kbuild 生成的签名私钥留在机主的私有构建目录，根盘只需已安装的模块。[补丁顺序与设备树](fedora.md#从源码重建时的补丁分组)

### fs-verity 与 ALSA 序列器

新构建的 cmi 内核内建 `CONFIG_FS_VERITY=y`，未启用内核内置签名验证。已有系统需要启动新内核。ext4 还要求目标卷具有 `verity` 特性，更新内核不会修改卷特性，也不会自动保护已有文件。试启动后可在 Fedora 只读检查内核和根卷，第二条命令的输出应包含独立的 `verity` 字段。

```sh
zgrep '^CONFIG_FS_VERITY=y$' /proc/config.gz
sudo env LC_ALL=C tune2fs -l "$(findmnt -nro SOURCE --nofsroot /)" | grep '^Filesystem features:'
```

`cmi-fedora` 按 [Fedora 模块清单](fedora-modules)构建并签名 ALSA 序列器、MIDI 和 UMP 模块。生成器会拒绝 `$MODULE_DIR/kernel/` 下的符号链接。复制后，生成器检查必需模块是否齐全，并将 ALSA 核心和序列器模块的 vermagic 和签名密钥标识与 initramfs 所用的 UFS 模块比对。相同版本和密钥可用于多次构建，仍须从同一次构建取用内核和模块。升级时将同批 `$MODULE_DIR` 整目录安装到 Fedora 的 `/usr/lib/modules/<kernelrelease>/`，同版本替换前先按[模块回退说明](#已有-linux-的升级与模块回退)备份。试启动后用以下命令验收，`aconnect` 由 `alsa-utils` 提供。

```sh
sudo depmod -a "$(uname -r)"
sudo modprobe snd_seq
test -c /dev/snd/seq && aconnect -l
```

### IPsec

新构建的 cmi 内核将 XFRM 用户空间接口和 IPv4、IPv6 的 ESP 支持编入内核。试启动后运行以下命令，确认三个选项均为 `y`。实际隧道连通性还需配置对端和安全策略后验证。

```sh
zgrep -E '^CONFIG_(XFRM_USER|INET_ESP|INET6_ESP)=y$' /proc/config.gz
```

### 封装启动镜像

`--fedora-j2` 为三份 Kona DTB 加入实体音量键、霍尔开关、CPU、声卡与双麦、蓝牙与视频、RTC 与热区、Adreno 650 配置。工作站上的构建脚本用 mkimage 将同批 Image 和 initramfs 封入 FIT。请配套构建 U-Boot，它会在原厂 overlay 24 应用后处理旧 PMIC 升压节点，再加载 Linux。第一个摘要用于确认 U-Boot 的输入，第二个用于试启动最终镜像。[J2 的 SPMI 引用](fedora.md#j2-的-spmi-与霍尔输入)

```sh
cmi/make-boot.py "$STOCK_BOOT" "$STOCK_DTBO" "$OUT/kernel/Image" \
    "$OUT/initramfs.gz" "$OUT/linux-boot.img" --fedora-j2 "$LINUX_SRC"
RAW_SHA256=$(sha256sum "$OUT/linux-boot.img" | cut -d' ' -f1)
scripts/build-cmi-uboot "$UBOOT_ARCHIVE" "$OUT/linux-boot.img" "$RAW_SHA256" \
    "$LINUX_SRC/Documentation/images/logo.svg" "$JETBRAINS_TTF" "$OUT/uboot"
BOOT_IMAGE="$OUT/uboot/cmi-uboot.img"
BOOT_SHA256=$(sha256sum "$BOOT_IMAGE" | cut -d' ' -f1)
```

### 准备 Fedora 根目录

1. 取得 `Fedora-Server-Host-Generic-45-1.4.aarch64.raw.xz` 与同版签名校验文件，用可信的 Fedora 发布密钥验证签名和镜像摘要。解压 Raw，在隔离的 Linux 维护环境中只读挂载其 LVM 逻辑卷 `systemVG/LVRoot`，将该挂载点设为 `FEDORA_MOUNT`。[Fedora Server 下载](https://fedoraproject.org/server/download/)

   例如使用 libguestfs 时，可以直接从只读镜像导出根卷，并以 root 身份解包以保留属主和扩展属性。下例使用独立工作目录，保持 `FEDORA_MOUNT` 未设置，`FEDORA_RAW` 指向已解压的官方磁盘文件：

   ```sh
   FEDORA_ROOT="$LAYOUT/srv/$ROOT_ID"
   mkdir -p "$FEDORA_ROOT"
   guestfish --ro --format=raw -a "$FEDORA_RAW" -m /dev/systemVG/LVRoot \
       tar-out / "$OUT/fedora-root.tar" numericowner:true acls:true selinux:true xattrs:true
   tar --acls --selinux --xattrs --xattrs-include='*' --numeric-owner \
       -xpf "$OUT/fedora-root.tar" -C "$FEDORA_ROOT"
   ```

2. 在工作站生成板级文件。脚本使用上一步的签名模块和 Tux 素材，交叉编译按键程序并生成提示音。目标 Fedora 需安装 `alsa-ucm`，生成器会补入 J2 板载扬声器与双麦的 HiFi 配置。关机提示与 U-Boot 首屏共用 JetBrains Mono 24×48 点阵。编译器默认 `aarch64-linux-gnu-gcc`，可用 `CC` 指定可执行文件。将 `LAYOUT` 指向独立的新目录，在支持文件能力、ACL 与 SELinux 扩展属性的文件系统上以 root 复制 Fedora 和板级文件：

   ```sh
   cmi/make-fedora-overlay "$MODULE_DIR" "$OUT/uboot" "$MODEM_FW" "$VENDOR_FW" "$OUT/overlay"
   FEDORA_ROOT="$LAYOUT/srv/$ROOT_ID"
   mkdir -p "$FEDORA_ROOT"
   if [ -n "${FEDORA_MOUNT:-}" ]; then
       rsync -aHAXx --numeric-ids "$FEDORA_MOUNT/" "$FEDORA_ROOT/"
   fi
   rsync -aHAX --chown=0:0 "$OUT/overlay/" "$FEDORA_ROOT/"
   printf '%s\n' "$ROOT_ID" > "$FEDORA_ROOT/etc/cmi-root-id"
   ```

3. 补齐目标根中的固件。通过 Fedora 包管理器安装适配该版本的 `linux-firmware` 子包（包括高通及 Atheros 固件）、`wireless-regdb`、NetworkManager Wi-Fi、OpenSSH Server、BlueZ、ALSA 工具和 Python 3。检查 QCA6390 的 `ath11k/QCA6390/hw2.0/{amss.bin,board-2.bin,m3.bin}`，蓝牙使用 `qca/` 固件。上一步的生成器已将 J2 原厂 ADSP 的 `adsp.mdt` 与同套 `adsp.b*` 放到根内 `/usr/lib/firmware/qcom/cmi/`。Iris 使用 `qcom/vpu/vpu20_p4.mbn` 及配套分段，Adreno 使用原厂 vendor 的 `a650_zap.elf`。生成器将这两组板级覆盖文件分别放入 `/usr/lib/firmware/updates/7.3.7/qcom/vpu/` 和 `/usr/lib/firmware/updates/7.3.7/qcom/sm8250/a650_zap.mbn`。[GPU 固件核验](fedora.md#fedora-j2-的-adreno-650-与启动告警试验) · [可选的媒体 RPM 构建](fedora.md#fedora-原生构建-cmi-ffmpeg)
4. 确认目标根已装 `policycoreutils`、`selinux-policy-targeted`（工作站需要提供 `setfiles`）。仅在这份新建的根目录中清除官方 Raw 的挂载配置，启用 tty、USB SSH、无线和板级服务。首次启动前按目标 Fedora 策略为新文件补标签；下面的 `setfiles` 应在具备对应 SELinux 工具与策略兼容性的维护环境中运行。

   ```sh
   : > "$FEDORA_ROOT/etc/fstab"
   systemctl --root="$FEDORA_ROOT" set-default multi-user.target
   systemctl --root="$FEDORA_ROOT" mask systemd-repart.service systemd-repart.socket \
       multipathd.service multipathd.socket \
       initial-setup.service initial-setup-text.service systemd-firstboot.service kmsconvt@tty1.service
   systemctl --root="$FEDORA_ROOT" enable getty@tty1.service NetworkManager sshd bluetooth \
       cmi-usb cmi-wireless cmi-screen cmi-speakers cmi-volume-keys cmi-boot-tones \
       cmi-power-tones cmi-shutdown-screen
   setfiles -F -r "$FEDORA_ROOT" \
       "$FEDORA_ROOT/etc/selinux/targeted/contexts/files/file_contexts" "$FEDORA_ROOT"
   ```

5. 卸载准备根时挂入的 dev、proc、sys、run 等文件系统。`LAYOUT` 顶层只能有 `srv`，其中只放本次的 Fedora 子目录。脚本生成 4 GiB ext4，通过文件系统检查和根盘预检后才写出最终文件名。

   ```sh
   cmi/make-rootfs --fedora-subdir "$ROOT_UUID" "$ROOT_ID" "$LAYOUT" "$OUT/userdata.ext4"
   ```

## 写 userdata 前检查成品

在有 e2fsprogs、util-linux、Python 3 和 libext2fs 的工作站，用制作 initramfs 时的 UUID 和根标记检查未压缩的普通镜像文件：

```sh
cmi/check-rootfs "$OUT/userdata.ext4" --fedora-subdir "$ROOT_UUID" "$ROOT_ID"
```

预检要求切根前读取的目录、根标记、Fedora 身份文件和 systemd 直接存放在预期位置。切根后使用的模块、USB/SSH 单元和 shell 则按 Fedora 子目录根解析符号链接。已配置公钥的根盘可加 `--user root` 检查 shell 和公钥文件，需安装 ssh-keygen。配对机型、原厂固件、SELinux 权限和真实登录仍需另行验收。保留最终 boot 的摘要供 Fastboot 核对。自建根盘请设置 `WORK="$OUT"`、`REPO` 为仓库绝对路径，保留上面生成的 `BOOT_IMAGE` 和 `BOOT_SHA256`。在[设置管理员](use-image.md#在写盘前设置管理员)一节继续，个性化并校验工作副本后再决定是否写入手机。

在独立目录中使用仓库文件及缓存的上游输入，已构建 7.3.7 Image、166 个签名模块、Fedora initramfs 和 U-Boot/FIT。板级文件与最小测试目录组成的 4 GiB ext4 通过文件系统及配对预检，错误 UUID 与根标记均被拒绝。测试目录使用占位 init，完整 Fedora 用户空间的首刷、登录和拔线冷启动仍待实机验证。

## 已有 Linux 的升级与模块回退

在工作系统中记录 `findmnt -no SOURCE,FSROOT /`、`uname -r` 和实际加载的模块；机外保留能启动同一 Fedora 根的 boot 和配套文件。系统内运行 dnf upgrade 更新用户空间；切换板级内核另行打包并验收。试用相同 kernelrelease 的候选前，备份标准版本模块目录。维护机若另有扬声器专用模块树，或服务通过 insmod 直接加载其他文件，也要备份对应目录和文件。RAM 试启动只临时替换 boot，预先改在 userdata 的模块仍会生效。

按[板级内核构建说明](../README.md#升级板级内核)设置版本、源码摘要和输出目录。

```sh
scripts/download-build-kernel cmi-fedora "$VERSION" "$SOURCE_SHA256" "$BUILD_OUT"
LINUX_SRC="$BUILD_OUT/cmi-fedora-src"
KERNEL_OUT="$BUILD_OUT/cmi-fedora"
MODULE_DIR="$KERNEL_OUT/install/lib/modules/$VERSION"
```

用 `$KERNEL_OUT/Image`、上述模块目录和原根盘的 UUID 与标记[封装新版 boot](#封装启动镜像)。构建双入口时，保留旧版模块，在原命令后追加旧版 **原始 Linux boot v2** 的路径与摘要：

```sh
scripts/build-cmi-uboot "$UBOOT_ARCHIVE" "$OUT/linux-boot.img" "$RAW_SHA256" \
    "$LINUX_SRC/Documentation/images/logo.svg" "$JETBRAINS_TTF" "$OUT/uboot" \
    "$PREVIOUS_RAW_BOOT" "$PREVIOUS_RAW_SHA256"
```

两版须使用相同的 ABL DTB 表和启动参数，并以不同的 `uname -r` 并存模块。打包器校验 ABL 输入和最终镜像大小。校验失败时沿用单入口及机外旧 boot。手选旧版后，核对 `cmi.entry=previous`、`uname -r` 和根挂载。

使用 DNF5 的 Fedora 根可在 `/etc/dnf/libdnf5.conf.d/90-cmi-board-kernel.conf` 保存以下配置。日常升级会跳过 Fedora 通用内核及配套模块、EFI GRUB 和 shim 包。板级内核仍用配套 boot 和模块升级。

```ini
[main]
excludepkgs=kernel,kernel-core,kernel-modules*,kernel-devel*,kernel-debug*,kernel-uki*,grub2*,shim-aa64
```

用 `dnf --dump-main-config | grep '^excludepkgs'` 核对生效配置，再用 `dnf --cacheonly --assumeno upgrade` 预览已有仓库缓存中的事务。实机 Fedora 45 曾在通用 `kernel-core` 的安装后脚本等待约 3 分钟，且 `grub2-efi-aa64` 报找不到 `/boot/efi/EFI/fedora`。应用上述规则后，缓存预览仍列出 29 个用户空间更新，内核与 EFI 启动包均未进入事务。整轮升级耗时尚未复测。

给自己构建的内核增编外部模块时，`KBUILD_DIR` 指向该次 `$OUT/kernel/build`，原源码树仍需位于构建时的路径。`MOD_SRC` 为含 Kbuild 的外部模块目录，`MODULE` 为要签名的 .ko 绝对路径。在与原构建一致的工具链中执行：

```sh
make -C "$KBUILD_DIR" ARCH=arm64 LLVM=1 M="$MOD_SRC" modules
llvm-strip --strip-debug "$MODULE"
"$KBUILD_DIR/scripts/sign-file" sha512 "$KBUILD_DIR/certs/signing_key.pem" \
    "$KBUILD_DIR/certs/signing_key.x509" "$MODULE"
modinfo -F vermagic "$MODULE"
modinfo -F sig_key "$MODULE"
```

将 sig_key 和 vermagic 与同批已签名模块比对后，将模块装入目标根对应版本的模块目录并运行 depmod。只有二进制 boot 与恢复包的机主应建立自己的内核与模块组合并临时启动，自建内核会生成自己的签名密钥。

在原厂 Fastboot 核对机型，将本次枚举得到的序列号导出为 `ANDROID_SERIAL`。对上文生成并核对的最终镜像运行 `scripts/cmi-fastboot trial "$BOOT_IMAGE" "$BOOT_SHA256"`。实测 Fedora 根、USB 登录、无线网关和外设后，才用同一文件与摘要运行 install 模式。写后按镜像长度读回 boot 核对，再分别普通重启和拔线冷启动。失联时先从 recovery 核对根卷及子目录，恢复旧 boot 和它配套的模块，包括原服务使用的任何专用模块树。

新版 U-Boot 的 `Shutdown` 通过 Qualcomm PS_HOLD 请求关机。若命令返回，屏幕会显示 `Shutdown failed` 并回到菜单。一次带 `Shutdown test` 标记、直接进入菜单的 RAM 验证中，实屏确认正常关机，随后开机进入 Fedora 7.4.0。正式候选随后从 RAM 试启动，常规菜单的 `Shutdown` 也通过拔线实屏验收，屏幕正常熄灭并保持黑屏。写入后，持机人已确认拔线冷启动正常，USB SSH 核对了新启动轮次和 `cmi.entry=auto`。关机后插线唤醒仍待单独验收。

## 无线和服务器软件

按[服务器无线配置](../docs/server-profile.md#长期无线连接)设置 Wi-Fi 省电和自动重连。Fedora 根盘的软件取舍、七包卸载事务、PackageKit 缓存清理和实机复核见[cmi Fedora 软件审查](fedora.md#cmi-fedora-软件审查)。

## 启动和恢复架构

| 层次 | 当前实现 | 维护时的边界 |
|---|---|---|
| 原厂 ABL 与 boot | ABL 接受 Android v2，按机型选 Kona DTB 并应用原厂 overlay 24，再把控制权交给 U-Boot。 | 只在国行小米 10 Pro J2 验证。Linux 设备树与 U-Boot 自己用于读键、绘图的控制设备树分别维护。 |
| U-Boot 与 FIT | 菜单轮询实体音量减，支持默认启动、手选 Fedora、重启和关机。引导时停止 watchdog，从 FIT 取 Image 和 initramfs，通过 booti 交接。 | Fedora 用户空间的软件包更新不会替换 boot 分区中的 U-Boot 或内核。 |
| initramfs 与根盘 | 加载 UFS，按分区名称和本机文件系统 UUID 识别 userdata，挂载其 ext4，校验 Fedora 子目录根标记、系统身份及 systemd 后切根。 | 量产 Android 底包、Fedora 官方 ARM 磁盘镜像都不能直接提供本机的根标记、签名模块和板级固件。 |
| Fedora 用户空间 | systemd 多用户文本目标，SELinux Enforcing。NetworkManager 管理无线，板级服务建立 USB NCM。维护机的音频服务使用专用签名模块树，新建根盘使用标准版本模块目录。GPU 使用原厂 ZAP，视频和音频 DSP 各有配套固件。 | 同为 7.3.7 的两套模块也可能有不同签名或 build ID。备份 boot、配套模块、固件和服务；个人根盘另行备份。 |

## 当前保留版

**小米 10 Pro 国行 J2 · Fedora Server 45 aarch64 · Linux 7.4.0 · Adreno 650**。默认启动进入 Fedora 文本控制台。以下硬件功能记录沿用 7.3.7 的验收，7.4.0 的复测范围见默认 boot 段。完整恢复镜像绑定本机根卷，仅供同机维护。

**当前安装状态。** 维护机继续使用精简后的原 Fedora 根目录，已安装的 RPM 清单与 slim-r1 一致。另建的 slim-r1 根盘已通过离线校验，尚未写入手机或从该根盘冷启动。

**默认 boot。** 音量减菜单显示 `Fedora Server 7.4.0` 和 `Fedora Server 7.3.7`，倒计时自动启动 7.4.0。IPsec 版沿用原 U-Boot 和设备树，内核构建 ID 为 `f24018bc4b65675d16ee8c303a3ceca52bfef5d4`。写入后按镜像长度读回 126,930,944 字节，与候选镜像逐字节一致，SHA-256 为 `305606a33b5e79e361ba4309edb2e1c2a520693873798133f1c94df27d4da5d7`。仅在同一台维护机上执行 `sudo head -c 126930944 /dev/disk/by-partlabel/boot | sha256sum` 比对。

**IPsec 验收。** Fastboot RAM 试启动、写入后的普通重启和拔线冷启动均核对了内核构建 ID、173 个签名模块和[三个内建选项](#ipsec)。在手机上的两个临时网络命名空间之间用 veth 测试 ESP 传输模式，使用 AES-GCM 和手动配置的安全关联。IPv4、IPv6 各发出 3 个 ping 请求，均收到 3 个应答，两端双向 ESP 报文计数均增长。此次未测试外部 VPN 对端或 IKE 协商。开启 `verity` 的 userdata 根卷可正常读写，受保护的测试文件拒绝写入。ALSA 序列器、USB SSH、屏幕、音量键、扬声器和 Docker 服务正常，无线网关 3/3 可达。冷启动后蓝牙已上电，SELinux Enforcing，无失败的 systemd 单元。

**此前的 fs-verity 版。** 启用 fs-verity 的 7.4.0 构建 ID 为 `fcd5d45d2396e0918457d2f14759d1a01ff31f76`，保留原 U-Boot、设备树和 7.3.7 回退入口。按镜像长度读回 126,664,704 字节，SHA-256 为 `3853a4361e43d1c6ee874c4121fa6c4b4389f93b9549207786ed3bb644dca440`。此镜像含本机根卷标识，仅供同机核验。可在维护机上执行 `sudo head -c 126664704 /dev/disk/by-partlabel/boot | sha256sum` 比对。

**fs-verity 版验收。** Fastboot RAM 试启动、写入后的普通重启和拔线冷启动均核对了内核构建 ID 和 173 个签名模块。普通重启与拔线冷启动均从标准模块目录自动加载序列器，`aconnect -l` 可列出系统端口，MIDI 与 UMP 客户端模块均可加载。临时 ext4 卷上的测试文件成功启用 fs-verity、读取摘要、拒绝写入并在重新挂载后读出原内容。以上启动测试在 userdata 卷开启 `verity` 前完成。USB SSH、屏幕、音量键、扬声器和 Docker 服务运行，无线网关 3/3 可达。冷启动后蓝牙已上电，SELinux Enforcing，无失败的 systemd 单元。

**根卷 verity。** 随后在 7.4.0 下用 e2fsprogs 1.47.4 在线开启了维护机 userdata 卷的 `verity` 特性。根卷上的临时文件成功启用保护、读取摘要并拒绝写入，重新打开后内容一致。普通文件仍可追加写入，抽查的六个已有文件摘要不变。开启后的启动验证见上方 IPsec 验收。保留的 7.3.7 未编入 fs-verity，不能依赖它读取受保护文件，其启动兼容性尚未复测。

**早期 boot。** 安装含 PS_HOLD 关机修复的 U-Boot 后，从 boot 分区按镜像长度读回 126,595,072 字节，SHA-256 为 `905942f77793e92b9445d2af9993fc4a36ae0b35fa481a7ebfff1f07f863d222`。写后普通重启已确认默认进入 7.4.0、Fedora 子目录挂载及屏幕服务运行。冷启动后无失败的 systemd 单元，USB SSH 可用，无线网关 3/3 可达。两轮实机日志均记录了长按提示、松手后关机和 Tux 服务成功。冷启动记录到四条 WCD938x 耳机阻抗检测告警，板载声卡仍已注册。

**早期根盘模块。** 蓝牙应答修复通过更新签名的 `hci_uart.ko` 生效。三轮普通重启均核对了加载模块的 GNU build ID，为 `866e848ef6969090804aa6f4e5effe7dd5d57391`。音频模块包中，`soundwire_qcom` 的 build ID 为 `b9de2315d3d398a9a277e90f3faf85eda99bc54b`，含耳机状态只读修正的 `snd_soc_wcd938x` 为 `621aeee1c36b0ab62fe2a676deb31bf2568fa41a`。[蓝牙模块校验](fedora.md#qca6390-串口变速与命令应答) · [耳机检测模块校验](fedora.md#j2-耳机检测控件的状态恢复)

| 功能 | J2 实测范围 |
|---|---|
| 引导、屏幕与实体键 | 默认普通重启进入 Fedora tty1，SELinux Enforcing。Fedora 菜单版已实测居中 Hold / Release VOL− 提示、松键进菜单、音量键上下、电源键确认。菜单移动后两路功放增益保持原值。系统内音量键可同时调节双功放，电源键短按亮熄屏，闲置约 15 秒熄屏。 |
| 网络与容器 | USB NCM SSH、QCA6390 Wi-Fi 自动重连、无线网关连通。关闭 Wi-Fi 省电后，重连仍能取得 DHCP 租约。Podman Netavark 中的 v2rayA 2.5.17 实测 TUN 自动路由、HTTP 代理和 UDP DNS 重定向。 |
| 板载声音 | 双扬声器分端出声。较早的 Fedora 默认版在一次拔线关机、手动开机、接线过程中实听到四种提示音。最终双麦路由以 48 kHz 双声道连续录音 20 秒。另一次双音测试中，两路均拾音且无削波。 |
| 蓝牙 | AirPods Pro 配对、AAC 左右声道实听通过；HFP/mSBC 麦克风以 16 kHz 单声道采集 24 秒，有有效信号。首次切换通话模式曾遇传输错误。当前 HCI 模块通过三轮普通重启，六次初始化全部完成，变速应答告警和 UART 帧错误均为零。经典和低功耗蓝牙扫描通过，耳机播放与通话采集记录来自较早版本。 |
| 图形与视频 | Mesa 报告 FD650，EGL/GLES 绘制三角形并读回正确像素，GPU 运行时休眠后可再绘制。Fedora 原生 RPM `cmi-ffmpeg-8.1.3-4.fc45.aarch64` 提供 `ffmpeg` 命令；Iris 硬编 H.264、HEVC 并封装 AAC 音轨，320×240 样本的软硬解逐帧摘要相同。 |
| 时钟、温度与省电 | 维护机在[按本机计数器校准 RTC](fedora.md#fedora-j2-的-rtc-与-soc-温度候选)后，可在网络校时前从 PM8150 RTC 取得系统时间。实测 25 个 SoC 热区和 1 个电池热区。三个 CPU 调频域运行 schedutil，八核均有空闲状态计数增长。充电策略配置为 80% 暂停、50% 恢复，本次保留版尚未实测完整阈值循环。 |

### 已知问题与验收边界

**冷启动复测。** 按[两机验收步骤](../docs/phone-interaction-spec.md#实机验收)拔线关机，开机后核对启动 ID、蓝牙模块 build ID、Wi-Fi 网关和蓝牙上电状态。

- **延迟探测的 10 项设备。** 三轮重启中活动 SPMI 控制器均已绑定，剩余项目包括六个 GPIO 稳压器、显示和触摸供电、`regulator-dbb1` 与 `smp2p-npu`。下一步逐个核对依赖与使用方，确定哪些外设受影响。[设备树与节点清单](fedora.md#j2-的-spmi-与霍尔输入)
- **SoundWire 首次录音告警仍可复现。** 单独启用 ADC1 或 ADC4，TX 控制器均报告 `SWR read enable valid mismatch`（`0x200`）。端口号、字长和通道映射已修正；连续采集通过，告警的硬件原因仍未确定。[逐端口验证](fedora.md#j2-双麦录音的端口与通道修正)
- **PSCI 模式切换仍被固件拒绝。** 启动时请求平台协调（PC）模式返回 `-3 / DENIED`。八核可进入已登记的空闲状态，整机仅列出 `s2idle`。集群是否进入更深状态、拔线待机功耗和固件拒绝原因均未证实。
- **关机画面与插线唤醒。** 关机 Tux 服务已正常退出，仍需单独确认画面。USB 全程接入时曾由 CBL 再次唤醒，完全关机后插线启动待测。
- **实体外设。** 用磁铁靠近、移开验证霍尔开关的 `SW_LID` 上报；用蓝牙耳机复测 AAC 播放与 HFP/mSBC 麦克风；用有线耳机检查插拔后的阻抗、类型与实体按键。
- **长期与专项验证。** 当前组合还缺少编译与归档并发长测。早期候选在该负载下曾出现 RCU 停滞或意外重启。Vulkan、受控高温降频、整机深度休眠及 80% 停充、50% 恢复的完整循环也待实测。

构建依据与历次验证分别见 [Fedora 迁移](fedora.md#fedora-server-迁移验收)、[RTC 与热区](fedora.md#fedora-j2-的-rtc-与-soc-温度候选)、[GPU 与原厂 ZAP 固件](fedora.md#fedora-j2-的-adreno-650-与启动告警试验)、[音频、QRTR 与蓝牙修正](fedora.md#fedora-j2-的-soundwireqrtr-与蓝牙启动告警)。
