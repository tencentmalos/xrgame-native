# 改用公共 Turnip 分支（2026-12-26）

## 结论

- `build-turnip.sh`、`linux-steam/build-gpu.sh`、`prepare-linux.sh`、`package-components.py` 和子模块都锁定 `mesa-mirror` 的 `malos/main` [`be97103c0216`](https://github.com/tencentmalos/mesa-mirror/commit/be97103c0216cad01a5053e17ccf804ab6bb4a3a)，不再打补丁。原来的 8 个 Turnip / Mesa 补丁已是该分支的提交，补丁文件留作 xrg17 及之前版本的记录。
- 应用的三处驱动白名单（X11 AHB、`fdmviz`、`TU_MAX_SAMPLES`）已加入 `turnip-be97103-xrg18`。
- **应用默认驱动仍是 xrg17。** 出 APK 时会检查默认版本在组件包里，所以要在 xrg18 组件包就绪后，和 `XrGameRuntimeVersions.TURNIP` 一起改。

## 相对 xrg17 的变化

- 官方 Mesa 更新到 2026-12-01。
- 每次 dispatch 前重发 A8XX 计算状态。
- A8XX 重新打开 LRZ 快速清除，并修复选择位未初始化（`a52d6abf751`）。用户决定不加 `TU_DEBUG=nolrzfc`，也不以 Alyx 复测作为前提。`TU_DEBUG=lrzfc` 已删除。
- X11 呈现适配了官方的改动：Wine 的 AHB 路径保留提前等待 fence 和 MAILBOX 图像数，宿主窗口的 Present 事件从宿主连接读取。

## 验证

| 项目 | 结果 |
|---|---|
| `build-turnip.sh`（容器，NDK r27d） | X11/AHB 版 `a5bedbab…`、应用进程版 `faddaf7a…`，ICD 与 HAL 入口齐全。两次独立构建的 SHA-256 相同 |
| `linux-steam/build-gpu.sh`（aarch64 glibc + Zink） | 编译通过，GLX 与宿主呈现入口齐全 |
| Mesa 单元测试 | 29 项通过 |
| `package-turnip-validation.py` | 用仿照 xrg17 结构的替代基包走完打包和组件检查。基包哈希不符、驱动不是公共分支构建时都会拒绝。没有用真正的 xrg17 包跑过 |
| `XrGameMsaaTest`、`XrGameRuntimeTest` 的驱动相关用例 | 在 M5 上脱离 Gradle 编译运行通过，未跑需要 Robolectric 的两项 |

## 未验证

- 没有上真机。Wine 的 X11/AHB 呈现、官方 Steam 客户端的宿主呈现、XR 合成都只编译过。
- 没有出 APK，没有生成包含 xrg18 的组件包。

## 切换到 xrg18

1. 用 `build-turnip.sh` 的两个产物和 `turnip-55186f1-xrg17.zip` 运行 `package-turnip-validation.py`。
2. 用 `prepare-runtime-bundle.py` 生成新的组件包，驱动换成 `turnip-be97103-xrg18.zip`。
3. 把 `XrGameRuntimeVersions.TURNIP` 改为 `turnip-be97103-xrg18`，出 APK，先跑一个已安装的游戏。

回退时把默认版本改回 xrg17，或还原本次合入。
