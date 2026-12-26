# raphael 上的 Debian 服务器

构建 U-Boot、首屏和控制台字体前，请安装 Pillow，执行 `export JETBRAINS_TTF="$TTF"`，其中 `TTF` 指向 JetBrains Mono v2.304 Regular 的绝对路径。部署关机画面前，在工作站运行 `scripts/raphael-boot-art font "$TTF" /tmp/menu-ascii-16x32.bin`，再把生成文件复制到手机的私有目录，在手机上将 `MENU_FONT` 设为该文件的绝对路径。

Redmi K20 Pro 维护机运行 Debian 13.8，默认内核为 Linux `7.4.0-raphael-r2`。按住音量减打开 U-Boot 菜单，可选择 `Debian 7.4.0-raphael-r2` 或 `Debian 7.3.7-raphael-r1`。7.4.0 的 RAM 候选通过 Wi-Fi、Vulkan 和 1080p30 视频测试。默认入口写入后，普通重启核对了根盘、USB SSH 和 Wi-Fi，并按镜像长度读回 638,976 字节，SHA-256 为 `5ede7800f6066a72e67bb7f5670fca02946a1a5f9fa5d8a1a55c9d6c15b465f1`。板载声卡仍偶发缺失。[板载音频](#扬声器音量与板载双麦) · [操作前准备与原厂恢复](../docs/preparation-and-recovery.md)

## 待办与验收

| 状态 | 项目 | 下次如何验收 |
|---|---|---|
| 已复现 | AirPods Pro 的 mSBC 宽带麦克风采样全零。A2DP 播放和 CVSD 窄带采集已通过。 | 固定耳机和声源，切换 CVSD、mSBC，定位宽带模式从哪里开始输出全零，修复后复测采样和语音回听。[蓝牙音频](#无桌面蓝牙音频) |
| 部分可用 | Sensor Core 已注册，固件写入 `temp.json` 仍被拒绝。 | 验证传感器能否持续输出随动作变化的读数，记录写请求对采样的影响。[传感器注册表](#传感器注册表) |
| 待实机验收 | 电池 40% / 80% 限充循环。 | 已有 18 次在 80% 请求暂停 USB 输入的日志，另有 6 次在同一服务运行期间先暂停、后恢复；恢复日志未记录电量。需连续记录上下阈值、电池净电流和充电状态。 |
| 待部署验收 | 原厂 Android 首装 Debian。 | 首装验证根盘、initrd、首次登录和恢复。 |
| 已复现 | 7.4.0 偶发声卡注册超时，自动重启 ADSP 有时能恢复。 | 核对超时轮次的 SLIMbus 应答与恢复服务结果。[板载音频](#扬声器音量与板载双麦) |
| 已调整 | 7.4.0 关机时先保存 ALSA 状态，有声卡或 SLIMbus 设备时跳过提前停止 ADSP。 | 拔线关机时核对 Tux 到黑屏的时间。[关机采集脚本](observe-shutdown) |

SIM 蜂窝数据按当前范围跳过。

7.4.0 已通过拔线冷启动，重连后核对了内核和关机服务。此次缺卡，未留存对应的关机日志。旧版 `7.3.7-raphael-r1` 冷启动还验证了 USB SSH、子目录根挂载、KASLR、四个远程处理器、无线网关和 [Vulkan](check-vulkan) 四帧输出。

## Debian 启动布局与内核包

先用 `findmnt -no SOURCE,FSROOT /` 和 `cat /proc/cmdline` 核对本机布局。维护机的 Debian 根在 userdata 子目录。曾检查的上游 `rootfs.img` 自带 GPT，直接写入 userdata 会覆盖现有布局。[Debian 根盘上游](https://github.com/GavinLiuOnline/xiaomi_raphael_build_rootfs)

| 位置 | 当前布局及回退所需文件 |
|---|---|
| `boot` | Android boot v0 封装的 U-Boot，默认启动 7.4.0，菜单可选 7.3.7。工作站另有升级前的完整 128 MiB 分区备份。 |
| `vendor` | 7.4.0 使用 `/linux-7.4.0/` 下的 `linux.efi`、`raphael.dtb` 和 `initrd.img`。7.3.7 使用 `/trial737/drmva01.efi`、`/trial737/venus01.dtb` 和 `/debian13trial/initrd.img`。 |
| `userdata` | 根为 `/var/lib/raphael-debian-trial/root`，内含板级固件、服务及 `/lib/modules/` 下的 `7.4.0-raphael-r2`、`7.3.7-raphael-r1`。U-Boot 按 GPT 分区名找到 userdata 并传递该卷的 UUID，initrd 根据 `boot=raphaeltrial` 切根。 |

从仓库根目录使用全新的 Linux v7.3.7 源树和输出目录构建：

```sh
scripts/build-kernel raphael "$LINUX_SRC" "$OUT"
```

产物为 `$OUT/linux.efi`、`$OUT/raphael.dtb`、`$OUT/install/lib/modules/7.3.7-raphael-r2`。源码 DTB 包含[固件布局](firmware-layout.dtsi)与 [Venus 编码窗口](venus-encoder-iova.dtsi)。ADSP 使用板级 `adsp.mbn`，modem 使用配套 `modem.mdt` 及分段固件。以 `rmtfs -s` 启动 modem 的服务通过 [wait-modem-suppliers](wait-modem-suppliers) 等待 IPA、Wi-Fi 和 rmtfs 设备就绪。[来源与署名](../SOURCES.md)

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

### 准备 R2 试启动

此流程适用于已能启动 R1 的 Debian 子目录根。先在 R1 中记录 `findmnt -no UUID,FSROOT /` 的两项值，供试启动后比对。将当前 boot、它实际引用的 vendor 文件和 R1 模块保存到机外并校验。取其中的工作 initrd 作为 `R1_INITRD`。维护机的路径见[启动布局](#debian-启动布局与内核包)。

在 Linux 工作站从仓库根目录执行，沿用上一节的 `unpack`。需要 GNU cpio、zstd、unmkinitramfs 和 lsinitramfs。[构建脚本](../scripts/build-raphael-initrd)从 R1 initrd 提取本机已验证的 `scripts/raphaeltrial`、固件和早期用户空间，将 R1 模块树替换为候选包内带依赖索引的 R2 模块树。它检查配置中的 UFS、PHY 和 ext4 内建支持、面板模块、GPU 固件及 U-Boot 的 128 MiB 大小限制。工作站已用维护机的 R1 initrd 和已校验的 R2 包跑通此步骤。重新解包后，切根脚本和早期固件与 R1 副本一致，594 个模块与 R2 包一致。此产物待实机 RAM 试启动。

```sh
set -eu
trial=$(mktemp -d)
scripts/build-raphael-initrd "${R1_INITRD:?请设置原机工作 initrd 副本的路径}" "$unpack/raphael" "$trial/initrd.img"
cp "$unpack/raphael/linux.efi" "$unpack/raphael/raphael.dtb" "$trial/"
(cd "$trial" && sha256sum linux.efi raphael.dtb initrd.img > SHA256SUMS)
```

在目标 Debian 根的 `/lib/modules` 下解开已校验的 `modules.tar.gz`，确认新目录名为 `7.3.7-raphael-r2`，保留原 R1 模块目录。若 `rmtfs.service` 使用 `/usr/local/libexec/wait-modem-suppliers`，备份后换成包内兼容两版的脚本。在核实已挂载的 vendor 分区上新建 `/trial737r2/`，将工作站 `$trial` 内的三个文件和清单复制进去。同步、卸载再重新挂载 vendor，在该目录运行 `sha256sum -c SHA256SUMS`，三项均匹配后再[构建 RAM 试启动入口](#自建-u-boot-临时直启-debian)。

## Debian 开关机画面、声音与电源插拔

开机 Tux 来自 initrd。将同一主题装入根系统，Plymouth 即可在关机或重启时唤醒面板并显示 Tux。准备一份本机已能显示 Tux 的 initrd 副本，把路径赋给 `INITRD`。在手机 Debian 的仓库根目录以 root 执行：

```sh
set -eu
apt-get install --no-install-recommends python3 alsa-utils plymouth plymouth-label initramfs-tools-core
stage=$(mktemp -d)
unmkinitramfs "${INITRD:?请指定已验证的 initrd 副本}" "$stage"
theme=$(find "$stage" -type f -path '*/themes/raphael-tux/raphael-tux.plymouth' -print -quit)
test -n "$theme"
dest=/usr/share/plymouth/themes/raphael-tux
install -d "$dest"
for asset in raphael-tux.plymouth raphael-tux.script tux.png; do
    install -m 0644 "$(dirname "$theme")/$asset" "$dest/$asset"
done
plymouth-set-default-theme raphael-tux
test "$(plymouth-set-default-theme)" = raphael-tux
install -Dm 0755 raphael/feedback.py /usr/local/libexec/raphael-feedback
install -m 0644 raphael/raphael-feedback.service /etc/systemd/system/
for action in poweroff reboot; do
    install -Dm 0644 raphael/plymouth-wake.conf "/etc/systemd/system/plymouth-$action.service.d/raphael-wake.conf"
done
systemctl daemon-reload
systemctl enable --now raphael-feedback.service
```

声卡可用时已实听[四种提示音](../docs/phone-interaction-spec.md)，播放后恢复 ALSA 路由。普通重启实屏显示开关机 Tux。拔线等五秒再接回，可用 `journalctl -b -u raphael-feedback` 核对 `played unplug`、`played plug`。启用持久日志后可用 `journalctl -b -1 -u raphael-feedback -u plymouth-reboot` 查上次重启，关机对应 `plymouth-poweroff`。

### 电源键与关机提示

短按电源键切换亮熄屏，默认亮屏 15 秒。按住 3 秒后，屏幕以 U-Boot 同款 JetBrains Mono 16×32 点阵显示 `Release POWER to shut down`，松手后发起关机。首次部署新版时，在手机上的仓库根目录以 root 安装程序和字形。

```sh
install -Dm755 raphael/screen.py /usr/local/sbin/raphael-screen.py
install -Dm644 "$MENU_FONT" /usr/local/share/raphael/menu-ascii-16x32.bin
install -Dm644 raphael/font/OFL.txt /usr/local/share/raphael/OFL.txt
install -Dm644 raphael/raphael-screen.service /etc/systemd/system/raphael-screen.service
systemctl daemon-reload
systemctl enable raphael-screen.service
systemctl restart raphael-screen.service
```

用 `journalctl -b -u raphael-screen` 核对提示和松手顺序。重启后查上次关机用 `-b -1`，先用 `journalctl --list-boots` 核对轮次。[两机验收步骤](../docs/phone-interaction-spec.md#实机验收)

## 构建并保留两个内核入口

日常 Debian 软件包通过 APT 更新。U-Boot 从 vendor 的固定路径加载板级内核和 initrd，Debian 的通用内核包更新不会切换这两个菜单入口。板级内核按下列流程升级。

按[板级内核构建说明](../README.md#升级板级内核)设置版本、源码摘要和输出目录。记录 userdata UUID 和 FSROOT，离机备份现有 boot、vendor 启动文件和配套模块。

```sh
scripts/download-build-kernel raphael "$VERSION" "$SOURCE_SHA256" "$BUILD_OUT"
KERNEL_OUT="$BUILD_OUT/raphael"
KERNEL_RELEASE="$VERSION-raphael-r2"
scripts/build-raphael-initrd "$WORKING_INITRD" "$KERNEL_OUT" \
    "$KERNEL_OUT/initrd.img" "$KERNEL_RELEASE"
(cd "$KERNEL_OUT" && sha256sum linux.efi raphael.dtb initrd.img > SHA256SUMS)
```

制作 initrd 需要 Python 3 和 kmod。脚本沿用原 initrd 中的早期模块及其依赖，其余模块在切根后加载。

将新版模块从 `$KERNEL_OUT/install/lib/modules/$KERNEL_RELEASE` 装入同一 Debian 根中的对应版本目录。把经过摘要校验的三个启动文件放入 vendor 上独立的 `/linux-$VERSION/`。若该版本目录已存在，先确认它是否被任何工作入口引用。`PREVIOUS_EFI`、`PREVIOUS_DTB` 和 `PREVIOUS_INITRD` 取当前工作版实际使用的 vendor 绝对路径，`PREVIOUS_RELEASE` 取该版的 `uname -r`。构建出的镜像自动启动新版，音量减菜单会列出 Debian 和各自的内核版本。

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

按[临时直启流程](#自建-u-boot-临时直启-debian)校验镜像，从 RAM 分别试两个入口，并核对原有板级功能。

## 自建 U-Boot 临时直启 Debian

以下命令在工作站的仓库根目录执行。准备 GNU make、主机 C 工具链、patch、`gcc-aarch64-linux-gnu`、bison、flex、bc、swig、Python 3 开发头文件、pyelftools、setuptools、OpenSSL 和 GnuTLS 开发头文件、xxd、device-tree-compiler、gzip 及 AOSP mkbootimg。构建工具校验固定的板级源码归档并编译[直启环境](debian-uboot.env)。

以下示例从 vendor 的独立目录加载 R2 的三个文件。输出目录须尚不存在。

```sh
curl -fL https://codeload.github.com/GavinLiuOnline/xiaomi_raphael_uboot/tar.gz/b5e36b80ecf58b00f4f4245cf411d73ed36832d5 -o /tmp/raphael-uboot-src.tar.gz
OUT=/tmp/raphael-uboot-r2
RAPHAEL_KERNEL_FILE=/trial737r2/linux.efi RAPHAEL_DTB_FILE=/trial737r2/raphael.dtb \
    RAPHAEL_INITRD_FILE=/trial737r2/initrd.img \
    scripts/build-raphael-uboot /tmp/raphael-uboot-src.tar.gz "$OUT"
(cd "$OUT" && sha256sum -c SHA256SUMS)
```

若原机 cust 中有 EFI 目录，一并离机备份。确认原系统可启动，再进原厂 Fastboot，用 `fastboot devices` 核对设备。在同一 shell 运行：

```sh
export ANDROID_SERIAL="${SERIAL:?请设置已核对的 Fastboot 序列号}"
BOOT_SHA256=$(cut -d' ' -f1 "$OUT/SHA256SUMS")
scripts/raphael-fastboot trial "$OUT/raphael-debian-uboot.img" "$BOOT_SHA256"
```

试启动后，在手机 Debian 中以 root 执行下列检查。`R1_UUID` 与 `R1_FSROOT` 取自升级前的记录。`R2_DTB` 指向从工作站传入并按候选包摘要校验的 `raphael.dtb`。需要 device-tree-compiler 提供的 fdtget。U-Boot 会填写启动参数和随机种子，因此从内核导出的 DTB 读取 Venus 的 IOVA 属性，与候选文件中的同一属性比较。

```sh
set -eu
test "$(uname -r)" = 7.3.7-raphael-r2
test "$(findmnt -no UUID /)" = "${R1_UUID:?请设置原 userdata UUID}"
test "$(findmnt -no FSROOT /)" = "${R1_FSROOT:?请设置原 Debian 根路径}"
tr ' ' '\n' < /proc/cmdline | grep -Fx raphael.uboot=direct-v1
test -s /lib/modules/7.3.7-raphael-r2/modules.dep.bin
node=/reserved-memory/venus-secure-nonpixel-iova
expected=$(fdtget -t x "${R2_DTB:?请设置已校验的候选 DTB 路径}" "$node" iommu-addresses)
actual=$(fdtget -t x /sys/firmware/fdt "$node" iommu-addresses)
test -n "$expected"
test "$actual" = "$expected"
```

在 R2 上复测 USB SSH、无线网关、[Vulkan](check-vulkan)和[四项 1080p30 视频比对](#venus-视频)。用 `journalctl -k -b -g KASLR` 检查 `KASLR enabled`，用 `systemd-run --wait --pipe chrt -r 1 true` 验证实时调度。菜单系列共用 `raphael.uboot_revision=debian-2`，保留本次试启动镜像的摘要。[U-Boot 随机数修复](uboot-prng.patch)

**实体按键菜单。** 平时四秒后自动直启 Debian。要进菜单，松开电源键，按住音量减，等首屏的 `Hold VOL- for U-Boot menu` 变为 `Release VOL- to open menu` 后松手。音量键选择 Debian 内核、`Restart` 或 `Shutdown`，短按电源确认。手选 Debian 时命令行包含 `raphael.uboot_menu=volume-down`。加载失败回到 U-Boot 时，屏幕显示失败步骤或 vendor 路径，五秒后返回菜单。维护机拔线实测：手选 Restart 后重新出现首屏，手选 Shutdown 后黑屏保持 30 秒，随后按键开机、上下导航并选择 Start Debian。进入 Debian 后确认了手选标记，整轮菜单操作前后扬声器控件均为 10/20。需要早期串口日志时，用新的输出目录在构建命令末尾加 `--usb-log`，准备工作站的 USB ACM 读取权限；此诊断版会等待工作站连接。

**写为默认及恢复。** 上面的 R2 内核、根挂载、DTB 和功能复测均通过，且已验证音量减菜单和离机备份后，回到原厂 Fastboot，用同一镜像和摘要写入 boot：

```sh
scripts/raphael-fastboot install "$OUT/raphael-debian-uboot.img" "$BOOT_SHA256"
```

重启后再次确认入口、DTB 和根目录，并按镜像实际长度逐字节比对 boot 读回。回退时，在原厂 Fastboot 核对 product 及完整 boot 备份的摘要，执行 `fastboot -s "$ANDROID_SERIAL" flash boot "$ORIGINAL_BOOT"`，成功后再执行 `fastboot -s "$ANDROID_SERIAL" reboot`。

### 关机采集与服务顺序

重启前在工作站执行 `ssh "$ADMIN@$PHONE" sh -s < raphael/observe-shutdown`，记录输出目录。[采集脚本](observe-shutdown)在手机上独立运行，每两秒记录 systemd 任务和不可中断睡眠进程，最多 150 次。重启后对照 `exit.jobs`、`exit.journal` 与工作站的 USB 断开和恢复时间。

**7.4.0 关机顺序。** 声卡已注册时，曾在软件重启中卡住超过 110 秒。提示音已正常退出，提前停止 ADSP 的进程在移除 WCD934x 设备时进入 SLIMbus 运行时恢复路径，同时 `alsactl` 正在访问混音控件。跳过提前停止 ADSP 的对照轮次中，USB 在约 3 秒后断开。

[关机服务](raphael74-shutdown-order.service)等提示音、ALSA 状态保存和音频恢复服务退出后，再[检查音频设备](stop-adsp)。有 Raphael 声卡、SLIMbus 总线上仍有设备或无法读取总线目录时，保留 ADSP 交给系统处理。缺卡且总线为空时才在 `rmtfs` 之前停止 ADSP，避免 modem 退出时等待 ADSP 应答约 22 秒。部署后连续三次缺卡状态的软件重启均正常返回 Debian，USB 分别在约 8、7、8 秒后断开。

更新已运行的服务时用 `daemon-reload` 载入顺序，直接重启该服务会执行停止 ADSP 的检查。

```sh
install -Dm755 raphael/stop-adsp /usr/local/libexec/raphael74-stop-adsp
install -Dm644 raphael/raphael74-shutdown-order.service /etc/systemd/system/raphael74-shutdown-order.service
systemctl daemon-reload
systemctl enable --now raphael74-shutdown-order.service
```

**首屏与控制台字体。** 小 Tux 首屏与 U-Boot 菜单共用 JetBrains Mono v2.304 Regular 的 16×32 ASCII 点阵，输出附带 `FONT-LICENSE.txt`。首屏生成器只接受已验证布局的 64 MiB 原机 logo 备份，SHA-256 为 `ddf4084aa073549d5a9f26717f3e32abcb48389218b43bc053056288b6d6e9b8`。以下命令在工作站生成新文件。若要安装 logo，需另行核对设备、logo 分区及候选摘要。[字体上游](https://github.com/JetBrains/JetBrainsMono/tree/v2.304) · [字体许可](font/OFL.txt)

```sh
scripts/raphael-boot-art logo "$ORIGINAL_LOGO" /tmp/raphael-menu-logo.img
sha256sum /tmp/raphael-menu-logo.img
```

重建点阵时，用 Pillow 和上游 `fonts/ttf/JetBrainsMono-Regular.ttf` 运行 `scripts/raphael-boot-art font "$TTF" /tmp/menu-ascii-16x32.bin`。生成 Debian 控制台字体时，使用工作站 `console-setup-linux` 提供的基底字体：

```sh
scripts/raphael-boot-art tty-font /usr/share/consolefonts/Lat15-Terminus32x16.psf.gz /tmp/raphael-16x32.psf
```

把生成文件复制到手机的 `/tmp` 后，以 root 执行：

```sh
apt-get install --no-install-recommends kbd
install -Dm 0644 /tmp/raphael-16x32.psf /usr/local/share/consolefonts/raphael-16x32.psf
setfont -C /dev/tty1 /usr/local/share/consolefonts/raphael-16x32.psf
install -d /etc/systemd/system/getty@tty1.service.d
printf '%s\n' '[Service]' 'ExecStartPre=-/usr/bin/setfont -C /dev/tty1 /usr/local/share/consolefonts/raphael-16x32.psf' > /etc/systemd/system/getty@tty1.service.d/raphael-font.conf
systemctl daemon-reload
stty -F /dev/tty1 size   # 73 行、67 列
```

## Debian 服务器优化记录

Wi-Fi 关闭省电后通过 wlan0 访问网关 3/3。PM8150 RTC 的 `hctosys` 为 1，系统注册了 28 个热区。

**图形。** 原 R1 内核的 Turnip 可报 `VK_ERROR_DEVICE_LOST`。维护机的 [Adreno 修正](adreno-va-layout.patch)已通过 GLES 像素读回、Mesa 26.1.6 的 Vulkan 队列提交与缓冲区读回，四帧最近邻缩放结果与软件参考逐帧一致。手机装好 Debian 的 `ffmpeg` 和 `mesa-vulkan-drivers` 后，在仓库根目录执行 `sh raphael/check-vulkan`。[测试脚本](check-vulkan)

### USB 重连

在此前接线的三次普通重启中，USB 于 18.8–21.9 秒重新枚举，SSH 于 26.3–29.4 秒恢复。USB NCM 手机端地址为 `172.16.42.1`。现有 Debian 使用 `usb-ncm.service` 启动 gadget，NetworkManager 的 `USB-NCM` 连接负责手机端地址。在采用这一布局的手机上，从仓库根目录安装新版脚本。下次开机时，脚本在关联 NCM 功能与 USB 配置前，按本机 machine-id 派生主机端和设备端各自的固定 MAC。

```sh
install -Dm755 raphael/setup-usb-ncm /usr/local/sbin/setup-usb-ncm.sh
```

维护机的 NetworkManager 配置文件使用 `[connection]` 下的 `autoconnect=true`。旧文件写作 `yes` 时，重新加载会报告布尔值无效。修改后可用 `nmcli connection load /etc/NetworkManager/system-connections/USB-NCM.nmconnection` 重读，并用 `nmcli -g connection.autoconnect connection show USB-NCM` 核对。

在使用 systemd-networkd 的 **Linux 工作站**从仓库根目录执行一次。网卡重新枚举时，networkd 将分配 `172.16.42.2/30`。

```sh
sudo install -m644 network/25-raphael-usb.network /etc/systemd/network/
sudo networkctl reload
```

手动配置时，用 `ip -br link` 找到此次枚举的接口，将接口名赋给 `USB_IF`，再执行：

```sh
sudo ip link set dev "$USB_IF" up
sudo ip address replace 172.16.42.2/30 dev "$USB_IF"
ip route get 172.16.42.1
ssh "$ADMIN@172.16.42.1"
```

`ADMIN` 为手机上已授权的账号。[工作站配置](../network/25-raphael-usb.network)匹配实测的 `cdc_ncm`、`ID_VENDOR=xiaomi-raphael` 和 `ID_MODEL=NCM`。`networkctl status "$USB_IF"` 可核对实际使用的配置文件和地址。

### TUN 隧道

手机独立网络命名空间中的临时 TUN 通过了 32、512、1,400 字节的 IPv4/UDP 双向逐字节比对。另用 OpenSSH 在手机的两个隔离网络命名空间之间建立加密 TUN，两侧路由均指向隧道，两方向各 3 个 1,200 字节 ICMP 负载全部收到。

### 扬声器音量与板载双麦

在手机 Debian 的仓库根目录以 root 执行。沿用上文的 raphael-feedback 服务。板载播放经 TFA9874，软件音量作用于 `raphael_speaker` PCM，最大增益为 0 dB。播放提示音或 WAV 时，程序会打开扬声器路由，结束后恢复。引用原始 `hw:` 设备的应用会直接使用硬件 PCM。

```sh
apt-get install --no-install-recommends python3 alsa-utils util-linux
install -Dm644 raphael/70-raphael-speaker.conf /etc/alsa/conf.d/70-raphael-speaker.conf
install -Dm755 raphael/feedback.py /usr/local/libexec/raphael-feedback
install -Dm755 raphael/volume-keys.py /usr/local/libexec/raphael-volume-keys
install -Dm644 raphael/raphael-volume-keys.service /etc/systemd/system/raphael-volume-keys.service
install -Dm755 raphael/record-mics /usr/local/bin/raphael-record-mics
install -Dm755 raphael/recover-audio /usr/local/libexec/raphael-recover-audio
install -Dm644 raphael/raphael-audio-recovery.service /etc/systemd/system/raphael-audio-recovery.service
systemctl daemon-reload
systemctl enable --now raphael-audio-recovery.service
systemctl restart raphael-feedback
systemctl enable --now raphael-volume-keys
raphael-record-mics 5 > /tmp/raphael-mics.wav
/usr/local/libexec/raphael-feedback play /tmp/raphael-mics.wav
amixer -c Raphael sget 'Raphael Speaker'
```

实测实体音量减将扬声器控件从 20 降至 18，重启后仍为 18。板载双麦使用原厂 `handset-mic` 的 ADC3、ADC1，经 SLIMbus TX0/TX1 录制 48 kHz 双声道。三次普通启动均录满 5 秒，两路均拾到 750/1250 Hz 测试音，无削波，测试后混音控件已还原。

- **无声卡。** 查看 `/proc/asound/cards`、`/sys/kernel/debug/devices_deferred` 和 `journalctl -b -u raphael-audio-recovery`。[开机恢复服务](raphael-audio-recovery.service)每 3 秒检查一次，最多等待约 90 秒。缺卡且本轮 ADSP GLINK 请求超时时，满足以下任一条件才[重启 ADSP](recover-audio)。
  - SLIMbus QMI 选择实例失败，返回 `-110`。
  - ADSP 子系统事件应答超时，且声卡延迟探测报 `SLIM Capture 1: codec dai not found`。7.4.0 冷启动实测此时 SLIMbus 控制器已绑定，总线上没有设备。手动重启 ADSP 后播放和录音节点出现，开机音播放命令成功。

  每次开机最多自动重启一次 ADSP。重启后最多等约 20 秒检查播放和录音设备。离线等待 3 秒再启动的对照试验有成功也有失败，未保留该延时。7.4.0 上在 QMI 失败后卸载 `slim_qcom_ngd_ctrl` 曾触发 `slim_unregister_controller` 的 `ida_free` 警告，请勿用卸载模块作为恢复手段。两版 RAM 诊断内核成功时均收到并匹配 SLIMbus 应答。7.4.0 的受控失败轮次未在 QRTR 收包点观察到该应答，根因仍待定位。7.3.7 的历史日志也记录过同样的超时。
- **有声卡但静音。** 曾在两个 ADC 已上电、PCM 为 RUNNING 时录得双路全零。用已知声源录音，执行 `ffmpeg -hide_banner -i /tmp/raphael-mics.wav -af astats -f null -` 检查左右声道峰值。两路均为 `-inf` 时保留该轮录音、混音控件和内核日志。

7.3.7 保留版在冷启动前后各录满 5 秒，控件均复原。第一路在两个时段分别拾到 750 和 1250 Hz，两次录音都没有削波。第二路的最大峰值出现在录音起点。另在手选 Debian 后按第一路确定的发声时段分析，第二路的两次 750 Hz 幅度为 4.65、4.38（静音段中位数 0.4），两次 1250 Hz 为 1.6、1.1（静音段 0.2）。第二路也有同步响应，电平较弱。

维护机仍使用 Debian 板级固件。与同机型 EEA 线刷包比对，15 个 ADSP 分段中有 12 个不同，modem 的 MDT 也不同。

### 无桌面蓝牙音频

在手机 Debian 的仓库根目录以 root 执行。脚本创建专用账号，启用其用户管理器的开机驻留，WirePlumber 仅管理蓝牙音频。通过 `bluetoothctl` 配对自己的耳机后，用该账号的 `wpctl status -n` 查看实际播放及通话节点。

```sh
apt-get install --no-install-recommends bluez pipewire wireplumber libspa-0.2-bluetooth pipewire-bin dbus-user-session rtkit
raphael/setup-btaudio
bluetoothctl show
uid=$(id -u raphael-btaudio)
runuser -u raphael-btaudio -- env XDG_RUNTIME_DIR="/run/user/$uid" \
    DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$uid/bus" wpctl status -n
```

| AirPods Pro 模式 | R1 实测 |
|---|---|
| `a2dp-sink`（SBC） | 左右声道链路均活动，佩戴者听到提示音。 |
| `headset-head-unit-cvsd`（窄带） | 约 16 秒采样中有 156,452 个非零样本，峰值 4,914。另录 10 秒短句，经 A2DP 回放后可辨认。 |
| `headset-head-unit`（mSBC 宽带） | 已复现两次全零。最近一次耳机保持连接，255,289 个样本全零。通话可选 CVSD。 |

**RTKit 按需启用。** 普通调度已通过播放与窄带录音。若高负载通话出现掉音，可对 `raphael-btaudio` 临时放行 `org.freedesktop.RealtimeKit1.acquire-real-time` 和 `org.freedesktop.RealtimeKit1.acquire-high-priority`，重启该账号的 PipeWire、WirePlumber，在相同负载下比较后决定是否保留。

R1 在 A2DP 实播时，两项 `pkcheck` 均返回 0，两个服务各有一条 `data-loop.0` 获得 `SCHED_RR` 优先级 20。撤回规则并重启服务后，两项检查均返回 1，线程恢复普通调度（TS）。用 `ps -L -u raphael-btaudio -o pid,tid,cls,rtprio,ni,comm` 与 `journalctl -b -u rtkit-daemon -o cat` 对照相同线程 ID。本次只测了授权和调度，延迟与掉音改善仍需测量。

### 传感器注册表

维护机有 158 个本机注册表文件，位于 `/usr/share/qcom/sensors/registry/registry/`，上一级另有 `sns_reg_version`。Debian 13 的 hexagonrpcd 0.3.2-2 在虚拟目录里又加了一层 `registry`，并在主机上查找 `sns_reg.conf`；本机提取的文件名为 `sns_reg_config`。[raphael 只读映射补丁](hexagonrpc-registry.patch)适用于上述布局。请先核对本机资源，保留其校准数据。

维护机在 Debian 对应版本的源码上应用补丁，使用 Meson 构建并通过 `iobuffer` 和 `hexagonfs` 两项测试。单独安装的 `/usr/local/libexec/raphael-hexagonrpcd` 使用 `-f /dev/fastrpc-sdsp -d sdsp -s`，沿用发行版 systemd 单元的 `fastrpc` 账号和文件系统保护。完整启动后，固件成功读取配置与版本标记，注册了 Snapdragon Sensor Core 服务。固件对 `temp.json` 的写请求仍被只读接口拒绝；这项测试只覆盖注册表读取和服务注册。

### Venus 视频

维护机使用 Debian 13 的 FFmpeg 7.1.6。以下命令在手机上生成 16 帧短片，检查帧数，并逐字节比较软件解码与 Venus 硬解输出的 YUV 像素。`--decode-only` 用 libx264 或 libx265 生成独立输入，默认模式用 Venus 硬编码。日志会列出实际选用的 `qcom-venus` 设备。

```sh
apt-get install --no-install-recommends ffmpeg
install -Dm755 raphael/check-video /usr/local/bin/raphael-check-video
raphael-check-video --decode-only
raphael-check-video
raphael-check-video --full-hd --decode-only
raphael-check-video --full-hd
```

Debian 13.8 的发行版 FFmpeg 7.1.6 已通过上述四条命令；可用发行版包更新 FFmpeg，升级后按同一流程复测。7.3.7 保留版重启后的 1080p30 硬编硬解及独立硬解均逐帧通过。此前另以 5 Mbit/s 硬编 10 秒，两种码流各解出 300 帧，完整像素摘要与软解一致。

`scripts/build-kernel raphael` 包含以下板级修复。维护机的三个 Venus 模块位于 `/lib/modules/7.3.7-raphael-r1/updates/raphael-venus/`，可分别用 `modinfo -n` 核对 `venus_core`、`venus_enc`、`venus_dec` 的加载路径。

| 修复 | 验证依据 |
|---|---|
| [编码器 IOVA 窗口](venus-encoder-iova.dtsi)限制持久缓冲区地址，解决 `ERANGE`。 | R1 包的 `venus01.dtb` 已通过 320×240 实测。R2 将该窗口编入 `raphael.dtb`。 |
| [编码队列](venus-buffer-counts.patch)按固件要求协商缓冲区数量，解决 `VIDIOC_REQBUFS` 的 `EINVAL`。 | H.264 和 HEVC 的 1080p30 连续 30 轮硬编硬解成功。 |
| [解码格式查询](venus-decoder-source-change.patch)等待 IRIS1 首次格式变化通知。 | 原模块对同一 HEVC 短片 20 次中两次输出零帧，修复后 80 次完整像素摘要均与软解一致。 |
| [IRIS1 版本解析](venus-iris-version.patch)识别固件版本 `1.2.45`。 | 热加载后版本读回正确，四项 1080p30 像素比对通过。 |
