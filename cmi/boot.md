# cmi 镜像制作与内核升级

先核对[启动布局](README.md#启动和恢复架构)和[工作站依赖](../docs/preparation-and-recovery.md#按任务准备工具)。本页使用公开的 Linux 7.3.7 基线，另见 [7.4.0 内核构建与验收](../docs/linux-7.4.md)。

| 起点 | 操作顺序 |
|---|---|
| 从源码准备首装 | [准备输入](#准备构建输入) → [提取固件](#提取-j2-板级固件) → [制作 initramfs](#配对根盘与-initramfs) → [封装 boot](#封装启动镜像) → [构建根盘](#准备-fedora-根目录) → [预检](#写-userdata-前检查成品) |
| 已有可启动的 Fedora | [升级前备份](#已有-linux-的升级与模块回退) → [双入口](#为已有根盘构建双入口) → [试启动与回退](#试启动与回退) |
| 仅更新用户空间或增编模块 | [DNF 与外部模块](#软件更新和增编模块) |

## 制作镜像

以下命令在 Linux 工作站的仓库根目录运行。先把 `OUT` 设置为源码树外新建的私有目录的绝对路径，把 `LAYOUT` 设置为 `$OUT/layout`。下文的输入变量均使用绝对路径，可以指向已校验的本地下载缓存。新建根卷时先确定 `ROOT_UUID` 和 `ROOT_ID`；两者会写入本地镜像。复用既有根卷时从该卷读取 UUID 和标记。下面的完整板级配置面向国行 J2 和 Linux v7.3.7；原有的 `build-kernel cmi` 仍提供基础构建。

### 准备构建输入

| 变量 | 内容与来源 |
|---|---|
| `LINUX_SRC` | 独立、干净的 Linux stable v7.3.7 源树，构建会在其中应用补丁。工具包括 LLVM/LLD、Rust 与 bindgen（配置启用了 Rust）、pahole、kmod、OpenSSL 和 Kbuild 主机依赖。[组件来源](../SOURCES.md) |
| `STOCK_BOOT`、`STOCK_DTBO` | 从国行 OS1.0.9.0.TJACNXM Fastboot ROM 的 images 目录提取 boot.img、dtbo.img。打包器核对两者摘要，从本地 dtbo.img 的 overlay 24 读取 J2 开关屏命令，再校验重建的 DTB 表。[原厂包及机型](../docs/preparation-and-recovery.md#去哪里下载线刷包) |
| `ALPINE_ROOT` | 用于制作早期启动环境的 Alpine aarch64 目录。只取其中的 `usr/bin/busybox` 和 `lib/ld-musl-aarch64.so.1`（若为链接，应指向该发行版的库）。切根后运行 Fedora Server。BusyBox 需要 mount、blkid、insmod 和 switch_root 等 applet。[Alpine 配方](../SOURCES.md) |
| `UBOOT_ARCHIVE`、`JETBRAINS_TTF` | 板级 U-Boot 固定版本的 tar.gz 和 JetBrains Mono v2.304 的 `fonts/ttf/JetBrainsMono-Regular.ttf`。另需 GNU make、aarch64-linux-gnu-gcc（含目标 libc 开发头）、dtc、fdtoverlay、cpp、patch、bison、flex、bc、swig、OpenSSL/GnuTLS 开发头、Python 3 开发头、pyelftools、setuptools、Pillow、rsvg-convert。两项输入由脚本核对摘要。[U-Boot 归档](https://codeload.github.com/GavinLiuOnline/xiaomi_raphael_uboot/tar.gz/b5e36b80ecf58b00f4f4245cf411d73ed36832d5) · [字体](https://github.com/JetBrains/JetBrainsMono/tree/v2.304) |

### 提取 J2 板级固件

在工作站解开同一份国行 ROM 后，将 `ROM_IMAGES` 设为其 images 目录。设置 `STOCK_BOOT="$ROM_IMAGES/boot.img"`、`STOCK_DTBO="$ROM_IMAGES/dtbo.img"`。下面使用 AOSP 的 simg2img、lpunpack、mtools 和 e2fsprogs，从镜像文件提取固件。命令只操作本机工作目录。已解出同版本固件的读者可直接设置 `MODEM_FW`、`VENDOR_FW`，两个目录分别包含 adsp/venus 文件和 a650_zap.elf。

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
KERNEL_OUT="$OUT/kernel"
MODULE_DIR="$KERNEL_OUT/install/lib/modules/7.3.7"
cmi/make-initramfs.sh "$ALPINE_ROOT" "$MODULE_DIR" "$OUT/initramfs.gz" \
    --fedora-subdir "$ROOT_UUID" "$ROOT_ID"
```

保留本次构建的源码、`$OUT/kernel/build` 和对应的编译工具版本，以便给同一内核增编模块。Kbuild 生成的签名私钥留在机主的私有构建目录，根盘只需已安装的模块。[补丁顺序与设备树](hardware.md#从源码重建时的补丁分组)

`cmi-fedora` 按 [Fedora 模块清单](fedora-modules)构建并签名 ALSA 序列器、MIDI 和 UMP 模块。[板级文件生成器](make-fedora-overlay)会拒绝 `$MODULE_DIR/kernel/` 下的符号链接。复制后，生成器检查必需模块是否齐全，并将 ALSA 核心和序列器模块的 vermagic 和签名密钥标识与 initramfs 所用的 UFS 模块比对。相同版本和密钥可用于多次构建，仍须从同一次构建取用内核和模块。升级时将同批 `$MODULE_DIR` 整目录安装到 Fedora 的 `/usr/lib/modules/<kernelrelease>/`，同版本替换前先按[模块回退说明](#已有-linux-的升级与模块回退)备份。

### 封装启动镜像

`--fedora-j2` 为三份 Kona DTB 加入实体音量键、霍尔开关、CPU、声卡与双麦、蓝牙与视频、RTC 与热区、Adreno 650 配置。工作站上的构建脚本用 mkimage 将同批 Image 和 initramfs 封入 FIT。请配套构建 U-Boot，它会在原厂 overlay 24 应用后处理旧 PMIC 升压节点，再加载 Linux。第一个摘要用于确认 U-Boot 的输入，第二个用于试启动最终镜像。[J2 的 SPMI 引用](hardware.md#j2-的-spmi-与霍尔输入)

```sh
cmi/make-boot.py "$STOCK_BOOT" "$STOCK_DTBO" "$KERNEL_OUT/Image" \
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

3. 补齐目标根中的固件。通过 Fedora 包管理器安装适配该版本的 `linux-firmware` 子包（包括高通及 Atheros 固件）、`wireless-regdb`、NetworkManager Wi-Fi、OpenSSH Server、BlueZ、ALSA 工具和 Python 3。检查 QCA6390 的 `ath11k/QCA6390/hw2.0/{amss.bin,board-2.bin,m3.bin}`，蓝牙使用 `qca/` 固件。上一步的生成器已将 J2 原厂 ADSP 的 `adsp.mdt` 与同套 `adsp.b*` 放到根内 `/usr/lib/firmware/qcom/cmi/`。Iris 使用 `qcom/vpu/vpu20_p4.mbn` 及配套分段，Adreno 使用原厂 vendor 的 `a650_zap.elf`。生成器将这两组板级覆盖文件分别放入 `/usr/lib/firmware/updates/7.3.7/qcom/vpu/` 和 `/usr/lib/firmware/updates/7.3.7/qcom/sm8250/a650_zap.mbn`。[GPU 固件核验](hardware.md#fedora-j2-的-adreno-650-与启动告警试验) · [可选的媒体 RPM 构建](fedora.md#fedora-原生构建-cmi-ffmpeg)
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

日常更新见[软件更新和增编模块](#软件更新和增编模块)。更换板级内核前记录 `uname -r` 和加载的模块，离机保存工作 boot、配套固件和模块目录，包括服务通过 insmod 直接加载的文件。RAM 试启动只临时替换 boot，预先改在 userdata 的模块仍会生效。

> [!WARNING]
> 维护机的 7.3.7 回退内核未编入 fs-verity，根卷开启 `verity` 后尚未复测。先在现有根卷上确认旧入口能启动并读取所需文件。本例适用于尚无 `/usr/lib/modules/7.3.7` 的系统，不能直接套用到现役双入口维护机。即使版本号相同，新构建的签名密钥也可能不同。

### 为已有根盘构建双入口

在手机上用 `findmnt -no UUID,FSROOT /` 和 `cat /etc/cmi-root-id` 记录 `ROOT_UUID`、`ROOT_ID`，确认挂载根为 `/srv/$ROOT_ID`。核对 `/dev/sda34` 的分区名为 userdata。保留本机原有固件和模块，不重建 userdata。

在工作站按[构建输入](#准备构建输入)准备原厂文件、Alpine 目录、U-Boot 和字体，按[板级内核说明](../README.md#升级板级内核)设置下载变量。将 `OUT` 设为新建空目录的绝对路径。已运行首页的 `both` 命令时，沿用 `BUILD_OUT`，跳过下方的 `scripts/download-build-kernel` 一行。双入口还需要已验收版的**原始 Linux boot v2**（`PREVIOUS_RAW_BOOT`）及可信摘要 `PREVIOUS_RAW_SHA256`。已封装 U-Boot 的 boot 分区备份只能用于恢复，不能用作原始 Linux 输入。

```sh
set -eu
VERSION=7.3.7
scripts/download-build-kernel cmi-fedora "$VERSION" "$SOURCE_SHA256" "$BUILD_OUT"
LINUX_SRC="$BUILD_OUT/cmi-fedora-src"
KERNEL_OUT="$BUILD_OUT/cmi-fedora"
MODULE_DIR="$KERNEL_OUT/install/lib/modules/$VERSION"
cmi/make-initramfs.sh "$ALPINE_ROOT" "$MODULE_DIR" "$OUT/initramfs.gz" \
    --fedora-subdir "$ROOT_UUID" "$ROOT_ID"
cmi/make-boot.py "$STOCK_BOOT" "$STOCK_DTBO" "$KERNEL_OUT/Image" \
    "$OUT/initramfs.gz" "$OUT/linux-boot.img" --fedora-j2 "$LINUX_SRC"
RAW_SHA256=$(sha256sum "$OUT/linux-boot.img" | cut -d' ' -f1)
scripts/build-cmi-uboot "$UBOOT_ARCHIVE" "$OUT/linux-boot.img" "$RAW_SHA256" \
    "$LINUX_SRC/Documentation/images/logo.svg" "$JETBRAINS_TTF" "$OUT/uboot" \
    "$PREVIOUS_RAW_BOOT" "$PREVIOUS_RAW_SHA256"
BOOT_IMAGE="$OUT/uboot/cmi-uboot.img"
BOOT_SHA256=$(sha256sum "$BOOT_IMAGE" | cut -d' ' -f1)
```

两版须使用相同的 ABL DTB 表和启动参数，并以不同的 `uname -r` 并存模块。打包器校验 ABL 输入和镜像大小。若不兼容，保留原 boot，先查明差异。把同批 `$MODULE_DIR` 安装到目标 Fedora 的新目录 `/usr/lib/modules/$VERSION/`，核对模块依赖及按版本存放的 GPU 和视频固件。按[试启动与回退](#试启动与回退)分别验证两个入口。

### 试启动与回退

在原厂 Fastboot 核对机型，将本次枚举得到的序列号导出为 `ANDROID_SERIAL`。对上文生成并核对的最终镜像运行 `scripts/cmi-fastboot trial "$BOOT_IMAGE" "$BOOT_SHA256"`。分别从 RAM 测试倒计时默认入口和手选旧版。核对 `/proc/cmdline` 中的 `cmi.entry=auto` 或 `cmi.entry=previous`、`uname -r`、根挂载、USB 登录、无线网关和外设后，才用同一文件与摘要运行 install 模式。写后按镜像长度读回 boot 核对，再分别普通重启和拔线冷启动。

同版本替换后如需回退，先在 recovery 核对 userdata UUID 和 Fedora 子目录，移开候选模块目录，完整恢复原版本目录及专用模块树，避免新旧文件混用。恢复原服务配置和固件后再启动旧 boot。若已写入候选 boot，按[恢复流程](../docs/preparation-and-recovery.md#刷写失败后怎样恢复)核验并刷回本机原件。

### 软件更新和增编模块

使用 DNF5 的 Fedora 根可在 `/etc/dnf/libdnf5.conf.d/90-cmi-board-kernel.conf` 保存以下配置。日常升级会跳过 Fedora 通用内核及配套模块、EFI GRUB 和 shim 包。板级内核仍用配套 boot 和模块升级。

```ini
[main]
excludepkgs=kernel,kernel-core,kernel-modules*,kernel-devel*,kernel-debug*,kernel-uki*,grub2*,shim-aa64
```

用 `dnf --dump-main-config | grep '^excludepkgs'` 核对生效配置，再用 `dnf --cacheonly --assumeno upgrade` 预览已有仓库缓存中的事务。实机 Fedora 45 曾在通用 `kernel-core` 的安装后脚本等待约 3 分钟，且 `grub2-efi-aa64` 报找不到 `/boot/efi/EFI/fedora`。应用上述规则后，缓存预览仍列出 29 个用户空间更新，内核与 EFI 启动包均未进入事务。整轮升级耗时尚未复测。

给自己构建的内核增编外部模块时，`KBUILD_DIR` 指向该次 `$KERNEL_OUT/build`，原源码树仍需位于构建时的路径。`MOD_SRC` 为含 Kbuild 的外部模块目录，`MODULE` 为要签名的 .ko 绝对路径。在与原构建一致的工具链中执行：

```sh
make -C "$KBUILD_DIR" ARCH=arm64 LLVM=1 M="$MOD_SRC" modules
llvm-strip --strip-debug "$MODULE"
"$KBUILD_DIR/scripts/sign-file" sha512 "$KBUILD_DIR/certs/signing_key.pem" \
    "$KBUILD_DIR/certs/signing_key.x509" "$MODULE"
modinfo -F vermagic "$MODULE"
modinfo -F sig_key "$MODULE"
```

将 sig_key 和 vermagic 与同批已签名模块比对后，将模块装入目标根对应版本的模块目录并运行 depmod。只有二进制 boot 与恢复包的机主应建立自己的内核与模块组合并临时启动，自建内核会生成自己的签名密钥。
