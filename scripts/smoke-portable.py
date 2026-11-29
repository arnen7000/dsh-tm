# -*- coding: utf-8 -*-
"""成品包冒烟测试：把要发出去的 zip 解压到临时目录，**用它自带的运行时**真跑一遍。

为什么单独一个脚本
------------------
`test-portable.py` 只核对「文件名 == 包内 VERSION == README-FIRST == CHANGELOG」，
它不看包能不能跑。而发布前最怕的是：一致性全对，解压后却起不来（缺运行时、
CLI 参数被改坏、配置默认路径写死）。所以这里做的是**执行**验证：

  1. 解压到临时目录（系统临时目录，不碰安装根）
  2. 用包内 Python 跑 `dsh-tm.py --version`，必须等于包内 VERSION
  3. 用一份**零槽隔离配置**跑 `list --json` / `doctor --json`，必须 ok
  4. 核对 `start-manager.bat` 无 BOM + CRLF（cmd.exe 的硬要求）
  5. 无论成败，临时目录一定删掉

跑法：
    python scripts/smoke-portable.py                 # 用 dist/ 里最新的 zip
    python scripts/smoke-portable.py path/to/x.zip   # 指定 zip

退出码 0 = 全过；1 = 有失败。
"""
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAILS = []
TOTAL = 0


def ck(cond, msg, extra=""):
    global TOTAL
    TOTAL += 1
    mark = "PASS" if cond else "FAIL"
    print("  %s  %s%s" % (mark, msg, (" | " + str(extra)[:110]) if extra else ""))
    if not cond:
        FAILS.append(msg)


def _newest_zip():
    cands = sorted(glob.glob(os.path.join(REPO, "dist", "dsh-tm-*-portable.zip")),
                   key=os.path.getmtime)
    return cands[-1] if cands else ""


def _py_in(pkg):
    """包内自带解释器（Windows / macOS 两种布局）。"""
    for rel in (("runtime", "python", "python.exe"),
                ("runtime", "python", "bin", "python3"),
                ("runtime", "python", "bin", "python")):
        p = os.path.join(pkg, *rel)
        if os.path.isfile(p):
            return p
    return ""


def main(argv):
    zip_path = argv[1] if len(argv) > 1 else _newest_zip()
    if not zip_path or not os.path.isfile(zip_path):
        print("找不到便携包（先跑 scripts/make-portable.py）：%s" % (zip_path or "dist/*.zip"))
        return 1
    print("冒烟目标：%s（%.1f MB）" % (zip_path, os.path.getsize(zip_path) / 1048576))

    work = tempfile.mkdtemp(prefix="dsh-smoke-")
    try:
        with zipfile.ZipFile(zip_path) as z:
            z.extractall(work)
        tops = [d for d in os.listdir(work) if os.path.isdir(os.path.join(work, d))]
        pkg = os.path.join(work, tops[0]) if len(tops) == 1 else work
        ck(bool(tops), "包内只有一个顶层目录", tops)
        ck(os.path.isfile(os.path.join(pkg, "dsh-tm.py")), "包内有 dsh-tm.py")

        ver = ""
        vp = os.path.join(pkg, "VERSION")
        if os.path.isfile(vp):
            with open(vp, encoding="utf-8-sig") as f:
                ver = f.read().strip()
        ck(bool(ver), "包内 VERSION 可读", ver)

        py = _py_in(pkg)
        ck(bool(py), "包内自带 Python 运行时", py.replace(pkg, "<pkg>") if py else "")

        if py and ver:
            def run(*args):
                return subprocess.run(
                    [py, os.path.join(pkg, "dsh-tm.py")] + list(args),
                    capture_output=True, text=True, encoding="utf-8",
                    errors="replace", timeout=180, cwd=pkg)

            p = run("--version")
            out = (p.stdout or "").strip()
            ck(p.returncode == 0 and out == "dsh-tm " + ver,
               "--version 与包内 VERSION 一致", "%r rc=%s" % (out, p.returncode))

            cfg = os.path.join(work, "smoke-config.json")
            with open(cfg, "w", encoding="utf-8") as f:
                json.dump({"install_base": os.path.join(work, "base"),
                           "temp_root": os.path.join(work, "tmp"),
                           "versions": {}}, f)
            for cmd in ("list", "doctor"):
                p = run("--config", cfg, cmd, "--json")
                try:
                    d = json.loads(p.stdout or "")
                except Exception:
                    ck(False, "%s --json 能解析" % cmd, (p.stdout or p.stderr or "")[:80])
                    continue
                ck(d.get("ok") is True and d.get("schema_version") == 1,
                   "%s --json 返回 ok 且 schema_version=1" % cmd,
                   "ok=%s schema=%s count=%s" % (d.get("ok"), d.get("schema_version"),
                                                 d.get("count")))

        bat = os.path.join(pkg, "start-manager.bat")
        if os.path.isfile(bat):
            raw = open(bat, "rb").read()
            ck(raw[:3] != b"\xef\xbb\xbf" and b"\r\n" in raw,
               "start-manager.bat 无 BOM 且是 CRLF（cmd.exe 的硬要求）")
        else:
            ck(os.path.isfile(os.path.join(pkg, "start-manager.command"))
               or os.path.isfile(os.path.join(pkg, "start-manager.sh")),
               "有对应平台的启动器")

        ck(os.path.isfile(os.path.join(pkg, "README-FIRST.txt")), "包内有 README-FIRST.txt")
    finally:
        shutil.rmtree(work, ignore_errors=True)

    print("")
    if FAILS:
        print("RESULT: FAIL（%d/%d 项）：%s" % (len(FAILS), TOTAL, "; ".join(FAILS)))
        return 1
    print("RESULT: ALL PASS（%d 项）" % TOTAL)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
