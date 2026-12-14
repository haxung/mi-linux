# cmi Fedora 镜像的恢复与首次登录

已取得配套恢复包的机主从第一节开始。自行制作镜像的机主按机型手册设置工作目录和最终 boot 的路径、摘要，从第二节开始。slim-r1 已通过离线验收，尚待从该根盘实机冷启动。源码制作步骤见[制作镜像](README.md#制作镜像)。

## 校验收到的包

同机包应有配套的 `boot.img`、`userdata.ext4.zst`、`SHA256SUMS` 和 `verification/userdata.SHA256`。先与提供者核实校验清单的来源。下面的 `BUNDLE` 和 `REPO` 分别指向恢复包和本仓库的绝对路径，将 `TMPDIR` 指向有至少 4 GiB 可用空间的 Linux 工作目录，并从这里到预检结束使用同一个 root shell。

```sh
set -eu
export PATH="$PATH:/usr/sbin:/sbin"
(cd "$BUNDLE" && sha256sum -c SHA256SUMS)
WORK=$(mktemp -d "${TMPDIR:?请设置工作目录}/cmi-fedora.XXXXXXXX")
zstd -d --sparse "$BUNDLE/userdata.ext4.zst" -o "$WORK/userdata.ext4"
(cd "$WORK" && sha256sum -c "$BUNDLE/verification/userdata.SHA256")
e2fsck -fn "$WORK/userdata.ext4"
BOOT_IMAGE="$BUNDLE/boot.img"
BOOT_SHA256=$(awk '$2 == "boot.img" {print $1}' "$BUNDLE/SHA256SUMS")
```

boot 内的 initramfs 校验 userdata 的文件系统 UUID 和卷内的 Fedora 根标记。整卷恢复会带入镜像的 UUID；仅把文件拷到另一个 ext4 卷时，应按目标卷的 UUID 和根标记重建 initramfs 与 boot。

## 在写盘前设置管理员

slim-r1 的 `root` 密码已锁定，镜像中未预置机主的 SSH 授权公钥。请在能运行 Fedora ARM64 程序的 Linux 维护环境中以 root 操作解压后的工作副本。自建镜像请保持 `BUNDLE` 未设置，并沿用制作 initramfs 时的 `ROOT_UUID` 和 `ROOT_ID`。同机包使用随包核验的 boot 与根盘。把 `PUBKEY` 设为**自己的单行 OpenSSH 公钥文件**。脚本挂载镜像工作副本，并在运行 passwd 时绑定工作站的 /dev。镜像的 srv 下应恰有一个 Fedora 子目录。

```sh
set -eu
(
    awk 'NR == 1 && $1 ~ /^(ssh-|ecdsa-|sk-)/ { pub=1 } END { exit !(NR == 1 && pub) }' "$PUBKEY"
    ssh-keygen -lf - < "$PUBKEY" >/dev/null
    if [ -z "${BUNDLE:-}" ]; then
        : "${ROOT_UUID:?请沿用构建时的 UUID}" "${ROOT_ID:?请沿用构建时的根标记}"
    fi
    image_uuid=$(blkid -p -s UUID -o value "$WORK/userdata.ext4")
    test "$image_uuid" = "${ROOT_UUID-$image_uuid}" || { echo "根卷 UUID 与构建记录不符" >&2; exit 1; }
    mnt=$(mktemp -d)
    mount -o loop "$WORK/userdata.ext4" "$mnt"
    trap 'umount "$mnt" && rmdir "$mnt"' EXIT
    set -- "$mnt"/srv/*
    test "$#" -eq 1 && test -d "$1" && test ! -L "$1" || exit 1
    root=$1
    image_id=${root##*/}
    test "$image_id" = "${ROOT_ID-$image_id}" || { echo "根目录与构建记录不符" >&2; exit 1; }
    test "$(cat "$root/etc/cmi-root-id")" = "$image_id"
    grep -qx ID=fedora "$root/usr/lib/os-release"
    mount --bind /dev "$root/dev"
    trap 'umount "$root/dev"; umount "$mnt" && rmdir "$mnt"' EXIT
    chroot "$root" /usr/bin/passwd root
    install -d -o 0 -g 0 -m 0700 "$root/root/.ssh"
    install -o 0 -g 0 -m 0600 "$PUBKEY" "$root/root/.ssh/authorized_keys"
    setfiles -F -r "$root" "$root/etc/selinux/targeted/contexts/files/file_contexts" "$root/root/.ssh" "$root/etc/shadow"
    umount "$root/dev"
    trap 'umount "$mnt" && rmdir "$mnt"' EXIT
    umount "$mnt"
    trap - EXIT
    rmdir "$mnt"
    "$REPO/cmi/check-rootfs" "$WORK/userdata.ext4" --fedora-subdir "$image_uuid" "$image_id" --user root
)
(cd "$WORK" && sha256sum userdata.ext4 > personalized.SHA256)
```

个性化镜像含机主登录配置，应私下保存。

## 同机恢复与试启动

整卷写入 userdata 会覆盖 Android、原 Linux 根和该分区上的个人文件、容器与业务数据。决定覆盖前，先把原 boot 和 userdata 备份到机外并校验。

1. 在工作站用 `fastboot devices` 选中手机，将该次枚举的序列号设为环境变量 `ANDROID_SERIAL`。继续使用个性化根盘时生成的 `personalized.SHA256`。为 `TMPDIR` 预留一份展开镜像的空间，供脚本保存此次实际校验和写入的副本。

2. 在工作站运行下列命令。脚本校验镜像摘要和 ext4 格式，通过同一序列号核对产品为 cmi、Bootloader 已解锁，并比较 userdata 容量与镜像的逻辑字节数。核对屏幕上的设备和容量后输入 `WRITE-cmi-userdata` 才会写入。成功后手机停留在 Fastboot。

   ```sh
   set -eu
   export ANDROID_SERIAL TMPDIR
   DATA_SHA256=$(awk '$2 == "userdata.ext4" {print $1}' "$WORK/personalized.SHA256")
   "$REPO/scripts/cmi-fastboot" userdata "$WORK/userdata.ext4" "$DATA_SHA256"
   ```

3. 在同一 Fastboot 会话中，同机包使用已核实清单中 boot.img 的 `BOOT_SHA256`，自建包使用最终 cmi-uboot.img 的摘要，运行 `"$REPO/scripts/cmi-fastboot" trial "$BOOT_IMAGE" "$BOOT_SHA256"`。trial 只临时加载启动镜像。此时 userdata 已被覆盖。看到 Fedora tty1 后，按下一节登录验收。

## USB 登录与无线联网

手机端的 USB NCM 固定地址为 **172.16.42.1/30**。Linux 工作站上先用 `ip -br link` 对比插线前后的网卡，设置 `USB_IF` 为新出现的接口。该直连链路无需网关；首次连接请在手机 tty1 运行 `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`，核对 SSH 客户端显示的主机指纹。

```sh
sudo ip link set dev "$USB_IF" up
sudo ip address replace 172.16.42.2/30 dev "$USB_IF"
ssh -i "$SSH_PRIVATE_KEY" root@172.16.42.1
```

`SSH_PRIVATE_KEY` 是保存在工作站上的对应私钥路径。若出现登录拒绝，先在 tty1 用自己设置的密码登录，查看 `systemctl status cmi-usb sshd`、授权公钥和文件权限。已进入 Fedora 后，可用 `nmcli --ask device wifi connect "$SSID" ifname wlan0` 配置自己的无线。Wi-Fi 通过 DHCP 取得地址。用 `ip -4 route show default dev wlan0` 查看无线网关，再用 `ping -I wlan0 网关地址` 验证连通性。

## 确认试启动结果并设为默认

在手机的 SSH 会话中执行以下命令：

```sh
cat /etc/fedora-release
uname -r
findmnt -no SOURCE,FSROOT /
cat /etc/cmi-root-id
getenforce
systemctl is-active cmi-usb sshd
systemctl --failed
ip -4 route show default dev wlan0
```

同机包应显示 Fedora 45、Linux 7.3.7、userdata 上的 `/srv/$ROOT_ID` 以及对应根标记。确认 SELinux 为 Enforcing，两项服务均为 active。用 `ping -I wlan0 -c 3 "$GATEWAY"` 测试上一步读出的无线网关。若无法登录或根挂载不符，保留旧 boot，按[失败阶段恢复](../docs/preparation-and-recovery.md#刷写失败后怎样恢复)。

决定将已验收的镜像设为默认时，重新进入原厂 Fastboot，用 `fastboot devices` 核对本次序列号。在工作站使用试启动时的同一文件和摘要：

```sh
"$REPO/scripts/cmi-fastboot" install "$BOOT_IMAGE" "$BOOT_SHA256"
```

脚本确认后写入 boot 并重启。按镜像字节数读回 boot 比对 SHA-256，在这次普通重启后复核内核与根挂载。再拔掉 USB 和充电线，按住电源键约 3 秒后松手关机，黑屏 30 秒后手动开机，重新登录复核。分别记录两次结果。[冷启动诊断](../skills/phone-coldboot-diagnosis/SKILL.md)
