# cmi 实机迁移与启动验收

这里保留从 openSUSE 迁移到 Fedora 的测试条件、读回结果和后续关机试验。历史摘要仅对应当时的同机镜像。核验现役 7.4.0 #3 请看[当前保留版](README.md#当前保留版)，首次制作镜像请看[机型手册](boot.md#制作镜像)。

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
| 视频与网络 | Iris 硬编 H.264/MP4、HEVC/MKV，均含 AAC 音轨；对两种 320×240 样本分别软解和硬解，各 10 帧摘要相同。Fedora Podman 的一次性容器通过 TUN 完成 UDP 往返；[v2rayA 与 DNS 测试](fedora.md#容器网络声音与媒体实现)。 |
| 显示和蓝牙 | EGL 离屏访问 DRM 会使已关闭的 DSI 短暂回到 On，此时 fb0 仍报 4。更新屏幕服务后连续复现三次，程序退出后约 0.15～0.18 秒面板恢复 Off；短按亮屏后约 15 秒仍可正常自动熄屏。EGL 渲染器为 llvmpipe。蓝牙经典和低功耗扫描均通过；[耳机播放及采集结果](fedora.md#fedora-server-的蓝牙耳机)。 |
| 供电与省电 | 当时 Wi-Fi 省电开启，网关应答 3/3。当前已改为长期驻留。CPU 三个域均为 schedutil，四秒内八个核心的深度空闲计数均有增加。接 USB 时电量 54%、充电闸门 closed，此次未覆盖 50% 和 80% 两处阈值切换。 |

## 早期根盘模块

蓝牙应答修复通过更新签名的 `hci_uart.ko` 生效。三轮普通重启均核对了加载模块的 GNU build ID，为 `866e848ef6969090804aa6f4e5effe7dd5d57391`。音频模块包中，`soundwire_qcom` 的 build ID 为 `b9de2315d3d398a9a277e90f3faf85eda99bc54b`，含耳机状态只读修正的 `snd_soc_wcd938x` 为 `621aeee1c36b0ab62fe2a676deb31bf2568fa41a`。[蓝牙模块校验](hardware.md#qca6390-串口变速与命令应答) · [耳机检测模块校验](hardware.md#j2-耳机检测控件的状态恢复)

## 电源键与菜单关机

旧程序长按 5–6 秒接近 PMIC 硬件复位窗口。当前[按键程序](cmi-screen.c)在约 3 秒时显示 `Release POWER to shut down`，松手关机。早期 USB 全程连接的测试中，PMIC 记录 PS_HOLD 关断（`POFF_REASON1=0x02`）后由 CBL 唤醒（`PON_REASON1=0x40`）。拔线对照中长按 3.889 秒后正常关机，随后由电源键开机（`PON_REASON1=0x80`）。[当前版验收](README.md#当前保留版)

新版 U-Boot 的 `Shutdown` 通过 Qualcomm PS_HOLD 请求关机。若命令返回，屏幕会显示 `Shutdown failed` 并回到菜单。一次带 `Shutdown test` 标记、直接进入菜单的 RAM 验证中，实屏确认正常关机，随后开机进入 Fedora 7.4.0。正式候选随后从 RAM 试启动，常规菜单的 `Shutdown` 也通过拔线实屏验收，屏幕正常熄灭并保持黑屏。写入后，持机人已确认拔线冷启动正常，USB SSH 核对了新启动轮次和 `cmi.entry=auto`。关机后插线唤醒仍待单独验收。
