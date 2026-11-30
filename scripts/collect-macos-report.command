#!/bin/bash
# 在 macOS 上采集 dsh-tm 的现状，写一份报告到桌面。
#
# 这个脚本**只读**：不删除、不移动、不修改任何文件。
# 它做的事：读 config.json 找安装根 → 统计每个槽的体积/条目数/符号链接数
# → 列出备份目录 → 摘出日志里跟备份有关的那几行 → 记下磁盘格式。
#
# 用法（二选一）：
#   1) 终端里执行：  bash /路径/to/scripts/collect-macos-report.command
#   2) 右键 → 打开方式 → 终端（若提示"无法打开"，先执行一次 chmod +x 这个文件）
#
# 结束后会自动打开报告，把它发回给我即可（报告里没有 token，也没有密码）。

set -uo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
APP_SUPPORT="$HOME/Library/Application Support"
CFG_DIR="$APP_SUPPORT/DSH-TM"
CFG="$CFG_DIR/config.json"
STAMP=$(date +%Y%m%d-%H%M%S)

# 报告落点：优先桌面，写不了就退回用户目录
OUT="$HOME/Desktop/dsh-tm-report-$STAMP.txt"
mkdir -p "$HOME/Desktop" 2>/dev/null || true
if ! : > "$OUT" 2>/dev/null; then
    OUT="$HOME/dsh-tm-report-$STAMP.txt"
    : > "$OUT" 2>/dev/null || OUT="/tmp/dsh-tm-report-$STAMP.txt"
fi

collect_report() {
    echo "===== dsh-tm macOS 采集报告 ====="
    echo "时间：$(date)"
    echo ""

    echo "--- 1. 系统与磁盘 ---"
    sw_vers 2>/dev/null || echo "（sw_vers 不可用）"
    echo "架构：$(uname -m)"
    echo "内核：$(uname -r)"
    echo ""
    echo "根卷格式（硬链接快路的关键信息）："
    diskutil info / 2>/dev/null | grep -E "Volume Name|File System Personality|Read-Only Volume" || echo "（diskutil 不可用）"
    echo ""

    echo "--- 2. 配置 ---"
    if [ -f "$CFG" ]; then
        echo "配置文件：${CFG}（$(wc -c < "$CFG" | tr -d ' ') 字节）"
    else
        echo "** 没有找到 $CFG —— 管理器可能从未在这台机器上跑过 **"
    fi

    # plutil 处理 JSON 转义和 BOM。缺省路径与 macOS 管理器一致。
    BASE=""
    if [ -f "$CFG" ]; then
        BASE=$(/usr/bin/plutil -extract install_base raw -expect string -o - "$CFG" 2>/dev/null) || BASE=""
    fi
    BASE=${BASE:-$CFG_DIR}
    BASE="${BASE//<appsupport>/$APP_SUPPORT}"
    BASE="${BASE//<home>/$HOME}"
    case "$BASE" in
        "~"|"~/"*) BASE="$HOME${BASE:1}" ;;
    esac
    echo "安装根：$BASE"
    echo ""

    echo "--- 3. 每个槽 ---"
    found_slot=false
    for s in "$BASE/dsh-versions"/dshV*; do
        [ -d "$s" ] || continue
        found_slot=true
        echo ""
        echo "[$(basename "$s")]  $s"
        echo "  总体积：$(du -sh "$s" 2>/dev/null | cut -f1)"
        if [ -d "$s/.dsh-home" ]; then
            echo "  数据目录体积：$(du -sh "$s/.dsh-home" 2>/dev/null | cut -f1)"
            echo "  数据条目数：$(find "$s/.dsh-home" 2>/dev/null | wc -l | tr -d ' ')"
            echo "  符号链接数：$(find "$s/.dsh-home" -type l 2>/dev/null | wc -l | tr -d ' ')"
        else
            echo "  （没有 .dsh-home，可能是从未启动过的槽）"
        fi
        launchers=()
        for f in "$s"/*.command "$s"/*.bat; do
            [ -f "$f" ] && launchers+=("${f##*/}")
        done
        echo "  启动脚本：${launchers[*]:-（无）}"
    done
    "$found_slot" || echo "（$BASE/dsh-versions 下没有 dshV* 目录）"
    echo ""

    echo "--- 4. 备份目录 ---"
    found_backup=false
    for b in "$BASE/dsh备份"/*; do
        [ -d "$b" ] || continue
        found_backup=true
        echo ""
        echo "[$(basename "$b")]"
        echo "  体积：$(du -sh "$b" 2>/dev/null | cut -f1)"
        echo "  条目数：$(find "$b" 2>/dev/null | wc -l | tr -d ' ')"
        if [ -f "$b/_meta.json" ]; then
            echo "  _meta.json：有（$(wc -c < "$b/_meta.json" | tr -d ' ') 字节）"
        else
            echo "  _meta.json：**缺失**"
        fi
        if [ -f "$b/_links.json" ]; then
            echo "  _links.json：有，记录 $(grep -c '"path"' "$b/_links.json" 2>/dev/null) 条链接"
        else
            echo "  _links.json：无（这个槽没有符号链接）"
        fi
    done
    "$found_backup" || echo "（$BASE/dsh备份 为空或不存在）"
    echo ""

    echo "--- 5. 日志里与备份/卸载有关的行（最近 40 条）---"
    LOG="$CFG_DIR/dsh-manager.log"
    if [ -f "$LOG" ]; then
        echo "日志：${LOG}（$(wc -c < "$LOG" | tr -d ' ') 字节）"
        grep -E "已备份并核对通过|硬链接不可用|卸载|备份" "$LOG" 2>/dev/null | tail -40
        echo ""
        echo "最近 15 行（看有没有报错）："
        tail -15 "$LOG"
    else
        echo "** 没有找到 $LOG **"
    fi
    echo ""

    echo "--- 6. 版本 ---"
    if [ -f "$SCRIPT_DIR/../VERSION" ]; then
        echo "仓库里的 VERSION：$(tr -d '\r\n' < "$SCRIPT_DIR/../VERSION")"
    else
        echo "（找不到 $SCRIPT_DIR/../VERSION —— 报告可能不是从仓库里跑的）"
    fi
    echo ""

    echo "===== 报告结束 ====="
    echo ""
    echo "文件已保存到：$OUT"
    echo "把它发回给我即可。"
}

# 等 tee 写完后再打开报告。
collect_report 2>&1 | tee "$OUT" || exit $?

if command -v open >/dev/null 2>&1; then
    open "$OUT" 2>/dev/null || true
fi
