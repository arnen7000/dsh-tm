# -*- coding: utf-8 -*-
"""开工前自检：这台机器现在能不能安全地开始干活 / 能不能安全地换机器。

为什么需要它（双机开发的真实痛点）：
  · 换了机器忘了 `git pull`，在旧代码上改了一堆；
  · 新机器 clone 后钩子是关的（`core.hooksPath` 默认空），等于没有提交检查；
  · 一台机器发了版，另一台还停在旧 VERSION，于是又发了一次；
  · 做了一半的东西留在本地，换机器后谁也想不起来。

用法：
    python scripts/preflight.py            # 只看本地状态
    python scripts/preflight.py --fetch    # 先 fetch 再比远端（要网络）

退出码：有 FAIL 返回 1，只有 WARN 返回 0。
"""
import io
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = []          # [(level, 标题, 细节)]


def run(*args, cwd=ROOT):
    try:
        p = subprocess.run(args, cwd=cwd, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=120)
        return p.returncode, (p.stdout or "").strip()
    except (OSError, subprocess.SubprocessError) as exc:
        return -1, str(exc)


def add(level, title, detail=""):
    RESULTS.append((level, title, detail))


def read(rel):
    path = os.path.join(ROOT, rel)
    if not os.path.isfile(path):
        return ""
    with io.open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def main(argv):
    do_fetch = "--fetch" in argv

    # ── 1. 是不是 git 仓库 ──────────────────────────────────────────
    rc, branch = run("git", "rev-parse", "--abbrev-ref", "HEAD")
    if rc != 0:
        add("FAIL", "这里不是 git 仓库",
            "开发机必须用 git clone，不能用便携包（便携包里没有 .git）")
        return report()
    add("PASS", "git 仓库，当前分支：%s" % branch)

    if branch != "main":
        add("WARN", "当前不在 main 上", "确认这是你有意为之（wip 分支？）")

    # ── 2. 工作区干净吗 ────────────────────────────────────────────
    rc, dirty = run("git", "status", "--porcelain")
    if dirty:
        lines = dirty.splitlines()
        add("WARN", "工作区有 %d 处未提交改动" % len(lines),
            "换机器前必须提交或推到 wip 分支；否则这些改动只存在于这台机器")
    else:
        add("PASS", "工作区干净")

    # ── 3. 与远端的差距 ───────────────────────────────────────────
    if do_fetch:
        rc, _ = run("git", "fetch", "--all", "--tags", "--prune")
        add("PASS" if rc == 0 else "WARN", "已 fetch 远端",
            "" if rc == 0 else "网络不通？下面的远端比较可能是旧数据")

    rc, has_origin = run("git", "rev-parse", "--verify", "--quiet", "origin/main")
    if rc == 0:
        _, ahead = run("git", "rev-list", "--count", "origin/main..HEAD")
        _, behind = run("git", "rev-list", "--count", "HEAD..origin/main")
        ahead, behind = int(ahead or 0), int(behind or 0)
        if behind:
            add("FAIL", "落后 origin/main %d 个提交" % behind, "先 git pull --ff-only")
        if ahead:
            add("FAIL", "本地领先 origin/main %d 个提交" % ahead,
                "换机器前必须 push；否则这些提交只在这台机器")
        if not ahead and not behind:
            add("PASS", "与 origin/main 同步")
    else:
        add("WARN", "没有 origin/main 引用", "还没 push 过？或者没配远端")

    # ── 4. 提交钩子 ───────────────────────────────────────────────
    rc, hooks = run("git", "config", "--get", "core.hooksPath")
    if hooks.strip() == ".githooks":
        add("PASS", "提交钩子已启用")
    else:
        add("WARN", "提交钩子未启用（core.hooksPath=%r）" % hooks,
            "新机器 clone 后默认是关的：git config core.hooksPath .githooks")

    # ── 5. ruff ──────────────────────────────────────────────────
    ruff = shutil.which("ruff")
    if not ruff:
        rc, out = run(sys.executable, "-m", "ruff", "--version")
        ruff = "python -m ruff" if rc == 0 else ""
    add("PASS" if ruff else "WARN", "ruff 可用" if ruff else "ruff 不可用",
        "" if ruff else "钩子里的 F/E9 检查会跳过；pip install ruff")

    # ── 6. tkinter ───────────────────────────────────────────────
    # 管理器实际用的是**包内**运行时（Windows 便携包里带 tkinter），
    # 系统 python 有没有 tkinter 不影响它。所以先看包内的，再退回当前解释器。
    bundled = os.path.join(ROOT, "runtime", "python", "python.exe")
    if not os.path.isfile(bundled):
        bundled = os.path.join(ROOT, "runtime", "python", "bin", "python3")
    probe = bundled if os.path.isfile(bundled) else sys.executable
    rc, _ = run(probe, "-c", "import tkinter")
    where = "包内运行时" if probe == bundled else "当前解释器"
    add("PASS" if rc == 0 else "WARN",
        "%s 带 tkinter（能跑 GUI）" % where if rc == 0 else "%s 没有 tkinter" % where,
        "" if rc == 0 else "只能跑 CLI 与回归；GUI 需要 python.org 安装包或 brew install python-tk")

    # ── 7. 版本与发版状态 ─────────────────────────────────────────
    version = read("VERSION").strip()
    rc, tag = run("git", "describe", "--tags", "--abbrev=0")
    tag = tag.lstrip("v") if rc == 0 else ""
    if version and tag:
        if version == tag:
            add("PASS", "VERSION=%s 与最新 tag 一致（已发布）" % version)
        else:
            add("WARN", "VERSION=%s，最新 tag=v%s" % (version, tag),
                "要么有未发布的改动，要么忘了打 tag")
    elif version:
        add("WARN", "还没有任何 tag", "VERSION=%s" % version)

    changelog = read("CHANGELOG.md")
    has_pending = "## [待发布]" in changelog
    add("PASS" if not has_pending else "WARN",
        "CHANGELOG 没有未发布条目" if not has_pending else "CHANGELOG 有 [待发布] 条目",
        "" if not has_pending else "说明有改动还没发版")

    # ── 8. 远端有没有别人没做完的分支 ─────────────────────────────
    rc, wip = run("git", "branch", "-r", "--list", "origin/wip/*")
    if wip:
        add("WARN", "远端有未完成的 wip 分支", wip.replace("\n", " / "))
    else:
        add("PASS", "远端没有遗留的 wip 分支")

    return report(branch, version)


def report(branch="", version=""):
    icons = {"PASS": "[ ok ]", "WARN": "[warn]", "FAIL": "[FAIL]"}
    print("===== dsh-tm 开工自检 =====")
    print("目录：%s" % ROOT)
    print("")
    for level, title, detail in RESULTS:
        print("%s %s" % (icons[level], title))
        if detail:
            for line in str(detail).splitlines():
                print("       %s" % line)
    fails = [r for r in RESULTS if r[0] == "FAIL"]
    warns = [r for r in RESULTS if r[0] == "WARN"]
    print("")
    print("结果：%d 项通过 / %d 项提醒 / %d 项必须先处理"
          % (len(RESULTS) - len(fails) - len(warns), len(warns), len(fails)))
    if fails:
        print("")
        print("先把上面标 [FAIL] 的处理掉，再开始干活。")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
