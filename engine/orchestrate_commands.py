#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
orchestrate_commands.py — mở Windows Terminal chia ô, mỗi ô 1 task. FIRE-AND-FORGET.

Đọc pipeline.json, dựng lệnh `wt` split-pane cho TẤT CẢ task rồi kích hoạt + thoát ngay.
KHÔNG theo dõi, KHÔNG đợi, KHÔNG đọc log (tiết kiệm token + tránh treo). Khi mỗi ô xong,
run_task.py/mark_done.py tự cập nhật progress. Mỗi ô tự chọn engine theo task['engine'].

Dùng:  py orchestrate_commands.py            (kích hoạt)
        py orchestrate_commands.py --dry-run  (chỉ in lệnh wt)

LƯU Ý layout: dùng split-pane xen kẽ -V/-H (cascade) — hợp lệ với số task bất kỳ.
Muốn layout đẹp hơn thì chỉnh tay hàm build_wt_args().
"""
import os
import sys
import shutil
import subprocess

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _engine as E  # noqa: E402

E.reconf_utf8()

HERE = os.path.dirname(os.path.abspath(__file__))
RUN_TASK = os.path.join(HERE, "run_task.py")
PY = sys.executable or "py"


def pane_cmd(task_id, auto_close=False):
    """argv 'cmd /k py run_task.py <id>' cho 1 ô; auto_close (chế độ nối đợt) dùng /c để ô tự đóng khi xong."""
    inner = f'"{PY}" "{RUN_TASK}" {task_id}'
    return ["cmd", "/c" if auto_close else "/k", inner]


def build_wt_args(cfg):
    root = E.repo_root(cfg)
    tasks = cfg["tasks"]
    close = bool(cfg.get("auto_close"))
    args = ["wt"]
    for i, t in enumerate(tasks):
        eng = t.get("engine") or cfg.get("default_engine") or E.DEFAULT_ENGINE
        title = f"{t['id']}·{eng}·{t['label']}"[:48]
        if i == 0:
            args += ["new-tab", "--title", title, "-d", root] + pane_cmd(t["id"], close)
        else:
            direction = "-V" if i % 2 == 1 else "-H"
            args += [";", "split-pane", direction, "--title", title, "-d", root] + pane_cmd(t["id"], close)
    return args


def main() -> int:
    cfg = E.load_config()
    dry = "--dry-run" in sys.argv

    if not os.path.exists(RUN_TASK):
        print(f"[orchestrate] Thiếu {RUN_TASK}")
        return 1

    wt = shutil.which("wt") or shutil.which("wt.exe")
    if not wt and not dry:
        print("[orchestrate] Không thấy Windows Terminal (wt). Cài wt hoặc dùng backup_prompts.txt.")
        return 1

    args = build_wt_args(cfg)
    if wt:
        args[0] = wt

    print(f"[orchestrate] {cfg.get('title','PIPELINE')} — {len(cfg['tasks'])} ô")
    print("[orchestrate] Lệnh wt:")
    print("  " + " ".join(("^;" if a == ";" else (f'"{a}"' if " " in a else a)) for a in args))

    if dry:
        print("[orchestrate] --dry-run: không kích hoạt.")
        return 0

    env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE_CODE_CHILD")}
    subprocess.Popen(args, cwd=E.repo_root(cfg), close_fds=True, env=env)
    print(f"[orchestrate] Đã kích hoạt {len(cfg['tasks'])} ô. KẾT THÚC (fire-and-forget).")
    print(f"[orchestrate] Theo dõi tiến độ: {E._progress_path(cfg)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
