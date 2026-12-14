---
name: raphael-kernel-trial
description: 为 Redmi K20 Pro 或 Mi 9T Pro 的 Debian 直启链核对板级内核、验证 RAM 候选并保留可恢复的旧 boot。
---

按[机型手册](../../raphael/README.md)记录 FSROOT、vendor 上的 EFI、DTB、initrd、根盘模块及固件版本。先将完整 boot 和工作入口所需文件保存在机外并校验。相同 kernelrelease 的模块也可能来自不同构建，应单独保留旧入口所需的模块。

- 核对 `boot=raphaeltrial`、userdata UUID 和 initrd 的子目录切根逻辑。先核对候选 U-Boot 指向的 vendor 文件，再在原厂 Fastboot 核对机型和镜像摘要，从 RAM 试启动，进入 Debian 后核对入口标记、实际根挂载及加载的 DTB。获准写入默认 boot 时使用通过 RAM 验收的同一镜像和摘要，分别记录写后重启及拔线冷启动。
- 若 wlan0 缺失，对齐 remoteproc、QRTR、IPA、ADSP 及 ath10k 时间线。若声卡缺失，检查 SLIMbus QMI 与延迟探测；能看到 PCM 后再用已知信号验证两路麦克风。
- 每轮只更换待检验的一项。调查大 Tux 慢关机时，在重启前启动独立于 SSH 的本地采集，定期将 `systemctl list-jobs` 和关机日志写入持久根。若当前检出附有机型手册的 `observe-shutdown` 工具，可直接用它采集。工作站独立记录 USB 消失与恢复时刻，以便与手机日志对照。

### 建立可比较的试验

在候选启动的 Debian 中采集下列只读信息。先按远程处理器的 name 定位 modem 和 ADSP，设备编号可能随探测顺序变化。

```sh
uname -r
for d in /sys/class/remoteproc/remoteproc*; do
    [ -r "$d/name" ] && paste "$d/name" "$d/state"
done
journalctl -b -k -o short-monotonic --no-pager |
    grep -Ei 'announce new service|intent request timed out|fatal error|ath10k|qcom-venus|rpmhpd'
```

若一次通告失败后 modem 仍持续运行且无线能访问网关，记录恢复时刻；单条错误不足以判定握手修复失效。若热重启正常而冷启动失败，用相同根盘与固件重做拔线对照。若连 tty 都没出现，优先从工作 boot 启动，核对候选的 vendor 路径、三个启动文件及 initrd 内容，暂缓更换 DSP 固件。
