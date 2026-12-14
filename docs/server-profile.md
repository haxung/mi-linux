# 命令行服务器的无线、亮屏与耗电设置

## 亮屏时间与待机功耗

**缩短亮屏时间。** 安装本仓库新版按键程序后，两机默认亮屏 15 秒。cmi 按住电源键约 3 秒后松手关机，raphael 的长按阈值为 5 秒。对偶尔查看控制台的服务器，可以在对应的 `cmi-screen.service` 或 `raphael-screen.service` 上执行 `systemctl edit 服务名`，添加以下配置，再重启该服务。数值为 1–300 秒；删除这一行并重载、重启服务即可恢复默认。已持续黑屏的设备不会因缩短超时进一步节电。

```ini
[Service]
Environment=SCREEN_TIMEOUT_SEC=5
```

**比较待机功耗。** 在相同电量区间、供电条件、屏幕状态及无线负载下，每轮只改一项，例如暂停一个闲置容器。拔线后在手机本地每 10 秒记录电池电量计的 `current_now` 和 `voltage_now`，每种配置至少记录 10 分钟。放电段用每个样本的 `abs(current_uA) × voltage_uV / 10^9` 得到毫瓦，再比较平均值。复测 Wi-Fi SSH 和需要保留的服务。限充阈值用于管理电池，节电幅度需在相同工作负载下另测。

## 长期无线连接

对已由 NetworkManager 管理的 Wi-Fi，在目标 Linux 上以 root 执行。先用 nmcli device 找到无线接口；示例为 wlan0。

```sh
set -eu
iface=wlan0
uuid=$(nmcli -g GENERAL.CON-UUID device show "$iface")
test -n "$uuid"
install -D -m644 network/90-server-wifi.conf /etc/NetworkManager/conf.d/90-server-wifi.conf
nmcli general reload conf
nmcli -g 802-11-wireless.powersave,connection.autoconnect connection show uuid "$uuid"
iw dev "$iface" set power_save off
iw dev "$iface" get power_save
```

配置文件中的 `wifi.powersave=2` 供使用默认值的连接在激活时关闭省电。若选中的服务器连接显式覆盖该值，用 `nmcli connection modify uuid "$uuid" 802-11-wireless.powersave 2`。若要它开机自动连接，将该连接的 `connection.autoconnect` 设为 `yes`。iw 用于让当前关联立即生效。用 `ip -4 route show default dev wlan0` 找到无线网关，再指定 `ping -I wlan0` 验证；重连后再读 iw 状态。[NetworkManager 配置参考](https://networkmanager.dev/docs/api/latest/NetworkManager.conf.html)

cmi 的 Fedora 实机在普通重启和软件精简后，`iw` 仍显示省电关闭，Wi-Fi 取得 DHCP 租约，无线网关可达。raphael 的 Debian 也使用 NetworkManager，本项设置仅在 cmi 上验证。长期掉线率和耗电变化尚待测量。[cmi 软件精简与复测](../cmi/fedora.md#cmi-j2-根盘精简)
