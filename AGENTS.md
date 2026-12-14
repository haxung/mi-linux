# 仓库维护约定

本仓库面向从干净检出开始操作的读者。机型手册维护安装步骤，`scripts/` 放可重复执行的主机工具，`skills/` 记录需要根据证据选择下一步的工作流。修改命令行参数、根盘布局或镜像内容时，同步核对手册中的调用示例。

## 修改机型相关代码

- **cmi** 使用 Android boot v2。Fedora 子目录根的接受条件以 [Fedora init 模板](cmi/fedora-init.in) 为准；[卷根 init](cmi/init) 用于既有测试布局；修改它时检查[成品预检](cmi/check-rootfs)、打包脚本和机型手册是否一致。构建与试启动细节见 [cmi skill](skills/cmi-kernel-trial/SKILL.md)。
- **raphael** 使用 U-Boot 从 vendor 直启 Debian。内核升级沿用本机 userdata 根卷参数，配套 EFI、DTB、模块和支持子目录切根的 initrd；保存可回退的 boot 和它引用的文件，先从 RAM 试启动。涉及启动链或固件时参考 [raphael skill](skills/raphael-kernel-trial/SKILL.md)。
- 文档编辑、只读诊断、模拟测试和实机写分区是不同操作。用户只要求前三类工作时，在相应范围内完成验证；实际写入时核对已获授权的设备、分区及镜像。

## 验证与交付

- 按改动选择验证。改手册时检查相对链接与示例；改 Fastboot 脚本时可用替身记录命令，覆盖试启动、摘要错误和取消写入；改根盘检查时用临时 ext4 镜像验证成功与拒绝路径。
- 验证结论写明实际测到的产物和环境。QEMU 切根、一次性实机启动、写为默认后的拔线冷启动分别记录。遇到断联、黑屏或无线延迟，参考[冷启动诊断](skills/phone-coldboot-diagnosis/SKILL.md)。
- 公开脚本、文档及其相对链接应只依赖仓库文件或明确列出的上游输入。公开内容保留必要的第三方署名，设备身份、登录材料和个人日志留在本地。
- 更新内核包时，配套提供二进制、对应源码和摘要，在对应机型手册记录校验方法。raphael 候选包的摘要维护在 `raphael/SHA256SUMS`，对每个附件运行 `scripts/verify-image "$archive" raphael/SHA256SUMS`，其中 `archive` 为文件的实际路径。嵌套负载、许可与验证范围的检查见[发布审查](skills/phone-release-review/SKILL.md)。
