# RAX3000QY · FerroOS 固件（GitHub Actions 云编译）

给 **中国移动 CMCC RAX3000QY**（高通 IPQ5018 + QCN6122，128MiB NAND / DS35M1GA，UBI 槽 48MiB）编一份 **FerroOS 用户态**固件。

不是复刻 FerroOS 整棵树，而是照 `dzgogo/rax3000q-immortalwrt-ds35m1ga` 的工程模型做"轻量包装"：

```
ImmortalWrt 25.12.2（固定 commit）
  + dzgogo 的板级移植 overlay（哈希校验后定点覆盖，已验证能刷机）
  + FerroOS 的 package/zte/*（zte-core / ferro-web / ferro-ipsec-gw / ddns-scripts-alidns）
  = 无 LuCI、只有 ForgeUI 的 RAX3000QY 固件
```

编译**全部在 GitHub Actions 上跑**，本地不需要 git / gh / WSL / 虚拟机，也不需要 Docker —— 网页上传文件 + 点一次 Run 就行。

## 一键使用

1. 在 GitHub 新建一个 **public** 空仓库（例如 `rax3000qy-ferroos`），不要勾选自动生成 README。
2. 网页进仓库 → **Add file** → **Upload files**，把本目录里的 `.github` 和 `configs` 两个文件夹整个拖进去 → Commit。
   - 拖文件夹不方便时，用 **Create new file**，文件名直接敲 `.github/workflows/build.yml`，再把本文件内容粘进去；`configs/ferroos-rax3000qy.config.seed` 同理。
3. 打开 **Actions** 标签 → 左侧 `FerroOS-RAX3000QY` → 右侧 **Run workflow**：
   - `ferroos_ref`：留 `main`（也可以是 tag 如 `v6.1.4`，或 40 位 commit SHA）
   - `jobs`：留 `4`（2 核 runner 用 4；想快一点可试 6，内存不够会 OOM）
4. 等 2～4 小时。产物在 run 页面底部 **Artifacts** → `FerroOS-RAX3000QY-<run号>.zip`。

产物里会有：

| 文件 | 用途 |
|---|---|
| `*squashfs-sysupgrade.bin` | 已在 ImmortalWrt 上时直接 sysupgrade 刷 |
| `*squashfs-factory.ubi` | 原厂/QSDK 底包下用 UBI 方式刷 |
| `*initramfs*uImage.itb` | tftpboot 或救砖用（RAM 启动，不写 flash） |
| `config.full` | 本次实际完整 .config，出问题先看这个 |
| `build.log` | 编译日志 |
| `ferroos-commit.txt` | 本次用的 FerroOS 提交，可复现 |

## 这个 workflow 干了什么

1. 回收 runner 磁盘（要求 ≥25GiB 空闲，否则直接失败，避免磁盘打满的半成品）。
2. 装编译依赖 + Rust（`aarch64-unknown-linux-musl` 目标，FerroOS 的 `ferro-apid` 是 Rust 写的）。
3. `git init + fetch --depth=1` 取 ImmortalWrt **`4fc16f29…bd6ed5`（25.12.2 / Linux 6.12.103）**，校验 HEAD。
4. 浅克隆 dzgogo 的 `RAX3000QY-Immortalwrt-Passwall` 分支，先 `sha256sum -c input.sha256`，再跑它的 `apply_port.py` —— 19 个 payload 逐个哈希守卫后覆盖，任何一个原文件被上游改动就会 `source mismatch` 中止，不会悄悄编出个坏镜像。
5. 浅克隆 FerroOS，**两处必要改写**后才挂进树里：
   - `zte-core/Makefile` 的 target 白名单加 `TARGET_qualcommax_ipq50xx`（不加则 zte-core 在菜单里消失、defconfig 选不上、镜像里没有 ForgeUI/apid）；
   - 去掉 `cargo build` 的 `--offline`（干净 runner 没有 `~/.cargo` 缓存，留着必炸）。
   然后把 `zte-core / zte-rs / ferro-web / ferro-ipsec-gw / ddns-scripts-alidns` 拷到 `package/ferroos/`（`zte-rs` 必须和 `zte-core` 并排，Makefile 靠 `../zte-rs` 找 Rust 源码）。
6. 用 dzgogo 的 `feeds.conf.lock` 当 `feeds.conf`，`feeds update -a` 后逐个 `rev-parse` 校验 4 个 feed 的 commit 没漂。
7. 写 `config.seed` → `make defconfig` → 再强制剔掉所有 `CONFIG_PACKAGE_luci*` → 再 `defconfig` → 断言：
   - 必须有 `zte-core` / `ferro-web` / `ferro-ipsec-gw` / `kmod-ath11k-smallbuffers` / `ath11k-firmware-ipq5018-qcn6122` / `ipq-wifi-cmcc_rax3000q`；
   - 必须没有 `kmod-ath11k`（会和 smallbuffers 变体冲突）、没有 `luci`；
   - 必须有 `DEVICE_cmcc_rax3000q` 和 `CONFIG_TARGET_ROOTFS_INITRAMFS`。
8. `make download` → `make target/linux/prepare` → `make -j4 V=s ZWRT_BUILD_ID=<FerroOS 40 位 commit>`。
9. 收产物，量一下 sysupgrade 是否 >48MiB（超了直接报错，不给你个刷进去就变砖的镜像）。

## config 口径（与本仓库 `configs/*.config.seed` 一致）

- **零 LuCI**：`luci` / `luci-base` / `luci-mod-admin-full` / `luci-compat` 全部 not set，Web 只有 `ferro-web` 装的 `/www/index.html` + `/www/ferro`，后端是 `uhttpd` + `ferro-apid`。
- **无线**：`kmod-ath11k-ahb` + `kmod-ath11k-smallbuffers`（256MiB 内存必须开 smallbuffers，否则容易 OOM 掉 5G 频段）+ QCN6122 固件 + `ipq-wifi-cmcc_rax3000q` 板级 BDF。
- **不含** PassWall / OpenClash / Argon 主题（那些是 dzgogo 另一条分支的口味）。FerroOS 的 `ferro-ipsec-gw` 自带 IPsec 站点互联；要科学上网请自己加包。
- **加** `zram-swap`：256MiB 内存跑 Rust 守护进程，用压缩内存顶 swap，比开 swap 分区稳。
- 版本号写成 `25.12.2-rax-qy-ferroos`，镜像文件名不带版本串（`# CONFIG_VERSION_FILENAMES is not set`），sysupgrade 匹配靠 `CMCC RAX3000Q` 的 vendor+model。

## 已知风险（照实说）

1. **FerroOS 的硬件加速特性在这台机器上不存在**。`zte-hal` 的 SoC 枚举只有 ZX279133/279132/Realtek 9617c/9607dm；NPU、48M WOE、硬件 SQM v5、PON/FTTR、BTTL IPsec 全是中兴光猫专属。IPQ5018 上 `detect.rs` 匹配不到板子会返回 `None`，`/api/capabilities` 走通用降级菜单。所以这份固件得到的价值是 **ForgeUI + ferro-apid + 事务回滚 + 签名 OTA + 应用商店框架 + 通用网络/无线管理**，不是"硬件加速"。想在这台机器上要硬件卸载，只有 NSS 那条路（`kkstone/immortalwrt-ipq50xx` 的 21.02 分支，已停更），官方主线从未合并 NSS。
2. **zte-core 的 target 白名单是我改的，没在真机上验证过**。白名单外的 target 上游从没测过 ferro-apid 在 ipq50xx 上跑起来。编译能过 ≠ 板子上 apid 不崩。第一次刷建议先刷 initramfs（tftpboot 或 sysupgrade 到 RAM），起来后 `pgrep -f apid`、`curl 127.0.0.1:8080/api/capabilities` 看一眼再决定是否落盘。
3. **48MiB 槽位**。dzgogo 的 PassWall 版本实测 `rootfs_data` 只剩约 3.1MiB。这份去掉 LuCI/PassWall 后余量会大一些，但仍紧；workflow 里做了 >48MiB 的硬拦截，真超了就往 seed 里删包（先删 `ferro-ipsec-gw`、`ddns-scripts-alidns`、`socat`）。
4. **首次编译可能死在网络或 feed 上**，不是配方问题。GitHub runner 拉 `immortalwrt` 全量 feed 偶尔超时，重跑一次即可；`make download` 失败会退化成 `-j1 V=s` 再试一次。
5. **`ferro-web` 的 `dist/`**。上游有 node 就 `scripts/build.mjs` 重编前端，没有就用仓库里带的 `dist/`。Actions 里没装 node，走 `dist/` 路径；如果上游某次提交没带 `dist/`，这一步会装出个空 `/www/ferro`，日志里能看到。
6. `apply_port.py` 的哈希守卫是**按 ImmortalWrt 25.12.2 那个固定 commit** 算的。把 `IMMORTAL_COMMIT` 换成别的版本一定 `source mismatch` —— 这是设计如此，别改。

## 想改什么，改哪里

| 目标 | 改哪 |
|---|---|
| 换底座版本 | `env.IMMORTAL_COMMIT`（但 overlay 哈希会失配，除非同步换 dzgogo 的 bundle） |
| 换 FerroOS 版本 | Run workflow 时填 `ferroos_ref` |
| 加/减软件包 | `configs/ferroos-rax3000qy.config.seed` |
| 不要 initramfs | seed 里删 `CONFIG_TARGET_ROOTFS_INITRAMFS=y` 和对应断言 |
| 换板级分支 | `env.RAX_REF`（`main` / `rax-official-25.12.2-argon-openclash` 等） |

## 许可

本仓库只有 workflow 和 config，不含上游代码。ImmortalWrt 与 OpenWrt 为 GPL-2.0，dzgogo 的移植包按其仓库许可，FerroOS 为 GPL-2.0-only。分发固件时请一并提供对应源码（`config.full` + 上述三个仓库的 commit 即可复现）。
