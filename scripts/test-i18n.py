# -*- coding: utf-8 -*-
"""离线回归：守护中英双语的完整性。

三条底线，每条都对应一次真实踩坑：

  1. **源码里每个 `T("中文")` 都要在 `lang/en.json` 里有译文。**
     漏一条不会报错，只会在英文界面里冒出一句中文 —— 靠人肉发现，2026-11-14
     就因此被用户连着抓到三轮（按钮、状态行、日志、环境检查）。

  2. **译文里不能出现字面 `/n`。**
     `\n` 写坏成 `/n` 时，界面会原样显示 `version:/n/n  · v2 ...`。
     这类错误肉眼在 JSON 里极难看出，必须让机器查。

  3. **译文不能是空串。** 空串会让那一处直接显示空白，比回退中文更糟。

跑法：python scripts/test-i18n.py    （退出码 0 = 全过，1 = 有失败）
"""
import ast
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, os.pardir))
EN_PATH = os.path.join(REPO, "lang", "en.json")

CJK = re.compile(r"[\u4e00-\u9fa5]")

# 这些**故意不翻**，出现在源码里但没有英文译文是正常的：
#   · dsh备份 —— 磁盘上真实的目录名，翻了路径就错
ALLOW_MISSING = {"dsh备份"}

FAILS = []


def chk(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ((" | " + str(detail)) if detail else ""))
    if not ok:
        FAILS.append(name)


def collect_keys():
    """源码里所有 `T("...")` 的中文 key（含 scripts/ 下的独立脚本）。"""
    keys = set()
    files = []
    for name in os.listdir(REPO):
        if name.endswith((".py", ".pyw")) and name.startswith("dsh"):
            files.append(os.path.join(REPO, name))
    scripts = os.path.join(REPO, "scripts")
    for name in os.listdir(scripts):
        if name.endswith(".py"):
            files.append(os.path.join(scripts, name))
    for path in files:
        try:
            src = io.open(path, encoding="utf-8-sig").read()
            tree = ast.parse(src)
        except Exception:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
               and node.func.id == "T" and node.args:
                a = node.args[0]
                if isinstance(a, ast.Constant) and isinstance(a.value, str) \
                   and CJK.search(a.value):
                    keys.add(a.value)
    return keys


def main():
    try:
        en = json.load(io.open(EN_PATH, encoding="utf-8-sig"))
    except Exception as e:
        chk("A1 en.json 可解析", False, e)
        print("\nRESULT: FAIL（1 项）")
        return 1
    chk("A1 en.json 可解析", isinstance(en, dict), "%d 条" % len(en))

    keys = collect_keys()
    chk("A2 源码里有可检查的文案", len(keys) > 300, "%d 条" % len(keys))

    # ① 覆盖率
    missing = sorted(k for k in keys if k not in en and k not in ALLOW_MISSING)
    chk("A3 每个 T() 中文 key 都有英文译文", not missing,
        "缺 %d 条：%s" % (len(missing), "；".join(m[:28] for m in missing[:5])))

    # ② 字面 /n（换行写坏）
    #    只查「该有换行却写成 /n」的：原文有 n 个换行、译文换行数对不上
    bad_nl = []
    for k, v in en.items():
        if "/n" not in v or not isinstance(k, str):
            continue
        # [Y/n]、node_modules/npm/... 这类正常斜杠：译文换行数已够，不算坏
        if k.count("\n") <= v.count("\n"):
            continue
        bad_nl.append(k[:40])
    chk("A4 没有把换行写成字面 /n", not bad_nl,
        "%d 条：%s" % (len(bad_nl), "；".join(bad_nl[:5])))

    # ③ 空译文
    empty = [k for k, v in en.items() if not (v or "").strip()]
    chk("A5 没有空译文", not empty, "%d 条" % len(empty))

    # ④ en.json 里不许有孤立的中文（说明漏翻了）
    still_cn = [k for k, v in en.items()
                if isinstance(v, str) and CJK.search(v) and v != k]
    chk("A6 译文里没有残留中文（除同名条目）", not still_cn,
        "%d 条：%s" % (len(still_cn), "；".join(still_cn[:5])))

    # ⑤ 关键 key 抽查：这几条漏了会很明显
    for k in ("启动", "停止", "设置", "界面语言", "卸载 / 移出管理"):
        chk("A7 关键文案有译文：%s" % k, k in en, en.get(k, "缺"))

    # ── B. 带参数的文案必须能被 retranslate 重译 ─────────────────────────
    # 2026-11-28 用户截图：英文界面里「目录」分组整段还是中文。
    # 根因是 `text=T("版本根：%s…") % path` —— 文字里代入了路径，切语言时
    # retranslate 反查不到 key，于是永远停在旧语言。set_text 把模板记在控件上。
    if REPO not in sys.path:
        sys.path.insert(0, REPO)
    import dsh_i18n as I

    class _W:
        """够 retranslate 用的假控件（不需要真的 Tk）。"""

        def __init__(self, text=""):
            self._t = text
            self._kids = []
            self._cfg = {}

        def winfo_children(self):
            return self._kids

        def cget(self, opt):
            if opt == "text":
                return self._t
            raise KeyError(opt)

        def configure(self, **kw):
            if "text" in kw:
                self._t = kw["text"]
            self._cfg.update(kw)

    _saved = I.lang()
    try:
        I.set_lang("zh")
        _w = _W()
        I.set_text(_w, "版本根：%s\n临时文件默认位于各槽的 .tmp", "D:/X")
        chk("B1 set_text 先按当前语言渲染（含参数）",
            _w.cget("text") == "版本根：D:/X\n临时文件默认位于各槽的 .tmp",
            _w.cget("text"))
        I.set_lang("en")
        I.retranslate(_w)
        _en_txt = _w.cget("text")
        chk("B2 切英文后带参数的文案被重译（这是用户报的那个 bug）",
            _en_txt.startswith("Versions directory: D:/X")
            and "Temporary files" in _en_txt, _en_txt)
        I.set_lang("zh")
        I.retranslate(_w)
        chk("B3 切回中文也正确",
            _w.cget("text") == "版本根：D:/X\n临时文件默认位于各槽的 .tmp",
            _w.cget("text"))

        # 子控件也要被覆盖（设置窗是嵌套的）
        _root = _W()
        _child = _W()
        _root._kids.append(_child)
        I.set_text(_child, "上限 %d。勾选数超过它时只显示靠前的几个 —— "
                           "想只看某几个，把不要的取消勾选即可。", 6)
        I.set_lang("en")
        I.retranslate(_root)
        chk("B4 retranslate 会递归到子控件",
            "6" in _child.cget("text") and CJK.search(_child.cget("text")) is None,
            _child.cget("text")[:60])

        # 不带参数的普通标签仍按老路子走（别把原机制改坏）
        _plain = _W()
        I.set_lang("zh")
        _plain.configure(text="设置")
        I.set_lang("en")
        I.retranslate(_plain)
        chk("B5 普通静态标签的反查机制没被破坏",
            _plain.cget("text") == "Settings", _plain.cget("text"))
    finally:
        I.set_lang(_saved)

    # ── C. 设置窗里不许再出现「模板 + 参数」直接塞给 text= 的写法 ─────────
    # 这些标签活得比语言切换久，必须走 set_text 才能重译。
    _src = io.open(os.path.join(REPO, "dsh_manager.pyw"), encoding="utf-8").read()
    _tree = ast.parse(_src)

    def _owner(lineno):
        best = None
        for n in ast.walk(_tree):
            if (isinstance(n, ast.FunctionDef) and n.lineno <= lineno
                    <= (getattr(n, "end_lineno", n.lineno) or n.lineno)):
                if best is None or n.lineno > best.lineno:
                    best = n
        return best.name if best else ""

    _long_lived = {"_dir_group", "_dir_group_single", "settings_hub_dialog"}
    _bad_sites = []
    for n in ast.walk(_tree):
        if isinstance(n, ast.keyword) and n.arg == "text":
            v = n.value
            if (isinstance(v, ast.BinOp) and isinstance(v.op, ast.Mod)
                    and isinstance(v.left, ast.Call)
                    and getattr(v.left.func, "id", "") == "T"
                    and _owner(v.lineno) in _long_lived):
                _bad_sites.append("%s:%d" % (_owner(v.lineno), v.lineno))
    chk("C1 设置窗里没有「text=T(...) % ...」的写法（要用 I18N.set_text）",
        not _bad_sites, ", ".join(_bad_sites))

    # ── D. 体检结果不能「停在旧语言」────────────────────────────────────
    # dsh_health 的消息在**检查那一刻**就用 T() 翻译好了，缓存不会自己变。
    # 切语言后如果不重查，英文界面里点开「槽体检」看到的还是中文。
    _has_mark = "HEALTH_LANG = I18N.lang()" in _src
    _has_cmp = "HEALTH_LANG != I18N.lang()" in _src
    chk("D1 体检缓存记录语言，并在显示前比对（不一致就重查）",
        _has_mark and _has_cmp,
        "记录=%s 比对=%s" % (_has_mark, _has_cmp))

    # 体检模块里的每一条文案，英文下都不能残留中文
    if REPO not in sys.path:
        sys.path.insert(0, REPO)
    import dsh_health as _H
    _hsrc = io.open(os.path.join(REPO, "dsh_health.py"), encoding="utf-8").read()
    _htree = ast.parse(_hsrc)
    _hkeys = set()
    for _n in ast.walk(_htree):
        if (isinstance(_n, ast.Call) and isinstance(_n.func, ast.Name)
                and _n.func.id == "T" and _n.args
                and isinstance(_n.args[0], ast.Constant)
                and isinstance(_n.args[0].value, str)):
            _hkeys.add(_n.args[0].value)
    _saved2 = I.lang()
    try:
        I.set_lang("en")
        _cjk_left = [k for k in _hkeys if CJK.search(I.T(k))]
    finally:
        I.set_lang(_saved2)
    chk("D2 dsh_health 的每条文案在英文下都不含中文",
        not _cjk_left and len(_hkeys) > 30,
        "共 %d 条，残留 %d 条：%s" % (len(_hkeys), len(_cjk_left),
                                    "；".join(x[:24] for x in _cjk_left[:5])))

    if FAILS:
        print("\nRESULT: FAIL（%d 项）：%s" % (len(FAILS), "; ".join(FAILS)))
        return 1
    print("\nRESULT: ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
