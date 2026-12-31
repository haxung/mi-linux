# raphael 硬件修复与验证

维护机运行 `7.4.0-raphael-r2`，文中的 R1 指历史版本 `7.3.7-raphael-r1`。请先核对[启动布局](README.md#debian-启动布局与内核包)。两个修复分别依赖 vendor 上的 initrd 和 boot 中的定制 U-Boot，单看 `uname -r` 无法确认。

| 检查对象 | 现役条件 |
|---|---|
| [RTC](#原生读写验收) | SDAM 长度 192，离线启动时 RTC 恢复 UTC |
| [Q6](#q6-声卡修复) | 提前加载的模块参数为 `Y`，声卡和 PCM 均已注册 |

其余测试见[图形](#adreno-图形)、[传感器](#传感器注册表)和[视频](#venus-视频)。

## 7.4.0 r2 原生 RTC 修复

**默认入口已切换到读写修复版 initrd。** 与旧入口共用 EFI、板级 DTB 和 `uname -r`。区分时看实际 SDAM 长度、RTC 注册日志和运行树中的 NVMEM 引用。

`qcom-spmi-sdam.c` 从 0x40 开始检查 128 字节的窗口，设备树的地址相对外设基址。7.4 的 NVMEM 核心先用提供者上报的长度 128 检查，导致 [0xbc, 0xc0) 被拒绝。[窗口补丁](sdam-window.patch)向核心报告窗口的结束位置，最多到寄存器空间末尾。此机上报 192，实际窗口仍为 [0x40, 0xc0)。保留驱动的地址、长度和只读寄存器检查，未改 NVMEM 核心、原偏移地址或 PMIC 时钟写权限。

### 原生读写验收

在手机上用以下命令核对提供者和单元。若编号不同，先按 `of_node` 找到 PM8150 的 `sdam@b100`。读取单元即可，不直接写入 sysfs。根盘补偿服务在设备树有 `nvmem-cells` 时跳过。

```sh
d=/sys/bus/nvmem/devices/spmi_sdam1
readlink -f "$d/of_node"
stat -c '%a %s' "$d/nvmem"
od -An -tu4 "$d/cells/rtc-offset@bc,0"
cat /sys/class/rtc/rtc0/since_epoch
date +%s
journalctl -b -k -o short-monotonic | grep rtc-pm8xxx
chronyc tracking
```

维护机先从 RAM 验证只读和读写两版，分别上报 `444 192` 和 `644 192`。Chrony 校时后，小于 30 秒的偏移变化可能延迟写回。再次从 RAM 启动读写版，确认单元已更新、联网前 RTC 恢复 UTC。写入 boot 后普通重启和拔线冷启动均保留偏移。

### 重建 RTC 试验镜像

**此流程只验证 RTC。** 生成的通用 boot 不含 [Q6 声卡修复](#q6-声卡修复)，请勿用它覆盖现役 boot。

在工作站仓库根目录设置以下绝对路径。

| 变量 | 输入 |
|---|---|
| `R2_SOURCE` | 与维护机匹配的 Linux 7.4.0 r2 板级源码独立副本 |
| `R2_BUILD` | 同批构建目录独立副本，含 `.config`、`vmlinux.o` 和构建工具 |
| `R2_INITRD` | 原 vendor 的 `/linux-7.4.0/initrd.img` 离机副本 |
| `JETBRAINS_TTF` | 按[直启流程](boot.md#自建-u-boot-临时直启-debian)导出字体路径，工作站安装 Pillow |
| `UBOOT_ARCHIVE` | [固定版本的 U-Boot 源码归档](boot.md#自建-u-boot-临时直启-debian) |

仓库内 7.3.7 补丁不能替代这些输入。使用 LLVM 19.1.7 无后缀工具、GNU make、patch、initramfs-tools-core、cpio 和 zstd。[构建脚本](../scripts/build-raphael-sdam-initrd)先比对原始模块，临时修改独立源树，重编同名模块，加入早期加载清单，再解包检查。脚本会更新构建目录，不要将其中的模块直接安装到根盘。

先用 `ro` 加上[禁写补丁](sdam-readonly.patch)，确认原单元的值与实测偏移吻合。只有在确认允许写回后才单独以 `rw` 重跑，使用新的输出目录。U-Boot 源码归档及依赖见[直启流程](boot.md#自建-u-boot-临时直启-debian)。

```sh
set -eu
mode=ro
out=$(mktemp -d "${TMPDIR:-/tmp}/trial-XXXXXXXX")
trial_dir="/rtc-$mode-${out##*/}"
scripts/build-raphael-sdam-initrd "$mode" "$R2_SOURCE" "$R2_BUILD" "$R2_INITRD" "$out/pack"
RAPHAEL_KERNEL_RELEASE="7.4.0-r2-sdam-$mode" \
RAPHAEL_KERNEL_FILE=/linux-7.4.0/linux.efi \
RAPHAEL_DTB_FILE=/linux-7.4.0/raphael.dtb \
RAPHAEL_INITRD_FILE="$trial_dir/initrd.img" \
RAPHAEL_FALLBACK_KERNEL_RELEASE=7.3.7-raphael-r1 \
RAPHAEL_FALLBACK_KERNEL_FILE=/trial737/drmva01.efi \
RAPHAEL_FALLBACK_DTB_FILE=/trial737/venus01.dtb \
RAPHAEL_FALLBACK_INITRD_FILE=/debian13trial/initrd.img \
    scripts/build-raphael-uboot "$UBOOT_ARCHIVE" "$out/uboot"
(cd "$out/pack" && sha256sum -c SHA256SUMS)
UBOOT_OUT="$out/uboot"
(cd "$UBOOT_OUT" && sha256sum -c SHA256SUMS)
printf 'vendor %s/initrd.img\n' "$trial_dir"
sha256sum "$out/pack/sdam74$mode/initrd.img"
```

**不要改动现役 `/sdam74rw/initrd.img`。** `sdam74ro`、`sdam74rw` 只是工作站输出目录名。每次重建都应使用本轮打印的独立 vendor 路径和同批 boot。若目标已存在，停止并重新生成试验入口。

离机备份并核对两个入口。获准部署后，在能访问本轮产物的维护环境中，将 `VENDOR_MOUNT` 指向已核实的 vendor 挂载点，确认 `findmnt` 显示的是目标分区。以下命令仅复制本轮 initrd：

```sh
(
    set -eu
    : "${VENDOR_MOUNT:?请设置 vendor 挂载点}" "${trial_dir:?请沿用本轮试验路径}"
    mountpoint -q "$VENDOR_MOUNT"
    test "$trial_dir" = "/rtc-$mode-${out##*/}"
    dest="$VENDOR_MOUNT$trial_dir"
    mkdir -- "$dest"
    cp -- "$out/pack/sdam74$mode/initrd.img" "$dest/initrd.img"
    sync
)
```

卸载并重新挂载 vendor，对 `"$VENDOR_MOUNT$trial_dir/initrd.img"` 运行 `sha256sum`，与工作站打印的摘要比对。按 [RAM 试启动与验收](boot.md#从-ram-试启动与验收)核对 `7.4.0-raphael-r2`，再做[RTC 读写验收](#原生读写验收)。**本试验只用 trial**。普通重启回到原 boot，已保存的 RTC 偏移仍会保留。

## Q6 声卡修复

**7.4.0 r2 启动缺卡。** 故障轮次中，ADSP 未消费队列的首条命令是 Q6 框架版本查询，SLIMbus 实例选择和 APR 接收缓冲区通告排在后面。[Q6 补丁](q6core-skip-version.patch)仅在 raphael 跳过可选的版本查询，保留 ADSP 就绪检查。在工作站按[试验输入](#重建-rtc-试验镜像)另备独立的 `R2_SOURCE` 和 `R2_BUILD`。下列命令只编译模块，不能生成现役定制 boot。

```sh
patch -d "$R2_SOURCE" -p1 < raphael/q6core-skip-version.patch
mod=sound/soc/qcom/qdsp6/q6core.ko
make -C "$R2_SOURCE" O="$R2_BUILD" ARCH=arm64 LLVM=1 LOCALVERSION= "$mod"
llvm-strip --strip-debug -o "$R2_BUILD/q6core.ko" "$R2_BUILD/$mod"
```

维护机的定制 U-Boot 仅在加载 `/sdam74rw/initrd.img`（30,771,630 字节）时向内存追加 CPIO，在 init-top 启动 udev 前加载该模块。[新版构建脚本的 --q6 选项](../docs/linux-7.4.md)可生成带摘要校验的试验版，默认关闭。更新 boot 或 initrd 时需保留提前加载步骤，并在 RAM 试启动后检查：

```sh
cat /sys/module/q6core/parameters/skip_version
cat /proc/asound/cards /proc/asound/pcm
journalctl -b -k -o short-monotonic | grep -Ei 'adsp is now up|slim controller|wcd934x chip|qmi txn|intent request'
journalctl -b -u raphael-audio-recovery
```

四轮交替 RAM 测试均提前加载同一模块。保留查询（`N`）两轮均缺卡，跳过查询（`Y`）两轮均首次注册成功。写入默认 boot 后普通重启和一次冷启动均通过，冷启动时 3.75 秒识别 WCD934x，出现两组双向 PCM，未重启 ADSP。该对照尚未区分查询本身与等待时间的影响。录音质量需另测。

声卡已注册后，按[扬声器和双麦](debian.md#扬声器音量与板载双麦)分别验证播放、录音和回听。

## Adreno 图形

原 7.3.7 R1 内核的 Turnip 可报 `VK_ERROR_DEVICE_LOST`。维护机的 [Adreno 修正](adreno-va-layout.patch)已通过 GLES 像素读回、Mesa 26.1.6 的 Vulkan 队列提交与缓冲区读回，四帧最近邻缩放结果与软件参考逐帧一致。手机装好 Debian 的 `ffmpeg` 和 `mesa-vulkan-drivers` 后，在仓库根目录执行 `sh raphael/check-vulkan`。[测试脚本](check-vulkan)

## 传感器注册表

维护机有 158 个本机注册表文件，位于 `/usr/share/qcom/sensors/registry/registry/`，上一级另有 `sns_reg_version`。Debian 13 的 hexagonrpcd 0.3.2-2 在虚拟目录里又加了一层 `registry`，并在主机上查找 `sns_reg.conf`；本机提取的文件名为 `sns_reg_config`。[raphael 只读映射补丁](hexagonrpc-registry.patch)适用于上述布局。请先核对本机资源，保留其校准数据。

维护机在 Debian 对应版本的源码上应用补丁，使用 Meson 构建并通过 `iobuffer` 和 `hexagonfs` 两项测试。单独安装的 `/usr/local/libexec/raphael-hexagonrpcd` 使用 `-f /dev/fastrpc-sdsp -d sdsp -s`，沿用发行版 systemd 单元的 `fastrpc` 账号和文件系统保护。完整启动后，固件成功读取配置与版本标记，注册了 Snapdragon Sensor Core 服务。固件对 `temp.json` 的写请求仍被只读接口拒绝；这项测试只覆盖注册表读取和服务注册。

## Venus 视频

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
