# Fedora Server 板级配置与验证

国行小米 10 Pro（J2）维护机现已默认启动 Fedora Server 45。本文按迁移阶段记录各版 Fedora 的实机结果。首次安装或升级请看[机型手册](README.md)，当前版本的验证范围见[当前保留版](README.md#当前保留版)。

## Fedora Server 迁移验收

**迁移时的准备。** 这台维护机迁移前默认启动 openSUSE。早期试验用 Fastboot 从 RAM 临时启动 Fedora，boot 分区仍保留原来的启动入口。从[Fedora Server 官方下载页](https://fedoraproject.org/server/download/)取得 45-1.4 aarch64 Raw 及签名校验文件，验证签名、摘要后只读导出 `systemVG/LVRoot`。保留数值 UID/GID、ACL、扩展属性和 SELinux 标签，将 Fedora 放入 userdata 的独立子目录，配上板级固件、签名模块及专用 initramfs。候选约占 3.5 GiB。chroot 中核对文本目标、SSH、无线和模块依赖，禁用通用镜像的自动分区服务。首次试启动时，Fedora 按自身策略补齐根盘的 SELinux 标签。

**首次 RAM 启动。** 原厂 Fastboot 接受候选后，USB SSH 读到 Fedora Server 45、Linux 7.3.7、systemd PID 1、Fedora 子目录根及 `cmi.uboot=fedora45-trial`。SELinux 为 Enforcing，首次补标成功。抓包确认 Wi-Fi 重连时通过 DHCP 获得首选地址，无线网关可达。两个临时网络命名空间之间通过 TUN 完成 UDP 往返。蓝牙上电并扫描到设备，CPU 三个域使用 schedutil，六秒内八核均有深度空闲进入记录。EGL 离屏读回预期像素，渲染器为 llvmpipe。

Fedora 自带的 `dist-alsa.conf` 会在加载 `snd-pcm` 时从系统默认模块目录再次执行 modprobe。板级扬声器助手从专用模块树装载驱动时，给该次 modprobe 指定独立配置目录后，ALSA 注册播放 PCM，开关机音手动重放通过实听。为 Fedora 的 `rpc_pipefs` 挂载补入同批签名的 `net/sunrpc/sunrpc.ko` 后，该挂载成功。

通过 `pm8941_pwrkey` 注入设备树映射的 `KEY_DISPLAYTOGGLE` 软件短按，framebuffer 在 4 与 0 间切换，并在 15 秒后自动熄屏。随后出现实体短按无响应、拔插无提示音、USB 和无线管理同时失联。长按电源键重启后，手机从原默认入口启动。在旧系统中读取上一次 Fedora 的持久日志，发现 Fedora 启动约 1038 秒时发生 RCU 停滞，CPU 6 未响应诊断中断。当时编译与归档并发，日志未确定触发原因。此轮未验收实体短按、默认启动或拔线冷启动。

**Fedora Server 的 tty1 和 OLED。** Fedora 45 的 Server 镜像在 tty1 启用了 `kmsconvt@tty1.service`。J2 实机记录到电源键按下与松开，`cmi-screen` 将 fb0 的 blank 切换到 4，但此时 `kmscon` 持有 DRM 显示控制权，DSI 仍为 `On`，实屏常亮。在 USB SSH 内运行以下命令切回内核文本控制台。这会结束 tty1 上正在运行的 kmscon 会话。

```sh
systemctl disable --now kmsconvt@tty1.service
systemctl enable --now getty@tty1.service
systemctl restart cmi-screen.service
```

第二次 Fedora RAM 启动中实测，短按一次看到 tty1 登录提示，再短按一次实屏熄灭。两次均采到实体键的按下和松开，`/sys/class/graphics/fb0/blank` 与 `/sys/class/drm/card0-DSI-1/dpms` 的稳定状态依次为 `0 / On` 和 `4 / Off`。另一次软件短按亮屏后约 15 秒，面板自动进入 `Off`。

**Fedora 原生媒体包。** J2 上已构建并安装 `cmi-ffmpeg-8.1.3-4.fc45.aarch64`，`rpm -V cmi-ffmpeg` 通过，`/usr/bin/ffmpeg` 指向 `cmi-ffmpeg`。与迁移前的同版本包比对，Fedora 包列出的编码器、解码器、滤镜及完整帮助中的选项名均一致。

两项 Iris 补丁已在 Fedora 实机验证。H.264/MP4 和 HEVC/MKV 均能硬编并封装 AAC 音轨；对 320×240 的样本分别软解和硬解，每个样本的 10 帧摘要逐帧相同。提高到 640×360 后，每种格式连续三轮硬编，各回读 50 帧。另已验证 WAV、MP3、Opus、FLAC、三种 AV1 编码器、WebP、字幕渲染、VMAF 模型和 HTTP、HTTPS、SFTP、SRT、RIST、ZeroMQ 回环。SFTP 回环的独立 sshd 使用 Fedora 的 PAM 配置，SELinux 保持 Enforcing。

在同一次菜单试启动中，编译与媒体测试结束后才单独开始旧系统归档。拔插 USB 时实听到降调和升调，重新连上 SSH 时，手机已重启并回到迁移前的默认系统。Fedora 持久日志在启动约 729 秒处结束，未找到正常关机记录或可供定位的 pstore 日志。归档只有临时文件。拔插、归档与重启的因果关系待独立复测；本轮未写 boot，亦未清理旧系统。

**写为默认后的验证。** 在 J2 原厂 Fastboot 写入 Fedora 菜单镜像后，从 Linux 按镜像长度读回 boot，SHA-256 与候选一致。Fastboot 重启和从 Fedora 执行普通重启均自动进入 Fedora Server 45 的 userdata 子目录根，内核为 7.3.7，命令行为 `cmi.uboot=fedora45-menu1 cmi.entry=auto`。普通重启后 USB SSH、tty1、亮灭屏和提示音服务均已启动，Wi-Fi 再次获得首选地址。开机初期 RPM 曾报签名错误，网络校时完成后 `rpm -V cmi-ffmpeg` 和 FFmpeg 音频转换均通过。这轮迁移沿用了原 userdata，并保留旧根目录供回退。用恢复包整卷写入 userdata 时，该分区原有的根目录会被覆盖。

**早期 Fedora 菜单版的拔线冷启动。** 拔掉 USB、长按电源键并松手关机后，手动开机到 Fedora 登录界面，再接回 USB。实听到拔线、关机、开机、接线四次提示音。上一轮日志记录了长按松手请求关机及播放 `shutdown.wav`；新启动实例记录了播放 `boot.wav`。USB SSH 核实新内核为 7.3.7，Wi-Fi 重新取得首选地址。本轮上报 `cmi.entry=menu`，覆盖了断电关机后手动开机走菜单的路径；无按键的 `auto` 路径已在上述普通重启中验证。

**同一早期菜单版冷启动后的功能复测**

| 项目 | 实机结果 |
|---|---|
| Linux 音量键 | Fedora 启用双功放音量服务后，实体音量减使 SPK、RCV 的数字增益从 817 降到 793；再按音量加，两路均回到 817（0 dB）。参见[音量键服务](cmi-volume-keys.service)。 |
| 视频与网络 | Iris 硬编 H.264/MP4、HEVC/MKV，均含 AAC 音轨；对两种 320×240 样本分别软解和硬解，各 10 帧摘要相同。Fedora Podman 的一次性容器通过 TUN 完成 UDP 往返；v2rayA 应用测试见下文。 |
| 显示和蓝牙 | EGL 离屏访问 DRM 会使已关闭的 DSI 短暂回到 On，此时 fb0 仍报 4。更新屏幕服务后连续复现三次，程序退出后约 0.15～0.18 秒面板恢复 Off；短按亮屏后约 15 秒仍可正常自动熄屏。EGL 渲染器为 llvmpipe。蓝牙经典和低功耗扫描均通过；耳机播放及采集结果见下节。 |
| 供电与省电 | 当时 Wi-Fi 省电开启，网关应答 3/3。当前已改为长期驻留。CPU 三个域均为 schedutil，四秒内八个核心的深度空闲计数均有增加。接 USB 时电量 54%、充电闸门 closed，此次未覆盖 50% 和 80% 两处阈值切换。 |

### Fedora Server 的蓝牙耳机

在已能通过 `bluetoothctl show` 看到板载控制器的 J2 上，Fedora Server 45 的 root SSH 会话默认没有 PipeWire 音频服务。为无桌面的服务器创建独立的蓝牙音频服务账号，让用户管理器在开机时运行。WirePlumber 配置只装入该账号的主目录，内置扬声器继续由现有 ALSA 服务管理。配置依据见 [WirePlumber 的无桌面蓝牙说明](https://pipewire.pages.freedesktop.org/wireplumber/daemon/configuration/bluetooth.html)。

以下命令从仓库根目录以 root 执行。需要 `bluez`、`pipewire`、`wireplumber` 和 `pipewire-utils`。先检查 `getent passwd cmi-btaudio`，下例的 `useradd` 用于首次创建专用账号。耳机通话还需要与运行内核配套的 RFCOMM 模块；缺失时 BlueZ 会报告 `RFCOMM server failed … Protocol not supported`。模块清单包含 `net/bluetooth/rfcomm/rfcomm.ko`，在已有系统补装同版签名模块后先执行 `depmod -a "$(uname -r)"`。

```sh
modprobe rfcomm
useradd --system --user-group --create-home --home-dir /home/cmi-btaudio \
  --shell /usr/sbin/nologin cmi-btaudio
bt_home=/home/cmi-btaudio
install -d -o cmi-btaudio -g cmi-btaudio -m700 "$bt_home/.config" \
  "$bt_home/.config/wireplumber" "$bt_home/.config/wireplumber/wireplumber.conf.d"
install -o cmi-btaudio -g cmi-btaudio -m600 cmi/90-cmi-bluetooth-audio.conf \
  "$bt_home/.config/wireplumber/wireplumber.conf.d/"
restorecon -RF "$bt_home"
loginctl enable-linger cmi-btaudio
systemctl start "user@$(id -u cmi-btaudio).service"
systemctl --user --machine=cmi-btaudio@.host enable --now pipewire.service wireplumber.service
bluetoothctl show
```

检查本机已注册 Audio Source、Audio Sink 和 Handsfree Audio Gateway。配对指定耳机后，以音频服务账号查看输出节点；`wpctl status -n` 会列出已连接耳机的 `bluez_output` 名称。以下函数也可用于 `bt_audio pw-play --target "$sink" sample.wav`，其中 `sink` 取自实际列表，样片须对服务账号可读。

```sh
bt_audio() {
  bt_runtime=/run/user/$(id -u cmi-btaudio)
  runuser -u cmi-btaudio -- env XDG_RUNTIME_DIR="$bt_runtime" \
    DBUS_SESSION_BUS_ADDRESS="unix:path=$bt_runtime/bus" "$@"
}
bt_audio wpctl status -n
```

**J2 实测。** AirPods Pro 完成绑定，AAC 立体声播放两轮交替样片，左右耳听辨通过。切换到 HFP/mSBC 后，实际耳机输入节点进入运行状态；16 kHz 单声道连续采集 24 秒，取得非零电平。首次切换期间出现过蓝牙传输错误，第二轮稳定采样窗口未再记录同类错误。测试结束恢复 AAC 播放。内置麦克风的独立验证见下文。

**内置麦克风试验（Fedora，J2）。** 加入双麦支持前的设备树只为 `MultiMedia1` 声明播放。候选为 `MultiMedia2` 单独声明录音前端，通过 `TX_CODEC_DMA_TX_3` 连接 WCD938x，同时保留原有双扬声器链路。该片段适用于已具备 `sound-cmi`、APR 音频服务、双功放及蓝牙引脚配置的 J2 基线。三份 Kona 设备树均已叠加原厂 overlay 24 并检查，配套驱动已在 Fedora 的 7.3.7 内核上试加载。[J2 麦克风设备树](microphone-j2.dtsi)

当时的候选构建在已有扬声器内核的目标中追加了[录音模块清单](microphone-modules)。当前 `cmi-fedora` 构建脚本已包含这些模块。使用同一构建配置和签名密钥。清单包含 Qualcomm SoundWire 驱动在此配置下依赖的 SLIMbus。实机验收时先核对 `/proc/device-tree/sound-cmi/wcd-capture-dai-link`，再检查 `/sys/bus/soundwire/devices/*/status`、`/proc/asound/pcm` 和 `arecord -l`。应指定板载声卡的硬件 PCM，比较安静和近讲时的输入电平，并复测原有扬声器。

首轮 RAM 试启动进入 Fedora 后，WCD938x 两端均报告 `Attached`，`hw:cmispeakers,0` 提供播放，`hw:cmispeakers,2` 提供采集。ADC1 除了模拟混音开关，还需开启主线驱动的 `ADC1 Switch` 来接通 SoundWire 端口。以 48 kHz 单声道采样 6 秒，板载扬声器播放的 750 Hz 和 1250 Hz 短音均在录音中按顺序出现两轮，录音未削波。切到原厂双麦路径后只有 ADC1 声道拾取到测试音。第二版补上原厂 J2 的 `AMIC5 ← MIC BIAS4` 路由，供 ADC4 的 INP5 输入使用。再次 RAM 试启动后，两路均按顺序拾取两轮 750 Hz 和 1250 Hz 短音。48 kHz 双声道连续采样 6 秒，两路均未削波。

当时的维护机使用独立的扬声器模块树。维护这种布局时，将缺少的签名模块装到该树的 `updates/` 并用 `depmod -b /usr/lib/modules/cmi-speakers-$(uname -r) "$(uname -r)"` 更新依赖。将[麦克风加载与路由脚本](microphone)安装为 `/usr/local/libexec/cmi-microphone`（0755），将[服务配置](cmi-speakers-microphone.conf)安装为 `/etc/systemd/system/cmi-speakers.service.d/50-microphone.conf`，执行 `systemctl daemon-reload`。原有扬声器服务在声卡注册前加载录音驱动，注册后设置采集路由。脚本按设备树中的录音后端判断是否启用；第二版首次启动时，Fedora 通用 modprobe 配置使 `snd_pcm` 依赖加载失败。麦克风和扬声器加载程序需使用同一个专用 modprobe 配置目录。修正后，用同一份第二版镜像再次从 Fastboot 临时启动 Fedora。声卡、开关机提示音、电源插拔音和音量键服务均在开机 10 秒内自行就绪，重启计数均为 0。沿用开机自动设置的路由复测，两路板载麦克风都按顺序拾取到两轮 750 Hz、1250 Hz 短音，均未削波。随后在同一台 J2 上将通过验证的双麦镜像写为默认 boot，按镜像长度读回 boot，SHA-256 与实测候选一致。普通重启后 U-Boot 自动进入 Fedora 7.3.7，两个 SoundWire 端点均为 Attached，播放与采集 PCM 均已注册，四个服务均自动就绪。该版拔线关机、随后由电源键开机并自动进入 Fedora 的实测见下文。

Fedora J2 按键关机：在系统启动后，按住电源键约 3 秒就松手。旧版的软件阈值为 5 秒。双麦版 Fedora 的两次意外重启后，最近一次 PMIC 关断原因寄存器记录了电源键长按；原先的 5–6 秒操作与硬件复位窗口过于接近。当前[按键程序](cmi-screen.c)将松键关机阈值提前到 2 秒并记录实际按压时长。Fedora 实机复测三次，松键后 systemd 均进入关机流程。最近一次 PMIC 记录为系统控制关断（PS_HOLD，POFF_REASON1 为 0x02），随后由外部供电信号上电（CBL，PON_REASON1 为 0x40）。这轮 USB 全程连接。随后拔线对照中，按下和松开电源键时均记录到 usb_present=0，按住 3.889 秒后 systemd 请求关机，现场确认关机正常。之后 PMIC 记录电源键上电（PON_REASON1 为 0x80），设备自动进入 Fedora。外部供电唤醒设置保持原值。本次正常关机时，关机画面服务仍报告失败，Tux 显示待单独排查。

### J2 的 SPMI 与霍尔输入

Linux 使用 `/soc/spmi@c440000`。同地址的原厂节点 `/soc/qcom,spmi@c440000` 在三份 Kona 基础树里均已禁用。原厂 overlay 24 仍会加入组合按键节点，其中音量上键引用旧 PM8150 GPIO6，霍尔开关引用旧 TLMM GPIO14。J2 使用独立的音量键节点，新霍尔输入向活动的 TLMM 申请 GPIO14，沿用低有效、15 ms 去抖和 `EV_SW/SW_LID`。原厂组合节点保持禁用。[音量键](volume-keys.dtso) · [霍尔输入](hall-j2.dtsi)

原厂 `vdd_boost_vreg` 声明常开，与 `regulator-haptics-boost` 使用同一个 PM8150B GPIO5。合并树中，前者没有供电引用，后者的使用者在禁用的 PMIC 振动节点；GPIO12 的 `ext_5v_boost` 只供旧 USB PD 节点。J2 的 U-Boot 在 ABL 应用 overlay 24 后将这三个原厂节点标为禁用，保留引导固件交接时的引脚状态。后续移植真实振动或 OTG 用电设备时，应配套确认供电关系与使能时序，并为共享 GPIO 指定唯一的控制者。[U-Boot 交接配置](uboot/fedora.env)

三份 Kona DTB 均已与原厂 overlay 24 离线合并，核对了音量上键和霍尔开关的 GPIO 控制器、引脚编号及保留范围。国行 J2 经 Fastboot 从 RAM 启动 Fedora 45、Linux 7.3.7 后，`/sys/class/input/input*/name` 同时列出 `cmi-volume-keys` 和 `cmi-hall`。从后者的 evdev 读到 `SW_LID=0`。旧组合按键和三个升压节点在实机树中均为 `disabled`，`/sys/kernel/debug/devices_deferred` 从 14 项减至 10 项。USB SSH 已恢复，Wi-Fi 网关应答 2/2，默认 boot 分区全量摘要与试启动前一致。磁铁靠近和移开时的开关变化、写为默认后的拔线冷启动均待验。

随后将同一份 64,274,432 字节的镜像写入默认 boot，按镜像长度读回，SHA-256 与 RAM 试启动文件一致。普通重启后启动 ID 已变化，U-Boot 自动进入 Fedora 子目录根，`cmi-hall` 和 `cmi-volume-keys` 再次注册。旧组合按键和三个升压节点保持禁用，USB SSH 可登录，Wi-Fi 网关应答 2/2，systemd 失败单元为零。

更新蓝牙模块后的三轮普通重启中，活动节点 `/soc/spmi@c440000` 均已绑定 `spmi_pmic_arb`。每轮在 USB 恢复 30 秒后读取 `/sys/kernel/debug/devices_deferred`，得到相同的十项：`0.gpio-regulator` 至 `5.gpio-regulator`、`soc:display_gpio_regulator_vci`、`soc:touch_vddio_vreg`、`soc:regulator-dbb1` 和 `soc:qcom,smp2p-npu`。

### Fedora J2 的 RTC 与 SoC 温度候选

加入 RTC 支持前的双麦版中，原厂 RTC 节点位于禁用的旧 SPMI 控制器下。PM8150 的秒计数在走，直接解释成 Unix 时间会得到 1972 年。候选将 RTC 接到活动的 `pmic@0`，使用本机的计数器和可信 UTC 作为一对参考值。Linux 用原始计数的增量计算当前 UTC，保留 PMIC 内的原始时间基准。驱动在参考值缺失、计数倒退到参考值之前或换算溢出时拒绝探测。参考值只适用于生成它的设备；PMIC 计数器复位后需联网重新校准。[RTC 驱动补丁](rtc-pm8150-offset.patch)

早期候选单独编译并签名了 `drivers/rtc/rtc-pm8xxx.ko`。当前 `cmi-fedora` 构建已包含该补丁和模块。要让新装机在联网前从 RTC 取得正确时间，先在这台 J2 联网校时后以 root 运行下列命令。校准程序确认 NTP 同步和计数进位后才输出配置。命令从仓库根目录运行，使用前需挂载 debugfs。[校准程序](calibrate-rtc)

```sh
( set -eu
  umask 077
  tmp=$(mktemp /etc/modprobe.d/.cmi-rtc.XXXXXXXX)
  trap 'rm -f "$tmp"' EXIT
  python3 cmi/calibrate-rtc > "$tmp"
  mv -f "$tmp" /etc/modprobe.d/91-cmi-rtc.conf
)
```

早期试验在双麦候选的每份 Kona DTS 末尾追加了 `cpp -P -nostdinc -undef -x assembler-with-cpp cmi/rtc-thermal-j2.dtsi` 的输出，再编译 DTB 并验证原厂 overlay 24。当前打包器使用 `--fedora-j2` 时会自动加入该片段。两组 TSENS 控制器按 SM8250 的传感器编号提供 25 个热区。CPU 被动降频映射引用现有的三个 cpufreq 冷却设备。RTC 的最后校准参考值保存在 Fedora 根盘上；试验镜像和公开配置不含本机参考值。[J2 设备树片段](rtc-thermal-j2.dtsi)

核验 RTC 时，从实机启动日志确认 RTC 已先于网络校时设置 UTC，并记录 `/sys/class/rtc/rtc0/hctosys`。温度验收要检查热区 `type`、`temp` 和 CPU 热区的 `cdev*` 链接。能读出温度与已经实测高温降频是两项不同的结论。

第一轮在 J2 上从原厂 Fastboot 临时启动 Fedora 7.3.7。`rtc0/hctosys` 为 1，内核在启动后约 5 秒从 RTC 设置 UTC，chronyd 在约 16 秒时首次选中网络时间源。同期两个 TSENS 驱动均已绑定，系统却只注册了电池热区。启动日志报告 `gpuss-max-step: missing thermal sensor`。Linux 7.3.7 遍历活动热区时，遇到缺少有效 `thermal-sensors` 的节点便终止查找。第二版禁用三个缺少该属性的原厂虚拟热区（`gpuss-max-step`、`apc-0-max-step`、`apc-1-max-step`）。三份 Kona DTB 应分别叠加原厂 overlay 24，逐个解析所有活动热区的传感器引用，再验收两组 TSENS 的 25 个通道与 24 条 CPU 冷却映射。

第二版在同一台 J2 上从 RAM 启动 Fedora 7.3.7 后，系统注册了 25 个 SoC 热区和 1 个电池热区。间隔 3 秒两次读取全部 SoC 通道，温度为 24.9–32.9 °C。12 个 CPU 热区的两个被动降频阈值均已绑定对应的 cpufreq 冷却设备。CPU7 顶部热区读回的两个被动阈值为 90 °C 和 95 °C，临界阈值为 110 °C。本次只验收到冷却绑定，高温触发降频尚未实测。RTC 在开机 5.45 秒设置系统时间，chronyd 在 22.69 秒首次选中网络时间源。

随后将同一份第二版镜像写入默认 boot，按镜像长度读回 boot，SHA-256 与 RAM 实测镜像一致。普通重启后确认 U-Boot 自动进入 Fedora 45（Linux 7.3.7），25 个 SoC 通道均可读，12 个 CPU 热区的冷却绑定完整。RTC 在约 5 秒时设置系统时间，Wi-Fi 已连接，播放与录音 PCM 均已注册。此版本的拔线冷启动待验。

### Fedora J2 的 Adreno 650 与启动告警试验

加入 Adreno 支持前，RTC/温度版上的 Mesa 尝试打开 MSM 渲染设备时返回 `ENXIO`，随后用 llvmpipe 完成了离屏三角形绘制和像素读回。7.3.7 的 Adreno 驱动已注册，`skip_gpu` 为 N，但原厂 KGSL 节点已禁用，设备树缺少可绑定的主线 GPU 节点。

当时从 RTC/温度版构建 GPU 候选时，将[Adreno 设备树片段](adreno-j2.dtsi)预处理后追加到每份 Kona DTS。命令为 `cpp -P -nostdinc -undef -x assembler-with-cpp -I "$LINUX/include" cmi/adreno-j2.dtsi`，其中 `LINUX` 指向同版内核源树。它使用 J2 的速度分档、ZAP 保留内存和 SM8250 的 GPU、GMU、时钟、SMMU 与热区绑定。首轮 RAM 启动时，Fedora 提供的 A650 SQE 与 GMU 固件已加载；通用 ZAP 文件在 PAS 初始化阶段返回 `-22`。三份候选 DTB 均已通过原厂 overlay 24 引用检查。实机验收应核对硬件 renderer、着色器绘制后的内外像素，以及 GPU 休眠后再次提交的结果。

在 J2 原厂 `vendor` 逻辑卷中读取 `/firmware/a650_zap.elf`，核对 ELF 三个程序段分别与同目录的 `a650_zap.b00`、`.b01`、`.b02` 一致。使用同机型原厂镜像提取的完整 ELF，放在 Fedora 根盘的 `/usr/lib/firmware/updates/7.3.7/qcom/sm8250/a650_zap.mbn`，并用 `restorecon` 恢复标签。本机直接从只读映射的 vendor ext4 读取；其他版本的 super 应从其逻辑分区元数据确定范围。仓库不分发该固件。

换用原厂 ZAP 后，同一次 RAM 启动中 Mesa 报告 `FD650`，三次 GLES 着色器绘制均读回预期的三角形内、外像素。后两次均在 sysfs 确认 GPU 进入 `suspended` 后重新绘制，最后再次休眠。GPU 顶部和底部热区均绑定 `devfreq-3d00000.gpu`。此测试覆盖 EGL/GLES，Vulkan 待单独验收。

该候选另将活动的 `codec@3370000` 节点的 `qcom,dmic-sample-rate` 设为 J2 原厂 VA 配置的 600000 Hz，见[麦克风片段](microphone-j2.dtsi)。直接在旧双麦 DTB 上叠加时也需补此属性。[Q6AFE 补丁](q6afe-unvote-ack.patch)识别无等待者的异步时钟释放应答 `0x100f6`，保留 DSP 返回错误状态时的日志。需用同一版源码和密钥构建、签名 `q6afe.ko`；试启动时检查实际加载的模块和启动日志，并复测板载播放与采集。SoundWire 声明的五个数据端口与同版 SM8250 上游表一致，控制器报告的端口更多；修改数量前需取得对应的端口时序表。模拟耳机按键阈值、蓝牙休眠时收到唤醒应答，以及固件拒绝 PSCI PC 模式请求，均需独立定位。

Fedora Enforcing 下，候选模块初次从 `/usr/local/lib` 加载时被拒绝。将它置于 `/usr/lib/modules/cmi-adreno-trial/q6afe.ko`，执行 `restorecon` 并核实为 `modules_object_t` 后，重启扬声器服务成功；通过已加载模块的 GNU build ID 核对了构建产物。两路板载麦克风均按顺序拾取两轮 750 Hz 与 1250 Hz 扬声器短音，录音无削波。此次没有记录 VA 数字麦克风采样率缺失或 Q6AFE 未知应答，仍记录到 SoundWire 端口数提示和一次 `SWR read enable valid mismatch`。

第二次用同一份镜像从原厂 Fastboot 临时启动，Fedora 45 自动加载了已签名的 Q6AFE 候选，SELinux 为 Enforcing。四项音频服务在开机后 10.7–12.2 秒内自动就绪，重启计数均为 0。原厂 ZAP 在启动前已就位，本次未再报告初始化失败或 GMU 超时。两次从 GPU 运行时休眠重新绘制，renderer 均为 `FD650`，三角形内外像素均正确，随后 GPU 再次休眠，面板保持 Off。

本轮另捕获到一次申请 LPASS 硬件资源的 `0x100f4` 错误应答，DSP 返回 `0x16`。Q6AFE 将这条应答报为未知，约 3.1 秒后块 3 的请求超时，LPASS 引脚控制器报告开钟失败。已修正的释放应答 `0x100f6` 和 VA 采样率缺失均未再出现。板载双麦各以 48 kHz 采样 4 秒，按播放时间核对，两路均检测到两轮 750/1250 Hz 扬声器短音，均未削波。测试后累计见一次 SoundWire 读使能状态不匹配。此轮为 RAM 复验，默认 boot 仍为 RTC/温度版。

### Fedora J2 默认 Adreno 版与音频时钟修复

从原厂 Fastboot 将上述 Adreno 候选写入 `boot`，普通启动后按镜像长度读回 boot，SHA-256 与通过 RAM 实测的产物一致。U-Boot 默认项（`cmi.entry=auto`）进入 Fedora 45、Linux 7.3.7，FD650 着色器绘制与像素读回通过。随后迭代的是 Fedora 根盘上的签名音频模块。

Linux 7.3.7 先应用前述 Q6AFE 释放应答补丁，再应用[LPASS 时钟应答补丁](q6afe-vote-response.patch)。只在申请 LPASS 资源（`0x100f4`）或全局设钟（`0x100f3`，时钟 token）明确收到 DSP 状态 `0x16` 时重试，最多四次，退避等待合计最多 375 毫秒。若始终被拒绝，日志保留请求、token 与 DSP 状态。传输失败、应答超时、其他错误状态和端口参数请求直接返回。J2 实测捕获到块 3 第一次投票被拒，25 毫秒退避后重试一次成功；此前约 3.1 秒的虚假等待及随后的开钟错误均未出现。设钟请求的拒绝也曾在旧模块上复现；该分支的重试边界用本地替身验证。

[WCD 耳机检测补丁](wcd-mbhc-default-millivolts.patch)修正可选按键阈值表缺失时的回退单位：WCD938x 的寄存器换算接收毫伏，500,000 微伏应传为 500 毫伏。显式阈值表仍按微伏换算，表存在但无法读取时保留错误日志。构建目标为 `sound/soc/qcom/qdsp6/q6afe.ko` 与 `sound/soc/codecs/snd-soc-wcd-mbhc.ko`，使用该内核配置与签名密钥。该轮在维护机的专用音频模块树更新了驱动及依赖索引，并保留 SELinux 标签。为已有系统更换驱动时，先核对服务实际加载的模块路径。重启后通过 sysfs 的 GNU build ID 核对加载产物。

本阶段的音频时钟修复组合普通重启后，四项音频服务均自动就绪且重启计数均为零。低音量播放两轮 750 Hz、1250 Hz 短音，两路麦克风均按播放时序拾音且未削波；耳机检测模块的阈值缺失告警消失。实体有线耳机按键尚未测试。FD650 绘制后恢复运行时休眠，RTC、26 个热区及 Wi-Fi 均正常。仍观察到 SoundWire 端口数与读使能状态告警、QRTR 服务通告失败及 PSCI 模式请求被拒；蓝牙唤醒应答告警在前一轮出现过。此版本的拔线冷启动待验。

### Fedora J2 的 SoundWire、QRTR 与蓝牙启动告警

以下三项修复已在同一台 J2 的 Fedora 45、Linux 7.3.7 上通过普通重启验证。它们安装在根盘的签名模块树，默认 boot 仍是上节的 Adreno 版。重建时使用与运行内核配套的配置、依赖模块符号表和签名密钥，保留原模块以便回退。

| 模块 | 修复与实机验收 |
|---|---|
| `drivers/soundwire/soundwire-qcom.ko` | J2 原厂设备树为 RX、TX 各配置五个数据端口。[端口数补丁](soundwire-sm8250-port-count.patch)允许 v1.5.1 设备树只声明控制器的部分端口，声明超出容量时仍报错。安装到扬声器服务的专用模块树后，四条数量不符告警消失，两个 WCD 端点均为 `Attached`。 |
| `net/qrtr/qrtr.ko` | 诊断模块捕获到对端先发 HELLO、本机过早通告服务时返回 `-EAGAIN`。[握手顺序补丁](qrtr-hello-before-announcement.patch)让本机发送 HELLO 后再通知名称服务。本机实测走到延期分支，随后启动日志无通告失败，`qrtr-lookup` 可见本地服务 64、DSP 服务 66 和 769、无线服务 69。 |
| `drivers/bluetooth/hci_uart.ko` | 保留[串口关闭顺序修正](hci-serdev-close.patch)，再应用[初始化唤醒应答补丁](qca6390-setup-wake-ack.patch)。QCA6390 在 HCI 初始化、IBS 禁用且发送端休眠时可能送来 ACK，此时没有待处理的唤醒请求。重启时捕获到这条应答，随后固件初始化完成。BlueZ 实测可以开始和结束扫描；此轮未复测耳机播放或通话。 |

重启后再次用 FD650 绘制三角形并读回像素，两路板载麦克风各以 48 kHz 采集 4 秒，均拾取到两轮 750 Hz、1250 Hz 测试音且未削波。首次开始录音时仍能触发 TX 控制器的 `SWR read enable valid mismatch`。使用同一时钟追踪端口启用函数和内核日志，告警出现在两个端口启用调用约 0.4 毫秒后。驱动收到首次中断后会屏蔽该位，每次验证都应从新启动后首次录音开始。

固件仍对 PSCI 的 PC 模式请求返回 `-3`（拒绝）。5 秒内八核的 `cpuidle/state1/usage` 均有增长，此项只验证各核可以进入该空闲状态。整机深度休眠、此版拔线冷启动和有线耳机实体按键仍待独立验收。

#### QCA6390 串口变速与命令应答

J2 在固件下载前偶发 `Frame reassembly failed (-84)`。重绑空闲控制器并跟踪串口收包、波特率设置和版本查询时，有一轮在主机仍使用 115200 波特率时只收到一个字节 `0xff`，接收回调返回 `-84`。约 0.30 秒后主机切到 3000000 波特率，开始读取控制器版本。这个样本只记录到主机解码出的字节。

[QCA6390 变速流控补丁](qca6390-baudrate-flow.patch)复用驱动已有的 RTS 控制，发送变速命令前暂缓控制器发送，主机完成切速或命令失败时恢复流控。J2 在 Fedora 45、7.3.7 上临时加载同批签名的 `hci_uart.ko`，连续三轮重绑共六次初始化，切速窗口未再收到提前的字节，六次均未报告帧错误。普通重启后核对已加载模块 build ID，固件初始化完成。经典蓝牙和低功耗蓝牙均通过启动扫描检查，耳机播放、通话和拔线冷启动另验。

启用变速流控后，J2 每次初始化仍会报告 `unexpected event for opcode 0xfc48`。UART 跟踪显示，驱动直接发送的变速命令收到 Command Complete（状态 `0x01`，未知命令）时，HCI 层已经开始查询芯片版本。临时省略变速命令、只把主机切到 3000000 波特时，四次版本查询均超时。

[变速命令应答补丁](qca6390-baudrate-complete.patch)让 J2 的 UART 驱动在恢复流控后等待本次 `0xfc48` 的完整应答。收到 `0x01` 后，驱动在新速率上读取并校验 SoC 版本，再开始固件下载。其他错误状态或应答超时会使本次初始化失败。临时换载签名模块后，两次实机跟踪均先收到变速应答，再开始版本查询。安装为默认模块后连续普通重启三次，每次 USB 恢复后等待 30 秒，核对模块 build ID 和本次启动日志。六次初始化均成功读取版本并完成固件设置，变速应答告警和 UART 帧错误均为零。经典蓝牙和低功耗蓝牙均能开始和结束扫描。

已有系统可在同机模块包目录执行 `sha256sum -c SHA256SUMS`，校验 `hci_uart.ko`、对应源码包与补丁。用 `modinfo -n hci_uart` 确认实际安装路径，按[模块回退流程](README.md#已有-linux-的升级与模块回退)保留原模块并核对签名。

#### J2 双麦录音的端口与通道修正

在 Linux 7.3.7 上，J2 采集端口的字长表项为 `0xff`，表示沿用默认值。原驱动在这种情况下跳过了整组端口参数的初始化。实机追踪到 `qcom_swrm_port_params` 两次收到端口 0、字长 0，随后用端口号和字长各减一计算寄存器地址和值。[SoundWire 字长补丁](soundwire-stream-word-length.patch)填入实际端口号，无显式字长时使用所属 SoundWire 流的位宽。修正后两路分别为主端口 2、3，每路传输 1 位 PDM，ALSA 的录音格式仍为 48 kHz、双声道 S16_LE。

WCD938x 的 ADC1 与 ADC2 共用一个端口，ADC3 与 ADC4 共用另一个。旧驱动按端口回读开关，保存再恢复 ALSA 状态后，实测两个端口的通道位图均为 `0x3`。[WCD938x 开关补丁](wcd938x-channel-switch.patch)按通道记录开关。与上文的端口数补丁一起应用后，在扬声器专用模块树更新 `drivers/soundwire/soundwire-qcom.ko` 和 `sound/soc/codecs/snd-soc-wcd938x.ko`，保留配套签名及 SELinux 标签并重启。已有系统若保存过旧开关，对 J2 手持双麦路由执行以下一次性迁移。

```sh
for adc in ADC2 ADC3; do amixer -q -c cmispeakers cset "name=$adc Switch" off; done
for adc in ADC1 ADC4; do amixer -q -c cmispeakers cset "name=$adc Switch" on; done
alsactl store cmispeakers
```

普通重启后应分别回读到 ADC1、ADC4 开启，ADC2、ADC3 关闭。用 `qcom_swrm_port_enable` 核对，双麦的主端口 2 通道位图为 `0x1`，主端口 3 为 `0x2`。分别从一次新启动开始，仅启用 ADC1 或仅启用 ADC4 并将两个抽取器都接到所测 ADC，两轮均完成采集，均触发 TX 的 `0x200`。双麦诊断中，第一次中断后保留原驱动的屏蔽行为，约 0.2–1.6 秒内四次读取原始状态、每次对该位写一清除，四次均读到 `0x200`。改变 ADC 与端口的启动顺序、试用六帧同步周期都未消除告警，这两项试验已撤回。

恢复双麦路由后，48 kHz 双声道连续采集 20 秒，启用 ALSA 的致命错误检查后正常退出。另一次四秒测试中，两路均按顺序收到两轮 750 Hz、1250 Hz 测试音，削波计数均为零。

当前设备树的五行 TX 配置与 Kona 默认表的九个字段逐项相符。公开下游驱动的默认中断掩码 `0x1fdfd` 排除了 `0x200`。Fedora 保留这一告警，以便继续对照监测信号与采集数据。板级电气原因仍待验证。[Kona 端口表](https://github.com/LineageOS/android_kernel_xiaomi_sm8250/blob/lineage-22.2/techpack/audio/asoc/kona-port-config.h)、[下游 SoundWire 控制器驱动](https://github.com/LineageOS/android_kernel_xiaomi_sm8250/blob/lineage-22.2/techpack/audio/soc/swr-mstr-ctrl.c)

#### J2 耳机检测控件的状态恢复

WCD938x 通过读取回调报告左右耳机阻抗与耳机类型。旧模块把三个控件标为可写，导致 `alsactl` 在恢复混音器状态时三次收到 `Operation not permitted`。Fedora 构建现将它们声明为只读且可随硬件状态变化，保留原有控件名、数值范围和左右通道选择。[WCD938x 耳机状态补丁](wcd938x-headphone-status.patch)

同机模块包包含签名的 `snd-soc-wcd938x.ko`、对应的 `wcd938x.c`、外部模块 Makefile、补丁及 `SHA256SUMS`。在包目录运行 `sha256sum -c SHA256SUMS`，按[同版本模块回退流程](README.md#已有-linux-的升级与模块回退)核对签名与安装路径。普通重启后，在 Fedora 45、Linux 7.3.7 的 J2 上运行以下命令，三项均显示 `access=r--v----`。

```sh
for control in 'HPHL Impedance' 'HPHR Impedance' 'HPH Type'; do
    amixer -c cmispeakers cget "name=$control"
done
```

本轮开机和使用临时状态文件执行 `alsactl store`、`alsactl restore` 均通过三个控件的恢复检查。板载扬声器播放 750 Hz、1250 Hz 短音，双麦均按顺序收到两音，削波样本为零。实体耳机插拔后的数值变化待验。

Fedora 的 `alsa-ucm` 提供了 SM8250 RB5 的配置。J2 使用独立的[声卡匹配文件](ucm2/conf.d/sm8250/cmi-speakers.conf)和 [HiFi 配置](ucm2/Qualcomm/cmi/HiFi.conf)，由板级文件生成器安装。已有根盘在仓库根目录以 root 执行以下命令。保留 `cmi-speakers.service` 设置的路由和现有音量。

```sh
for profile in Qualcomm/cmi/HiFi.conf conf.d/sm8250/cmi-speakers.conf; do
    install -Dm644 "cmi/ucm2/$profile" "/usr/share/alsa/ucm2/$profile"
    restorecon "/usr/share/alsa/ucm2/$profile"
done
```

J2 实测通过 ALSA UCM API 激活 `HiFi`，同时启用 `Speaker` 与 `Mic`，在同一进程打开返回的播放 PCM 0 和采集 PCM 2。双麦均在 48 kHz 双声道采样中按顺序收到 750 Hz、1250 Hz 测试音。使用临时状态文件保存、恢复，两个命令均正常退出且标准错误为空。

## 容器网络、声音与媒体实现

**TUN 虚拟网卡。** cmi 7.3.7 将 TUN 编译为模块。当前源码构建的[模块清单](targets)包含 `drivers/net/tun.ko`。已有系统可用 `modinfo -n tun` 检查安装路径；缺失时补装与运行内核同批构建、签名的模块，执行 `depmod -a "$(uname -r)"` 和 `modprobe tun`。维护机的 `/dev/net/tun` 已通过隔离网络命名空间内的 UDP 双向收发测试，并在 `/etc/modules-load.d/cmi-tun.conf` 中配置了 `tun` 以便开机加载。代理应用的路由和实际连接需在其运行环境中另行验证。

**Fedora 的 v2rayA TUN 与 DNS。** J2 上的 v2rayA 2.5.17 能建立 `tun0` 并转发 TCP，但早期 7.3.7 配置未启用 `CONFIG_NFT_REDIR`，其 nftables DNS 重定向规则安装失败。当前配置将该选项设为模块，并在模块清单中增加 `net/netfilter/nft_redir.ko`。已有 7.3.7 系统使用同版签名模块，安装后执行 `depmod -a 7.3.7`；可用 `modinfo -n nft_redir` 确认路径。实测 nftables 首次创建 redirect 规则时可按需加载。

实机测试使用独立网络命名空间的 Podman 容器、`/dev/net/tun`、`NET_ADMIN` 和本地测试节点。通过应用 API 启用 TUN 自动路由后，表 2020 指向 `tun0`，DNS 重定向规则生效，经代理的 HTTP 内容与 UDP 53 查询的应答均符合预期。停用代理后，`tun0` 和通向表 2020 的策略规则均已撤销。此测试使用 Fedora 的 Netavark 后端，原 CNI 容器及个人节点需按实际部署另验。[上游镜像和网络模式说明](https://github.com/v2rayA/v2rayA)

**无线地址。** 迁移到 Fedora 时，维护机沿用了指定 Wi-Fi 连接原有的 DHCP 客户端标识和地址偏好。新装系统默认由 DHCP 服务器分配地址。NetworkManager 1.58.1 重连时抓到 DHCPREQUEST 在选项 50 申请 `.121`，DHCPACK 返回同一地址，网关测试 3/3。[地址偏好脚本](nm-dhcp-hint)供使用内部 DHCP 后端的同版本系统选用。将其装为 `/etc/NetworkManager/dispatcher.d/91-cmi-dhcp-hint`（root 属主，0755），在 `/etc/cmi-dhcp-hints/` 创建以所选连接 UUID 命名的空文件。在已启用的 wlan0 连接上，脚本取当前租约 IPv4 地址的前三段，将末段固定为 121。若该地址在租约子网内，且与网关、网络地址及广播地址均不同，脚本会在识别出预期的租约缓存时为下次连接写入该地址。最终租约由 DHCP 服务器决定。它依赖此版本的内部租约缓存格式，升级 NetworkManager 后应再次抓包验证。

**关机画面。** [关机显示程序](shutdown-screen)和[systemd 单元](cmi-shutdown-screen.service)使用正在运行的 cmi framebuffer。将程序装到 `/usr/local/libexec/cmi-shutdown-screen`，将 U-Boot 美术工具生成的 `fit/tux.ppm` 和 `fit/COPYING-logo` 装到 `/usr/local/share/cmi/`，单元装到 `/etc/systemd/system/`。可先执行 `/usr/local/libexec/cmi-shutdown-screen --preview` 显示三秒并恢复 tty，随后用 `systemctl enable cmi-shutdown-screen.service` 启用。图像由 Linux 的 Tux SVG 按 432×528 像素直接渲染。原作者为 Larry Ewing，矢量版由 Garrett LeSage、IFo Hancroft 绘制和整理。

**扬声器和麦克风。** J2 原厂 vendor 同时包含多套音频配置。`/etc/audio_platform_info_intcodec.xml` 和 `/etc/mixer_paths_overlay_static.xml` 中的双功放路径与实机 CS35L41（I²C 地址 0x40、0x42）相符。扬声器使用 `TERT_MI2S_RX`，原厂配置为双声道、`S24_LE`；手持麦克风使用 `TX_CDC_DMA_TX_3`，经过 SoundWire 和 WCD938x 的 ADC。通用 `audio_platform_info.xml` 另列有 WSA 扬声器路径，移植时须核对具体板型。

**开机与关机提示音。** 在有 `cmi-speakers.service` 和 `aplay` 的 Fedora 根盘上，用 `python3 cmi/make-boot-tones.py "$OUT"` 在已有输出目录生成低音量的三声升调和三声降调。将两个 WAV 装到 `/usr/local/share/cmi/`，将 [cmi-boot-tones.service](cmi-boot-tones.service) 装到 `/etc/systemd/system/`，执行 `systemctl daemon-reload` 和 `systemctl enable --now cmi-boot-tones.service`。首次启用会立即播放升调。普通启动时服务等待扬声器路由就绪，重启或关机时在扬声器服务停止前播放降调。早期 RAM 试启动结束时，现场听到 Fedora 关机的降调，随后听到旧系统开机的升调。后来将 Fedora 写为默认后，在上文记录的拔线冷启动中，Fedora 的关机降调和开机升调均已实听验证。样片格式为 48 kHz、双声道、16 位 PCM。[样片生成脚本](make-boot-tones.py)

**电源插拔音。** 配套的 [cmi_charge](cmi_charge.c) 增加只读 `usb_present` 属性，通过 `/sys/bus/platform/drivers/cmi-charge/*/usb_present` 查看接线状态。用同一套样片生成脚本生成 `plug.wav` 和 `unplug.wav`，装入同一声音目录。将[监测程序](power-tones.py)装到 `/usr/local/libexec/cmi-power-tones.py`，将[服务](cmi-power-tones.service)装到 `/etc/systemd/system/`，执行 `systemctl daemon-reload` 和 `systemctl enable --now cmi-power-tones.service`。监测器用启动时的接线状态建立基线，连续两次读到同一新状态才播放。电量或限充闸门变化本身不会触发声音。

复核时可按以下顺序检查。

1. 查看 `/sys/class/remoteproc/remoteproc*/name` 和同目录的 `state`，确认音频 DSP 进入 `running`。检查 APR 总线是否枚举 Q6ASM、Q6AFE、Q6ADM。
2. 查看两颗功放 I²C 设备的 `driver` 链接、内核探测日志和 `/sys/kernel/debug/asoc/components`。若板级声卡正在等待组件，查看 `/sys/kernel/debug/devices_deferred`。
3. 用 `aplay -l` 确认内置播放 PCM，再用低音量样片验证实际出声。录音另需接通 WCD938x 和采集路由，用 `arecord -l` 及录制样片单独验收。开机、关机和外部电源插拔提示音依赖扬声器路径。

### Fedora 原生构建 cmi-ffmpeg

在 aarch64 构建根安装 rpm-build、redhat-rpm-config 和 dnf5-plugins。从 FFmpeg 上游取得 8.1.3 源码并校验其签名，FFMPEG_ARCHIVE 指向已校验的 tar.xz。准备与规格 Source1 对应的 VMAF v3.2.1 源码，VMAF_ARCHIVE 指向其 tar.gz。

```bash
top=$(mktemp -d)
mkdir -p "$top/SOURCES" "$top/SPECS"
cp "$FFMPEG_ARCHIVE" "$top/SOURCES/ffmpeg-8.1.3.tar.xz"
cp cmi/ffmpeg-v4l2-nv12.patch cmi/ffmpeg-iris-mux.patch \
   cmi/0001-avcodec-liboapvenc-fix-build-with-openapv-1.1.patch \
   cmi/ffmpeg-codec-choice.diff "$top/SOURCES/"
cp cmi/cmi-ffmpeg.spec "$top/SPECS/"
cp "$VMAF_ARCHIVE" "$top/SOURCES/v3.2.1.tar.gz"
dnf builddep "$top/SPECS/cmi-ffmpeg.spec"
rpmbuild --define "_topdir $top" -ba "$top/SPECS/cmi-ffmpeg.spec"
```

在 Fedora Server 45 aarch64 上使用同一份规格和上述四个补丁。构建根安装 `rpm-build`、`redhat-rpm-config`、`dnf5-plugins`，用 `dnf builddep "$top/SPECS/cmi-ffmpeg.spec"` 解析 Fedora 的构建依赖。把 [VMAF v3.2.1 源码](https://github.com/Netflix/vmaf/archive/refs/tags/v3.2.1.tar.gz)另存为 `"$top/SOURCES/v3.2.1.tar.gz"`，核对 SHA-256 为 `5df7386911bc15fd1ca783132528748d219768ae4fc5f8e0b61184f041648092`，再执行上述 `rpmbuild`。规格使用 Fedora 的 LAME、Xvid、OpenSSL 和本地编译的静态 VMAF 库。

该 RPM 提供 `/usr/bin/cmi-ffmpeg`、指向它的 `/usr/bin/ffmpeg`、`ffprobe` 和 `ffplay`。[Iris 封装补丁](ffmpeg-iris-mux.patch)处理 MP4、MKV 文件头和编码输出缓冲，并为 H.264、HEVC 硬件编码声明板卡支持的 NV12 输入。FFmpeg 库使用 `-cmi` 后缀，与其他程序依赖的发行版库分别管理。更新时使用新构建的 cmi RPM。安装前可用 `dnf5 --assumeno install ./cmi-ffmpeg-版本.aarch64.rpm` 检查替换事务；将示例文件名改为实际产物。

```sh
ffmpeg -i input.mkv -c:v h264_v4l2m2m -b:v 4M -c:a aac output.mp4
ffprobe -v error -show_streams output.mp4
```

Fedora 使用 [ADSP 与双功放设备树](speakers-j2.dtsi)。ADSP 固件名为 qcom/cmi/adsp.mdt，需要同套分段文件。蓝牙与视频、双麦、RTC/TSENS、Adreno 各自在配套 Linux DTB 上叠加。内核机器驱动设置两颗 CS35L41 的声道与时钟，Fedora 根盘加载同批签名模块后设置 mixer 路由。[机器驱动补丁](speakers-sm8250.patch)

### 从源码重建时的补丁分组

`scripts/build-kernel cmi-fedora` 在基础 board.patch 上按顺序应用下表的内核补丁，一并签名基础、音频与外设模块。`cmi/make-boot.py --fedora-j2` 将配套设备树编入三份 Kona DTB。新根盘由[板级文件生成器](make-fedora-overlay)安装[扬声器服务](cmi-speakers.service)与[播放路由](start-speakers)，从标准版本模块目录加载驱动。维护机音频试验使用的专用模块树见上文。针对同一源文件的补丁依表内顺序应用；需保留模块签名、依赖索引和 SELinux 标签，并检查服务究竟从哪个模块树加载。

| 子系统 | 实现与配套输入 |
|---|---|
| 声卡和双麦 | [双功放与 DSP 设备树](speakers-j2.dtsi)、[双功放机器驱动](speakers-sm8250.patch)、[录音设备树](microphone-j2.dtsi)、[采集模块列表](microphone-modules)。Q6AFE 先应用[释放应答](q6afe-unvote-ack.patch)，再应用[资源与设钟应答](q6afe-vote-response.patch)。 |
| SoundWire 与耳机检测 | 先应用[控制器端口数](soundwire-sm8250-port-count.patch)，再应用[流字长](soundwire-stream-word-length.patch)。WCD938x 使用[通道状态](wcd938x-channel-switch.patch)、[耳机状态只读权限](wcd938x-headphone-status.patch)和 [MBHC 毫伏换算](wcd-mbhc-default-millivolts.patch)。 |
| 无线、蓝牙和视频 | [QRTR HELLO 顺序](qrtr-hello-before-announcement.patch)。HCI 依次应用[串口关闭顺序](hci-serdev-close.patch)、[初始化阶段的 ACK](qca6390-setup-wake-ack.patch)、[变速期间的流控](qca6390-baudrate-flow.patch)和[变速命令应答](qca6390-baudrate-complete.patch)。[蓝牙与视频设备树](bluetooth-video.dtsi)、[Iris 编码尺寸](iris-gen1-encoder-size.patch)与媒体 RPM 的用户空间补丁配套。 |
| 电源、时间与图形 | [CPU 调频和空闲状态](cpu-power.dtsi)、[RTC 偏移](rtc-pm8150-offset.patch)、[传感器与热区](rtc-thermal-j2.dtsi)、[Adreno 650](adreno-j2.dtsi)。校准值来自本机；GPU ZAP 取自匹配原厂包。 |

## cmi Fedora 软件审查

Fedora Server 通过 tty 和 SSH 提供管理入口。NetworkManager 使用 wpa_supplicant 管理 QCA6390 的认证、重连、DHCP 和路由，板级服务独立建立 USB NCM 连接，供无线失联时管理。

精简前，维护机上已安装的 RPM 合计约 3.32 GiB。用 `df` 查看共享 userdata 时，已用空间还包括其他根目录、日志、缓存和业务数据。主机没有 GNOME Shell、Plasma、GCC、Clang、rpm-build 或 kernel-devel。保留源 RPM 供独立构建环境使用。

| 组件 | 当前用途和取舍 |
|---|---|
| NetworkManager、Wi-Fi 插件、wpa_supplicant、sshd、firewalld、chronyd | 无线常驻、远程管理、访问控制和校时。模拟卸载 NetworkManager 会影响 84 个包并移除现用 Wi-Fi 插件，应保留。 |
| qcom-firmware、板级固件、ALSA、BlueZ、PipeWire、WirePlumber、Mesa、cmi-ffmpeg | 这些组件分别服务于无线、DSP、提示音、耳机和无桌面硬件加速。LLVM 运行库与 GCC/Clang 工具链用途不同。 |
| Podman、Netavark、nftables | 已验证的 v2rayA 容器网络和 DNS 重定向依赖该路径。容器镜像与主机 RPM 分开统计。 |
| uboot-images-armv8 | Fedora 通用 ARM 镜像集合。当前 U-Boot 实际来自 Android boot 分区。单独模拟删除涉及 1 包、447 MiB。已随下述七包事务移除。 |
| NVIDIA、Intel、AMD 等非本板固件 | AMD、Intel、NVIDIA 的 GPU 固件、Intel NPU 固件和两套 Intel Wi-Fi 固件，共 6 包、228 MiB。需要外接相应设备时应保留其驱动固件。 |
| Cockpit | cockpit.socket 已启用并监听 TCP 9090。纯 SSH 管理时可选关闭该 socket。模拟删除 cockpit 涉及 6 包、约 5 MiB，主要取舍是是否提供 Web 管理。 |
| Fedora 通用 kernel-core 7.2.11、kernel-modules | 正在运行的是板级 7.3.7。模拟删除涉及 4 包、402 MiB。此次未验证内核 RPM 删除脚本、后续更新或恢复流程。 |
| glibc-all-langpacks | 单包约 227 MiB。模拟删除连带 initial-setup、anaconda 等共 68 包，需先确定保留哪些 locale 以及首启流程。 |
| Avahi、ModemManager、smartd、fwupd | 均观察到服务运行。是否需要局域网发现、蜂窝、磁盘监测和固件管理取决于部署；运行状态本身不足以判定可删除。 |

审查读取了已安装软件、systemd 状态、监听端口、文件系统占用及设备驱动，用 DNF 的 --cacheonly、--assumeno 分组模拟卸载。所列空间为各自事务的估算，不能简单相加。

## cmi J2 根盘精简

[fedora-slim](fedora-slim) 在已配置根标记的 Fedora 45 aarch64 系统内运行，维护七个可移除包的清单。默认检查已安装的子集，并用 RPM 验证反向依赖。以下命令从仓库根目录执行，`apply` 由 root 运行，在 DNF 列出事务后确认。若包含所列包之外的移除项，请在 DNF 提示时取消。七项都已移除时再次执行会直接返回。

```sh
cmi/fedora-slim check
cmi/fedora-slim apply
```

实机移除通用 U-Boot 镜像与六个外设固件包，RPM 安装大小合计减少约 675 MiB。J2 从 boot 分区启动，QCA6390、高通蓝牙和板级覆盖目录中使用的固件及链接目标均已核对。复测覆盖无线网关、USB SSH、蓝牙上电、播放和录音设备注册、FD650 离屏绘制，以及 H.264 和 HEVC 各 16 帧的软硬解摘要比对。容器检查覆盖 Netavark 与 TUN 节点。

**精简版根盘。** 同机候选从已验证的 Fedora Server 45-1.4 aarch64 官方根卷重建，按实机清单补齐经 Fedora 验签的发行包和对应的自建 cmi-ffmpeg，叠加现用签名模块、板级程序及固件。已核对候选根盘的 RPM 清单与实机一致，板级普通文件的内容与留档一致。已核对 initramfs 的 UUID 与子目录条件、SELinux 标签和 systemd 服务；压缩件解开后与原始 ext4 逐字节一致，并通过只读 e2fsck。这份 slim-r1 根盘已通过离线验收，尚未写入维护机。现用账号、无线凭据和业务容器数据仍在维护机原卷上。整卷恢复前先将所需数据另行备份，并在镜像工作副本中配置管理员，启动后再设置自己的无线连接。

### 已精简实机的复核与缓存占用

在工作站从仓库根目录运行以下命令。`cmi` 为已配置的 SSH 别名，`BUNDLE` 指向解开的同机恢复包。脚本从手机的 RPM 数据库生成按 C locale 排序的清单，比较包名、版本、发行号和架构。

```sh
ssh cmi 'bash -s -- manifest' < cmi/fedora-slim > live-rpms.txt &&
cmp live-rpms.txt "$BUNDLE/packages.txt"
```

实机清单比对通过。维护机在 PackageKit 空闲时清除其仓库索引，回收约 88 MiB。PackageKit 可在下次查询时重建索引。同样的维护操作可在 J2 以 root 执行 `cmi/fedora-slim clean-packagekit`。该命令要求 PackageKit 空闲，清理期间临时阻止其启动；遇到额外挂载、其他缓存目录或 RPM 文件会退出。清理范围限于 PackageKit 的缓存，DNF 离线索引和系统日志可继续使用。清理后 NetworkManager 和 sshd 均为 active，systemd 失败服务数为 0。
