# -*- coding: utf-8 -*-
"""文档与事实的一致性回归。

为什么要它（2026-11-29 的教训）：同一组数字我手工改过三次 ——
「19 套」→「21 套」→「22 套」，散在 README / CONTRIBUTING / PR 模板 / 工程总结 /
发布清单五个文件里，每次都要靠人记得全改。漏一处，读者看到的就是错的数字。
同类问题还有：`macos.yml` 里把 `RELEASE_VERSION` 写死成 `0.1.15`（启用签名发布就发错版本）、
发布说明里冻结的文件名、`VERSION` 与 CHANGELOG 顶部不一致。

这里把「文档说的」和「仓库里真实存在的」对一遍，对不上就红。
只做静态解析，不启动任何东西。
"""
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAILS = []
TOTAL = 0


def ck(cond, msg, extra=""):
    global TOTAL
    TOTAL += 1
    print("  %s  %s%s" % ("PASS" if cond else "FAIL", msg,
                          (" | " + str(extra)[:150]) if extra else ""))
    if not cond:
        FAILS.append(msg)


def read(rel):
    with io.open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


# ── 1. 门禁注册的套数 ────────────────────────────────────────────────
check_all = read(os.path.join("scripts", "check-all.ps1"))
m = re.search(r"\$all = @\((.*?)\n    \)", check_all, re.S)
registered = re.findall(r"test-[\w-]+\.py", m.group(1)) if m else []
N = len(registered)
ck(N > 0, "check-all.ps1 里能解析出注册的回归套件", N)
ck(len(set(registered)) == N, "check-all.ps1 没有重复注册同一套件",
   [x for x in registered if registered.count(x) > 1])

# 每个注册的套件文件都必须真的存在（2026-11-29 之前挂过两个不存在的路径）
missing = [f for f in registered
           if not os.path.isfile(os.path.join(ROOT, "scripts", f))]
ck(not missing, "注册的套件文件都存在", missing)

# ── 2. 文档里宣称的套数必须等于 N ────────────────────────────────────
# 只认「当前事实」的写法；历史表格里的旧数字（如「0.1.8 时代只跑 19 套」）跳过。
CLAIM = re.compile(
    r"(\d+)\s*套离线回归|离线回归\s*(\d+)\s*套|"
    r"(\d+)\s*offline\s+(?:suites|regressions)|"
    r"（\+\s*(\d+)\s*套回归"
)
HISTORY = ("时代", "曾经", "历史", "0.1.8", "以前", "旧版")
DOCS = ("README.md", "CONTRIBUTING.md", ".github/PULL_REQUEST_TEMPLATE.md",
        os.path.join("docs", "工程经验总结.md"), os.path.join("docs", "发布前自检清单.md"))
claims = []
for rel in DOCS:
    path = os.path.join(ROOT, rel)
    if not os.path.isfile(path):
        continue
    for ln, line in enumerate(read(rel).splitlines(), 1):
        if any(h in line for h in HISTORY):
            continue
        for mt in CLAIM.finditer(line):
            num = next(g for g in mt.groups() if g)
            claims.append((rel, ln, int(num)))
bad = [c for c in claims if c[2] != N]
ck(not bad, "文档里宣称的套数与门禁实际注册数一致（%d 套）" % N, bad[:6])
ck(len(claims) >= 4, "至少 4 处文档在写套数（防止这个检查因正则失效而空过）", len(claims))

# ── 3. VERSION 与 CHANGELOG 顶部 ────────────────────────────────────
version = read("VERSION").strip()
tops = re.findall(r"^## \[(\d+\.\d+\.\d+)\]", read("CHANGELOG.md"), re.M)
ck(bool(tops) and tops[0] == version,
   "CHANGELOG 最新条目等于 VERSION", "VERSION=%s CHANGELOG=%s" % (version, tops[:2]))
sections = re.findall(r"^## \[([^\]]+)\]", read("CHANGELOG.md"), re.M)
ck(sections.count("待发布") <= 1, "CHANGELOG 最多一个 [待发布] 段", sections[:3])
if "待发布" in sections:
    ck(sections[0] == "待发布", "[待发布] 必须是最上面一段", sections[:2])

# ── 4. 工作流里不许把版本号写死 ─────────────────────────────────────
wf_dir = os.path.join(ROOT, ".github", "workflows")
hard = []
for name in sorted(os.listdir(wf_dir)):
    if not name.endswith((".yml", ".yaml")):
        continue
    for ln, line in enumerate(read(os.path.join(".github", "workflows", name)).splitlines(), 1):
        code = line.split("#", 1)[0]           # 注释里提历史版本是允许的
        if re.search(r"RELEASE_VERSION:\s*['\"]?\d", code):
            hard.append((name, ln, "RELEASE_VERSION 写死"))
        if re.search(r"group:\s*\S*v\d+\.\d+\.\d+", code):
            hard.append((name, ln, "concurrency group 带版本号"))
ck(not hard, "工作流里没有写死的版本号（版本只能来自 VERSION）", hard)

# ── 5. 基线文档自洽 ────────────────────────────────────────────────
base_path = os.path.join(ROOT, "docs", "基线.md")
if os.path.isfile(base_path):
    body = read(os.path.join("docs", "基线.md"))
    ids = [int(x) for x in re.findall(r"^\| B(\d+) \|", body, re.M)]
    ck(bool(ids) and ids == list(range(1, len(ids) + 1)),
       "基线文档的契约编号是连续的 B1..B%d" % len(ids), ids)
    ck("**适用版本" in body, "基线文档声明了适用版本")
    ck("变更记录" in body, "基线文档有变更记录表")

# ── 6. shell 脚本必须是 LF 行尾 ──────────────────────────────────
# CRLF 的 .sh / .command 在 macOS 上会报 `bad interpreter: /bin/bash^M`，
# 表现就是「双击没反应」，而 Windows 上一点异常都看不出来。
SKIP_DIRS = {".git", "runtime", "node_modules", "temp", "dist", ".workbuddy-ai"}
crlf = []
for dirpath, dirnames, filenames in os.walk(ROOT):
    dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
    for name in filenames:
        if not name.endswith((".sh", ".command")):
            continue
        full = os.path.join(dirpath, name)
        with open(full, "rb") as f:
            if b"\r\n" in f.read():
                crlf.append(os.path.relpath(full, ROOT))
ck(not crlf, "shell 脚本是 LF 行尾（CRLF 会让 macOS 报 bad interpreter）", crlf)

print("")
if FAILS:
    print("RESULT: FAIL（%d/%d 项）：%s" % (len(FAILS), TOTAL, "; ".join(FAILS)))
    sys.exit(1)
print("RESULT: ALL PASS（%d 项）" % TOTAL)
