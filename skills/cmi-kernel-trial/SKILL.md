---
name: cmi-kernel-trial
description: 为小米 10 Pro（cmi）准备 Android boot v2 候选内核，临时启动、核验原有 Linux 功能，并在获准后切换默认内核。
---

先核对当前 Fedora 的 userdata 子目录根、根标记、原机固件与 U-Boot/FIT。读取[机型手册](../../cmi/README.md)，从当前系统记录 uname、根挂载、模块目录和网络管理方式。已有 Fedora 的升级沿用根盘。initramfs 核对 userdata 的分区名及文件系统 UUID，再检查子目录的根标记、Fedora 身份文件及 systemd 可执行文件。卷根测试使用另一套 init。遇到不匹配先调整候选封装，避免为试内核重建 userdata。

1. 通过 USB SSH 记录基线。进入物理 Fastboot 后按本次枚举的序列号指定目标，核对 product 为 cmi。系统态 USB NCM 与 bootloader 的 USB 枚举不同；SSH 断开后分别检查宿主机 USB 枚举、fastboot devices 和连接权限。在工作系统正常重启后仍回到 tty 时，可请持机人用音量减与电源键进入物理 Fastboot。
2. 在独立工作目录构建 Image 和同批签名模块。核对 kernelrelease、模块依赖、initramfs 的 UFS 模块、原厂 v2 头和设备树。USB NCM 由切根后的板级服务建立。已验证的 J2 组合使用三份 Kona DTB 和 overlay 24。大版本升级时逐项检查旧模块现为独立模块、内建还是并入其他驱动，例如 IPv6 和 Michael MIC。Fedora Server 45 的板级内核 7.3.7 使用[构建脚本](../../scripts/build-kernel)的 cmi-fedora 模式，使用[打包器](../../cmi/make-boot.py)的 --fedora-j2 选项装入板级设备树。再用 [U-Boot 构建脚本](../../scripts/build-cmi-uboot)把 Image 和 initramfs 封入 FIT，记录最终 cmi-uboot.img 的摘要。增编模块使用同一构建目录与签名材料。
3. 用制作 initramfs 时记录的 UUID 和根标记离线预检根盘。QEMU 卷根测试只覆盖模拟布局，J2 的 UFS、Fedora 子目录切根和外设需实机验收。若将替换同版本模块，先在机外保留旧 boot 和配套模块。用[临时启动脚本](../../scripts/cmi-fastboot)的 trial 模式，进入系统后核对实际内核、持久根、USB SSH、无线网关、原有容器及按键。一次性启动后关机再上电，预期运行原默认内核。若更换过同一 release 的模块目录，旧 boot 的驱动仍可能无法加载；按[同版本回退](../../cmi/README.md#已有-linux-的升级与模块回退)恢复旧模块。
4. 将候选设为默认前，确认用户授权、boot 分区标签与容量，并把旧 boot 备份到机外。核对待写镜像摘要；写后按镜像字节数读回比对，保留原分区全量备份供恢复。分别验收普通重启和拔线冷启动。记录两者实际版本，避免把回退到旧内核的成功开机计入新版本冷启动结果。

### 根据失败阶段定位

| 观察 | 下一步 |
|---|---|
| bootloader 接受了镜像，SSH 却没回来 | 从实屏和宿主机 USB 枚举区分卡在 Fastboot、已枚举 NCM、已进入 tty 三种状态。能从旧系统访问根盘时，核对候选所需 UFS 模块及根标记，再检查 USB/SSH 服务。 |
| 准备首次写入 userdata | 在电脑用 `cmi/check-rootfs IMAGE --fedora-subdir UUID ROOT_ID` 检查 Fedora 根盘，再按[写入前检查](../../cmi/README.md#写-userdata-前检查成品)核对目标根与 initramfs 的识别条件，另验 USB、SSH 单元和账号；凭据能否真正登录仍需开机验证。整卷写入 userdata 会覆盖其原有数据，随后的 trial 只临时加载 boot。 |
| 试启动后报告成功，但内核或根盘来源不明 | 通过 USB 读取 `uname -r`、`findmnt -no SOURCE,FSROOT /`、`cat /etc/cmi-root-id` 和 `cat /proc/cmdline`。若仍是 RAM、cache/loop 或旧内核，先解释启动路径，再决定是否继续写入。 |
| 同为 7.3.7，模块加载仍被拒绝 | 将候选模块的 vermagic、sig_key 与同批已验收模块比对。同名内核版本可能使用不同密钥。先备份已有模块，回退时内核与模块成对恢复。 |
