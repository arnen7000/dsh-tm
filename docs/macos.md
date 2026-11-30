# macOS

DSH-TM 提供 Apple Silicon（arm64）与 Intel（x64）构建。App 声明的最低部署目标为 macOS 13.5。
实测的版本、环境与操作范围见下方[验收记录](#v0121-验收记录)。

## 使用 App

1. 从 [GitHub Releases](https://github.com/arnen7000/dsh-tm/releases/latest) 下载对应架构的 Mac ZIP 和同名 `.sha256`。
   Apple Silicon 选 `macos-arm64-unsigned`，Intel 选 `macos-x64-unsigned`。
   历史版本 v0.1.21 的 Mac ZIP 在 [对应的 Actions 产物](https://github.com/arnen7000/dsh-tm/actions/runs/46320604763)。
2. 在包含 ZIP 和校验清单的目录运行 `shasum -a 256 -c DSH-TM-0.1.22-macos-arm64-unsigned.zip.sha256`。
   Intel 将 `arm64` 换为 `x64`，其他版本用实际下载的文件名。通过后解压，把 `DSH-TM.app` 移到「应用程序」，
   用 Finder 的「显示简介」核对版本。
3. 双击启动，选择「安装官方版 dsh」或纳入已有 npm 版。管理器内置 Python/Tk、
   Node、npm 和 pnpm。首次安装槽和初始化 web profile 需要连接 npm 仓库。
4. 用槽位卡片打开浏览器。需要从终端运行槽时，在槽目录运行
   `./dsh.command` 或 `./dsh-cli.command`。停止脚本会核对该槽的进程身份。

GitHub 上名称带 `-unsigned` 的 ZIP 使用临时签名，尚未做 Developer ID 签名和 Apple 公证。
macOS 可能阻止首次启动。核对来源和 SHA-256 后，可按 [Apple 的打开方式](https://support.apple.com/zh-cn/102445)
为此 App 单独确认打开。

### 安装进行中

安装进度窗随管理器显示。「在后台继续」会隐藏进度窗，可从主界面的「安装进度」重新打开。
这期间已有槽仍可启动、停止、打开浏览器或复制入口。设置和更改槽会暂停。关闭主窗或用 Command-Q 退出时，管理器会提示先等待安装结束。
安装结束时刷新槽位，并在窗口和日志里汇总成功与失败。遇到下载超时可重试，未完成的安装会清除暂存文件。

维护者可在原生 Mac 上对解压后的包运行 `python3 scripts/test-macos-app.py --app /path/to/DSH-TM.app --dsh-version 0.2.2-rc.5`。
该检查从成品启动零槽和有槽 GUI，再以隔离配置验证安装、认证访问、启停、卸载备份和端口释放。
进度窗和后台队列可用 `python3 scripts/test-macos-install-gui.py` 在原生 Tk 中单独回归，安装结果由测试提供。

App 和源码默认共用 `~/Library/Application Support/DSH-TM/config.json`。
首次启动 Web 可能需要安装插件。等待 20 秒后，管理器会显示启动等候超时，CLI 默认返回失败，
槽进程仍可在后台完成初始化。管理器核实槽进程开始监听后会显示运行中。也可以点「停止」取消。
关闭管理器后，槽可以继续运行。新开管理器时，保留运行的槽可能需要重新取得认证入口。
可以回到原来已登录的浏览器标签页，或停止并重新启动该槽后再点「打开浏览器」。
移走 App 不会删除槽和备份。旧工作区里的配置可以显式打开。先退出旧管理器，
使用原配置路径进行升级，启动后用「槽体检」确认入口、运行时和数据目录。

```sh
python3 dsh_manager.pyw --config /path/to/old/config.json
python3 dsh-tm.py --config /path/to/old/config.json doctor --json
```

## 与 Windows 的使用差异

- 两个平台共用最多六槽的管理界面和 CLI JSON v1。官方安装、扫描纳入、卸载或移出管理、
  从备份恢复插件都从「设置 → 版本管理」进入。README 的截图在 Windows 上拍摄。
  Mac 的系统菜单、窗口布局和滚动行为受原生 Tk 与 macOS 窗口系统影响。
- Windows 便携包从程序目录读配置。macOS 的配置与日志默认位于
  `~/Library/Application Support/DSH-TM`。打开槽目录和浏览器时调用 macOS 的默认程序。
- macOS 槽内使用 `.command`。启动和 CLI 入口使用槽内 Node，可在管理器关闭后运行。
  停止入口使用管理器的进程身份检查。移动 App 或从 `DS-Manager.app` 升级后，如果旧停止脚本仍指向原路径，
  将旧停止脚本移到别处，再用「槽体检 → 修复」补上缺失的停止脚本。
- Windows 可在体检中把旧 PATH Node 固定到槽内。macOS 新装槽自带 Node 和 npm，
  旧配置仍可使用共享 Node。迁移旧数据时保留来源目录后，可重新纳入已有安装。
- Mac 的卸载备份使用逐文件复制与校验。Windows 上的同卷 NTFS 硬链接和 `robocopy` 快路仅在 Windows 可用。

## v0.1.21 验收记录

验收对象为发布标签提交 `c43215f`，GitHub Actions 运行
[`46320604763`](https://github.com/arnen7000/dsh-tm/actions/runs/46320604763)。

| 环境 | 验证范围 | 方法 |
| --- | --- | --- |
| **实体 Apple Silicon，macOS 27.0.1** | Apple Silicon ZIP 校验、App 启动、dsh `0.2.0-rc.2` 和 `0.2.2-rc.1` 的安装、HTTP 认证、启停、备份与卸载 | 校验 Actions 外层产物与内层 ZIP，使用独立 HOME、配置、端口和安装目录。复用隔离 npm 缓存。App 级脚本启动成品 GUI，槽安装和卸载使用共享实现，启停与状态调用成品 CLI |
| **同一实体 Mac，Python 3.12.15 / Tk 9** | 设置窗启动、关键菜单按钮、内容滚动和窗口单例。安装进度的显示、转后台与恢复 | 在发布标签源码上调用原生 Tk 按钮和滚动控件。进度测试使用受控安装结果 |
| **同一实体 Mac，APFS** | 15,000 个生成小文件共 120 MB，另含一个符号链接。复制和程序内校验 3.10 秒，完整卸载 5.21 秒 | 共享卸载入口的单次测量。逐文件 SHA-256 比对通过，保留链接记录和插件清单，槽目录已删除 |
| **GitHub Actions，macOS 15 arm64 / x64** | 两种构建、源码回归、解包的 App 级生命周期 | 两个架构作业通过。脚本覆盖 dsh `0.2.2-rc.1` 和 `0.2.2-rc.5`，第二次运行跳过 GUI 启动 |
| **GitHub Actions，`windows-latest` x64** | 门禁、便携包构建和解包后的 CLI 冒烟 | 发版运行的 Windows 作业通过。Windows 桌面人工点检见各次历史记录 |

本次未完成 v0.1.21 成品内通过鼠标或键盘逐按钮进行的安装、纳入、确认卸载和插件恢复。
实体 Intel Mac、macOS 13.5、物理双屏与不同缩放、物理触控板滚动和拖动吸附、全新账户的 Gatekeeper 首启、Apple 公证、
干净 npm 缓存的公网端到端安装、Windows 10/11 桌面逐项点检、源码环境 Python 3.8 / Tk 8.6 均未在本轮实测。
旧版 v0.1.15 的图形化旧槽接回和卸载有单独记录。
[v0.1.15 验收记录](https://github.com/arnen7000/dsh-tm/blob/v0.1.15/docs/test-coverage-v0.1.15.md)

## 环境自检

零槽启动后会在后台生成完整环境报告，文件为配置目录下的 `temp/env-check.out`。App 中可用「设置 → 维护 → 检查运行环境」查看结果。自检进行中仍可使用窗口，也可以在终端直接运行。

```sh
/Applications/DSH-TM.app/Contents/MacOS/DSH-TM --check-env
/Applications/DSH-TM.app/Contents/MacOS/DSH-TM --cli --json doctor
```

## Run from source

Use Python 3.8+ with Tk 8.6+ and a native Node distribution with npm. Node 24
is recommended for current dsh versions. Ensure pnpm is available on PATH for
profiles that require it on first launch.

```sh
python3 scripts/check-env.py
python3 dsh_manager.pyw
python3 dsh-tm.py list --json
```

The packaged executable supports `--cli` and `--check-env` from Terminal.

## 后续版本的 Apple 签名

以新的版本号发布 Developer ID 签名包。v0.1.11 公开发布后，标签和已有下载保持可追溯。

在仓库的 **Settings → Environments** 创建 `macos-signing`。在 **Deployment
branches and tags** 选 **Selected branches and tags**，添加类型为 **Branch**、
名称为 `codex/macos-support` 的规则。在 **Required reviewers** 添加批准人。
启用 **Prevent self-review** 时，由另一位指定审阅人批准触发账号发起的任务。

在这个 Environment 的 **Environment secrets** 添加以下值。

| Secret | 值 |
| --- | --- |
| `APPLE_CERTIFICATE_P12_BASE64` | Developer ID Application 证书及其私钥导出的 `.p12`，用 `base64 -i /path/to/signing.p12 \| pbcopy` 复制编码值 |
| `APPLE_CERTIFICATE_PASSWORD` | 导出 `.p12` 时设置的密码 |
| `APPLE_NOTARY_KEY_BASE64` | App Store Connect Team API Key 的 `.p8`，用 `base64 -i /path/to/AuthKey.p8 \| pbcopy` 复制编码值 |
| `APPLE_NOTARY_KEY_ID` | Team API Key 对应的 Key ID |
| `APPLE_NOTARY_ISSUER_ID` | App Store Connect Team API Keys 页的 Issuer ID |

发布方在 `codex/macos-support` 推送一条以 `chore(release): request macOS signing`
开头的提交，触发正式签名运行。流程先核实 `macos-signing` 存在且已配置批准人。

Windows 便携包与两个架构的 macOS 构建通过后，打开该运行的 **Summary**，
在 **Review deployments** 勾选 `macos-signing`，核对提交 SHA，再点 **Approve and deploy**。
签名步骤使用这次运行的构建产物，完成 Developer ID 签名、公证和票据装订，再解压验证。

通过签名验收后合并 PR。若同一运行的发布任务已因等待合并而停止，重跑该发布任务。
发布任务校验 `main` 源码与已签名源码一致，核对三个 ZIP 的校验值，然后创建正式 GitHub Release。

## 真机验收：备份链路（每次发 macOS 相关改动都要跑）

### 最省事的做法：跑采集脚本

```bash
bash /路径/to/scripts/collect-macos-report.command
```

它**只读**（不删不改），把系统版本、磁盘格式、每个槽的体积/条目数/符号链接数、
备份目录内容、日志里与备份相关的行，一起写到桌面上的 `dsh-tm-report-*.txt`，
跑完自动打开。把那份文件发回来即可 —— 里面没有 token，也没有密码。

下面的手工步骤留着，是为了在脚本跑不起来时（比如权限问题）还能自己查。

**背景**：备份有三档降级 —— 硬链接（仅 Windows）→ `robocopy`（仅 Windows）→ 逐文件 Python 复制。
macOS 只能走第三档，所以**慢是预期**，不是 bug。这里要采集的是"慢多少、数据对不对"。

> ⚠️ 用**不重要的槽**做这件事。卸载会删掉槽目录（备份成功之后）。

### 1. 卸载前，记三个数

```bash
CFG="$HOME/Library/Application Support/DSH-TM"     # 配置与日志
SLOT="$HOME/dsh-versions/dshV2"                    # 按实际 install_base 改

du -sh "$SLOT/.dsh-home"                           # 体积
find "$SLOT/.dsh-home" | wc -l                     # 条目数（含目录）
find "$SLOT/.dsh-home" -type l | wc -l             # 符号链接数
```

### 2. 卸载，并记下点「确认」的时刻

设置 → 版本管理 → 卸载 / 移出管理 → 选中该槽 → 卸载选中。

### 3. 卸载后，记四个数

```bash
BK=$(ls -td "$HOME/dsh备份"/*/ | head -1)          # install_base 下的 dsh备份
du -sh "$BK"
find "$BK" | wc -l
cat "$BK/_meta.json"
[ -f "$BK/_links.json" ] && grep -c '"path"' "$BK/_links.json"
```

### 4. 从日志取关键行

```bash
grep -E "已备份并核对通过|硬链接不可用" "$CFG/dsh-manager.log" | tail -3
```

期望看到（**这是正确的**）：

```
[v2] 已备份并核对通过：NNN 个文件 → /Users/…/dsh备份/v2-userdata-20261130-…（复制（硬链接不可用：not_windows））
```

### 5. 判定标准

| 检查 | 通过标准 |
|---|---|
| 备份条目数 | 与卸载前相差不超过「符号链接数 + 1」（差的是 `_links.json`） |
| `_meta.json` | 有槽名 / 实装版本 / 端口 / 数据目录 |
| `_links.json` | 条数 ≈ 卸载前的符号链接数；目标路径原样记录 |
| 日志里的备份方式 | `复制（硬链接不可用：not_windows）` —— **预期如此** |
| 耗时 | 记下来。这是决定"要不要给 macOS 实现快路"的唯一依据 |
| 槽目录 | 卸载后整个消失，不留空壳 |
| 备份可读 | 随便 `cat` 几个 `.yaml` / 会话文件，内容非空 |

### 6. 要发回去的东西

- 第 1、3 步的数字
- 第 4 步的日志行
- 耗时（两次时间戳之差）

> 有了这些数据才能决定下一步：如果 macOS 上几百 MB 的槽要十几分钟，
> 就值得实现 POSIX 硬链接（`os.link`）或 APFS 克隆（`clonefile`，写时复制、与源互不影响）；
> 如果只有一两分钟，就不值得为它引入跨平台风险。
