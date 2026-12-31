# 组件来源、取得方式与许可

小米 10 Pro 国行 J2（cmi）的目标系统是 Fedora Server 45。Redmi K20 Pro（raphael）维护机运行 Debian 13.8。两台手机使用同一版本的 Linux 源码和板级 U-Boot 源码，各自的内核配置、设备树、启动镜像和根盘布局不同。安装步骤见 [cmi 手册](cmi/README.md) 和 [raphael 手册](raphael/README.md)。

## 两机共用的源码

| 组件 | 版本、来源与用途 |
|---|---|
| Linux 内核 | 安装示例使用 Linux stable 标签 `v7.3.7`，另支持 [v7.4（内核版本 7.4.0）](docs/linux-7.4.md)。每台机型准备一份独立的干净源树，可以复制已校验的本地缓存。构建脚本在源树中应用对应板级补丁，并用 LLVM 编译。复现时记录源归档摘要或 Git 提交号。[Linux stable v7.3.7](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tag/?h=v7.3.7) · [构建脚本](scripts/build-kernel) · [按版本下载与构建](scripts/download-build-kernel) |
| U-Boot | 两套构建脚本均使用 GavinLiuOnline 的板级源码归档，固定提交为 `b5e36b80ecf58b00f4f4245cf411d73ed36832d5`，构建前校验归档的 SHA-256。两机共用实体键菜单，分别生成 cmi 的 Android boot v2 和 raphael 的 Android boot v0。[固定版本源码包](https://codeload.github.com/GavinLiuOnline/xiaomi_raphael_uboot/tar.gz/b5e36b80ecf58b00f4f4245cf411d73ed36832d5) · [菜单补丁](raphael/uboot-menu.patch) · [按键实现](raphael/uboot-menu-key.c) |
| JetBrains Mono | 菜单点阵来自 JetBrains Mono v2.304 Regular。cmi 构建时从 TTF 生成 24×48 点阵。raphael 通过 [raphael-boot-art](scripts/raphael-boot-art) 从同一份 TTF 生成 16×32 ASCII 点阵。两机只保留生成工具和许可文本。[字体上游](https://github.com/JetBrains/JetBrainsMono/tree/v2.304) · [SIL OFL 1.1 许可](raphael/font/OFL.txt) |

Fastboot 来自 Android SDK Platform-Tools。设备树、模块、文件系统和 initrd 所需的主机工具按任务列在[工作站准备清单](docs/preparation-and-recovery.md#按任务准备工具)。[Platform-Tools 下载](https://developer.android.com/tools/releases/platform-tools)

## cmi 的 Fedora 构建输入

| 材料 | 取得方式与用途 |
|---|---|
| Fedora 用户空间 | 从官方 `Fedora-Server-Host-Generic-45-1.4.aarch64.raw.xz` 及同版签名校验文件开始。核对签名和摘要后，从 `systemVG/LVRoot` 导出 Fedora 根目录。[Fedora Server 下载](https://fedoraproject.org/server/download/) · [根目录制作步骤](cmi/boot.md#准备-fedora-根目录) |
| initramfs | 从 Alpine aarch64 取 BusyBox 和 musl 加载器。早期启动由它们挂载 userdata，再切入 Fedora。留档构建用的是 BusyBox 1.38.0-r8 和 musl 1.2.6-r6。[制作脚本](cmi/make-initramfs.sh) · [BusyBox 配方](https://gitlab.alpinelinux.org/alpine/aports/-/tree/06463674236653aa3ba0795479b04675c29e668c/main/busybox) · [musl 配方](https://gitlab.alpinelinux.org/alpine/aports/-/tree/6a9a5fe7d82a10358a59391e4117cc9aeefcb690/main/musl) |
| 原厂启动文件与设备树 | 使用小米国行 Fastboot ROM `OS1.0.9.0.TJACNXM` 的 `boot.img` 和 `dtbo.img`。Linux 打包器校验两份文件，按仓库的转换记录从本地 boot 和 dtbo 重建 Kona DTB 表，再加入 J2 板级配置。U-Boot 自己使用的控制设备树位于 `cmi/pmaports/`，其中的稳压器布局参考了 Luka Panio 的 `sm8250-xiaomi-pipa.dts`。[原厂包入口](docs/preparation-and-recovery.md#去哪里下载线刷包) · [Linux 打包器](cmi/make-boot.py) · [DTB 转换记录](cmi/dtb-transform.json.gz) · [U-Boot 控制设备树](cmi/pmaports/sm8250-xiaomi-cmi.dts) |
| 固件 | 从同版 ROM 的 `NON-HLOS.bin` 提取 ADSP 和 Venus 分段，从 vendor 逻辑卷提取 Adreno 650 的 `a650_zap.elf`。板级文件生成器按 Linux 驱动要求安装这些文件。Wi-Fi、蓝牙等通用固件由 Fedora 软件包提供。[提取步骤](cmi/boot.md#提取-j2-板级固件) · [板级文件生成器](cmi/make-fedora-overlay) · [linux-firmware 上游](https://gitlab.com/kernel-firmware/linux-firmware) |
| Tux 图像 | cmi 的 FIT 和关机画面使用内核源码中的 `Documentation/images/logo.svg`。原作者为 Larry Ewing，矢量版由 Garrett LeSage、IFo Hancroft 制作。渲染脚本同时复制同目录的 `COPYING-logo`。[渲染脚本](cmi/uboot/render-art) |
| 可选媒体 RPM | Fedora 版 cmi-ffmpeg 使用 FFmpeg 8.1.3、Netflix VMAF 3.2.1 和仓库内的补丁，支持 Qualcomm Iris 硬件编解码。RPM spec 的 Source、Patch、BuildRequires 和 License 字段记录对应输入与许可。[RPM spec](cmi/cmi-ffmpeg.spec) · [Fedora 构建步骤](cmi/fedora.md#fedora-原生构建-cmi-ffmpeg) |

J2 的内核、签名模块、U-Boot/FIT 和 ext4 根盘可用仓库工具自行构建。首次安装请按手册制作自己的镜像。slim-r1 是绑定维护机根卷的恢复包，已通过离线校验。[源码制作](cmi/boot.md#制作镜像) · [同机恢复](cmi/use-image.md)

### cmi 设备树差分的来源

打包器从国行线刷包的 `boot.img` 读取 Kona v2.1、v2、v1 三棵基础设备树和表末的 DTB，再根据转换记录重建 DTB 表。离线比对确认，重建结果与旧版 `cmi-7.3.7` 内核包中 `boot.img` 的 DTB 表逐字节一致，表末的 DTB 与原厂一致。使用 `--fedora-j2` 时，打包器先校验重建结果的 SHA-256，再加入 Fedora 的板级配置。[转换记录](cmi/dtb-transform.json.gz) · [打包器](cmi/make-boot.py)

| 核对项 | 参考来源与署名 |
|---|---|
| J2 面板命令 | 在原厂 `dtbo.img` 中，索引为 24 的 overlay 包含 J2 面板的开屏和关屏命令，均位于 `fragment@40` 下的面板时序 `timing@0`。三棵移植树的 `xiaomi,on-sequence` 和 `xiaomi,off-sequence` 分别与这两组命令逐字节一致。小米通过 MiCode 发布的面板 DTSI 也包含相同命令，该文件未标注许可证。[小米面板源码](https://github.com/MiCode/kernel_devicetree/blob/2a5e1922a42960f72104cf0b256112d6dbd4a6ff/qcom/dsi-panel-j2-38-0c-0a-dsc-cmd.dtsi) · [面板驱动](cmi/cmi_j2.c) |
| PCIe 控制器 | 三棵移植树中，`pcie@1c00000` 的 `compatible` 属性值和 `reg-names` 的六个名称均与 Linux v6.18 的 `sm8250.dtsi` 一致。该上游文件署名 The Linux Foundation（2020），标注 `BSD-3-Clause`。[上游 SM8250 设备树](https://github.com/torvalds/linux/blob/v6.18/arch/arm64/boot/dts/qcom/sm8250.dtsi) |
| QCA6390 供电 | 早期移植参考了 `sm8250-xiaomi-elish-boe.dtb`。elish 公共设备树将 `vddpmu-supply` 和 `vddrfa0p95-supply` 接到 S6A，三棵 cmi 移植树则都将这两路电源接到 PM8009 S2F。elish 公共设备树署名 Jianhua Lu（2022–2024），标注 `BSD-3-Clause`。[上游 elish 公共设备树](https://github.com/torvalds/linux/blob/v6.18/arch/arm64/boot/dts/qcom/sm8250-xiaomi-elish-common.dtsi) |

用 `gzip -dc cmi/dtb-transform.json.gz` 查看 JSON 增量规则。`operations` 中的二元数组表示基础 DTB 表的字节偏移和长度，十六进制串表示增量内容，`on` 和 `off` 分别引用本地 overlay 24 的开屏和关屏属性。打包器按已锁定摘要的版本读取属性，三棵树各引用一次。离线复测中，基础模式和 `--fedora-j2` 模式各自的新旧 boot v2 输出逐字节一致。

旧版增量规则含原厂面板命令。当前规则已经去除这些字节，其他板级变更仍有部分来源和许可待核实。公开前须逐项确认，未确认的部分不进入公开副本。

## raphael 的 Debian 构建输入

- **根盘。** 维护机使用 Debian 13 用户空间。GavinLiuOnline 的项目提供社区根盘构建材料。已检查的上游 `rootfs.img` 自带 GPT。维护机则从 userdata 的子目录切根，启动时配用识别该布局的 Debian initrd。[社区根盘项目](https://github.com/GavinLiuOnline/xiaomi_raphael_build_rootfs) · [机型手册](raphael/README.md)
- **板级内核与固件。** 本项目以 stable v7.3.7 加仓库内的板级差分构建候选 `7.3.7-raphael-r2`，沿用 SM8150 社区及 GengWei1997 等贡献者的板级适配。设备树指定 ADSP 和 modem 的固件路径，并加入 Venus 编码所需的 IOVA 保留区。[板级差分](raphael/raphael-board.patch.gz) · [社区内核](https://github.com/GengWei1997/kernel_xiaomi_raphael) · [社区固件](https://github.com/GengWei1997/firmware-xiaomi-raphael)

## 组件许可

[仓库 MIT 许可](LICENSE)适用于项目原创中文文档及标注 `SPDX-License-Identifier: MIT` 的文件。补丁中引用的代码、设备树、字体、图像和固件各有权利人。制作镜像时，按实际装入的组件保留相应署名和条款。

| 组件 | 署名与适用条款 |
|---|---|
| Linux、板级驱动与补丁 | Linux 内核的 COPYING 指向 GPLv2 和 Linux-syscall-note 系统调用例外。cmi 的面板和充电驱动均标注 GPL-2.0-only。raphael 的压缩板级差分涵盖多个上游文件，解压后保留各文件的 SPDX 和作者声明。[GPLv2 正文](LICENSES/GPL-2.0.txt) · [raphael 差分](raphael/raphael-board.patch.gz) |
| cmi 的 SM8250 与 PM8150 设备树片段 | Adreno、蓝牙与视频、扬声器、麦克风及 RTC 与热区片段标注 BSD-3-Clause。SM8250 部分保留 The Linux Foundation（2020）的署名，PM8150 RTC 部分另有 The Linux Foundation（2017–2019）和 Linaro Limited（2019）的署名。分发含这些片段的 DTB 时，随附源文件中的版权声明、三项条件及免责声明。[BSD-3-Clause 正文](LICENSES/BSD-3-Clause.txt) · [RTC 与热区署名](cmi/rtc-thermal-j2.dtsi) |
| cmi 的 U-Boot 控制设备树、显示与按键、CPU 电源及音量键片段 | 标注 GPL-2.0-only OR BSD-2-Clause，可按其中一项许可使用。控制设备树中的稳压器布局保留 Luka Panio（2023）的署名。[控制设备树](cmi/pmaports/sm8250-xiaomi-cmi.dts) · [BSD-2-Clause 正文](LICENSES/BSD-2-Clause.txt) |
| U-Boot、菜单及素材 | U-Boot 和菜单补丁沿用相应上游文件的许可，共用的[按键实现](raphael/uboot-menu-key.c)标注 GPL-2.0-or-later。分发带 JetBrains Mono 点阵的引导程序时，随附 JetBrains Mono Project Authors（2020）的版权声明和 [OFL 1.1 正文](raphael/font/OFL.txt)。含 Tux 的产物同时随附渲染输出中的 `COPYING-logo`，注明 Larry Ewing、Garrett LeSage 和 IFo Hancroft。 |
| 原厂 ROM、固件与 DTB 转换记录 | 原厂镜像和提取的固件由使用者按机型取得。发行版固件应核对对应版本的 WHENCE 和许可。J2 面板命令仅在本地读取，未确认其再分发授权。[cmi 设备树差分的来源](#cmi-设备树差分的来源) |

## 历史候选包与二进制许可义务

当前公开仓库提供构建材料。raphael Debian 7.3.7 R2 本地候选随附完整 v7.3.7 基础源码归档、实际使用的构建脚本、板级差分、设备树片段和最终配置。源码包可单独展开以重建编译源树；按[候选包校验步骤](raphael/boot.md#校验候选内核包)核对两个归档及其配对关系。

发布内核包时，在同一下载位置提供生成该包的完整对应源码归档，包含实际使用的内核源树、板级改动、设备树、模块源码、最终配置及控制编译和安装的脚本。随包记录二进制和源码的 SHA-256、上游版本和本仓库提交，使用干净目录核验两份归档。历史版本号相同的候选可能使用不同的 DTB 或模块，应按具体产物配对。[GPLv2 第 3 条](LICENSES/GPL-2.0.txt) · [发布审查](skills/phone-release-review/SKILL.md)

发布 cmi 最终 boot 时，还应随附对应 U-Boot 源码、菜单改动、配置及 FIT 制作脚本。initramfs 内含 BusyBox 和 musl，应按实际 Alpine 软件包版本取齐 BusyBox 源码、补丁、配置和构建配方，以及 musl 的版权与许可文件。根盘或 RPM 另按实际打入的软件包和固件核对来源。源码包从公开构建输入整理，签名私钥、登录材料和原机备份留在本地。

## 源码与文档公开前检查

本项目仅提供源码、增量补丁、配置、工具和文档。读者应先核实自己取得和使用原厂材料的权限，遵守适用版本的[小米操作系统用户协议](https://terms.miui.com/doc/eula/zh_CN.html)及各开源组件许可。自行下载和解压不会授予额外的修改或分发权。

- 从核准的文件清单导出干净副本，不携带 `.git`。若要公开 Git 历史，逐一检查拟发布分支和标签可达的对象。旧克隆、远端分支和历史备份可能仍含原厂面板命令和预生成点阵，勿随源码推送。
- 在干净检出中运行 [scripts/check-docs](scripts/check-docs)，核对相对链接及 Shell 示例语法。解压检查两份压缩差分，按机型复核本地输入与生成结果。

- [两机移植差分与 Q6 扩展](docs/linux-7.4.md)按 GPL-2.0-only 标记，保留修改日期、[GPLv2 正文](LICENSES/GPL-2.0.txt)和上游声明。涉及的 Linux 文件署名包括 The Linux Foundation、Red Hat、Linaro、Sony Mobile Communications 和 Qualcomm Technologies 等。原创 MIT 脚本和中文文档随附[仓库许可](LICENSE)。参见 [Linux 许可规则](https://docs.kernel.org/6.14/process/license-rules.html)。
- 按文件选择已核实授权的源码和文档。排除 [J2 面板命令](#cmi-设备树差分的来源)、原厂文件、固件、字体点阵、镜像、模块及构建目录。Q6 生成的 C 头文件含模块字节和本地启动脚本，不能当作手写源码发布。对外提供精简副本时重新检查依赖和链接，注明缺失输入。
- 在待公开副本和拟公开的历史中检查序列号、网络标识、UUID、账号、密钥、日志和本机路径。仅保留必要的上游署名。参见[个人信息保护法](https://www.cac.gov.cn/2021-08/20/c_1631050028355286.htm)第六、二十五条和[计算机软件保护条例](https://ipc.court.gov.cn/zh-cn/news/view-6245.html)第十六条。
- cmi 自测仅调用 Linux 已有接口在本机收发 ESP。面向境外公开前，按实际功能、用途、对象及当时有效的清单和临时管制措施复核。参见[出口管制法](https://www.mofcom.gov.cn/zfxxgk/gkml/art/2020/art_76b5fa416a4c42afa8af295eefffdffc.html)第九、十二条及 [2026 年目录](https://picpolicy.mofcom.gov.cn/file/20260106/11271767663738116.pdf#page=107)的 5A002、5D002、5E002 条目。
