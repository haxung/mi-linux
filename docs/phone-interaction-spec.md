# cmi 与 raphael 的按键和电源操作

| 场景 | 操作与反馈 |
|---|---|
| 开机 | 首屏显示 Tux 和机型。按住音量减，看到 `Release VOL-` 提示后松手进入 U-Boot 菜单。无操作时自动启动默认内核。 |
| U-Boot 菜单 | 当前双内核部署按系统名和内核版本列出默认与回退入口，另有 `Restart` 和 `Shutdown`。音量键移动，短按电源键确认。 |
| 亮屏与熄屏 | 短按电源键切换显示，默认 15 秒后熄屏。可用 [SCREEN_TIMEOUT_SEC](server-profile.md#亮屏时间与待机功耗) 调整。 |
| Linux 关机 | 按住电源键约 3 秒，看到 `Release POWER to shut down` 后松手。黑屏时会先亮屏，提前松手按短按处理。松手后系统请求关机，显示 Tux。 |
| 提示音 | 开机三声升调，关机或重启三声降调。外部电源插入两声升调，拔出两声降调。缺卡时可继续启动和关机。 |

关机提示与各自 U-Boot 共用 JetBrains Mono 点阵。[cmi](../cmi/README.md) 用 24×48 字形和 framebuffer，[raphael](../raphael/README.md#电源键与关机提示) 用 16×32 字形，关机画面由 Plymouth 显示。raphael 的[关机顺序](../raphael/README.md#关机采集与服务顺序)取决于声卡和 SLIMbus 状态。

## 实机验收

- **启动与回退**　分别验证默认倒计时、手选两个内核、菜单重启和关机。核对内核、根挂载和 USB SSH，区分 RAM 试启动与写入后的启动。
- **按键**　从亮屏和黑屏各测一次短按、自动熄屏和长按。确认提示持续到松手，关机只触发一次。记录 Tux 到黑屏的时间。
- **电源事件**　分别测试电脑 USB、墙充、限充和 OTG。初始接线状态不触发插入音，稳定插拔各触发一次。cmi 读取 `usb_present`，raphael 检查 USBIN 电压和 OTG 状态。限充时电流可能为零，OTG 对外供电不算接入。
- **拔线冷启动**　拔掉所有线，关机黑屏约 30 秒后按电源键开机。结合实屏、USB 枚举和[启动日志](../skills/phone-coldboot-diagnosis/SKILL.md)核对。
- **待验证的插电开机**　目标是完全关机后接入外部电源自动启动。分别测试墙充和电脑 USB，单独记录关机时一直连线的情况。
