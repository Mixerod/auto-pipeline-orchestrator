#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
run_task.py — worker chạy trong MỖI ô. Dùng:  py run_task.py <task_id>

Mở ENGINE của task (claude / agy) ở chế độ INTERACTIVE BYPASS-PERMISSIONS,
giao nhiệm vụ qua FILE (không qua dòng lệnh -> tránh bị cắt newline). Sau khi bạn
/exit phiên, tự verify file output + cập nhật progress (lưới an toàn, phòng agent
quên chạy mark_done.py).

FIRE-AND-FORGET: script KHÔNG đọc/stream log của agent (subprocess thừa kế stdio).
Người dùng giám sát cửa sổ. Claude (trợ lý) KHÔNG theo dõi phiên này.
"""
import os
import sys
import subprocess

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _engine as E  # noqa: E402

E.reconf_utf8()


def main() -> int:
    cfg = E.load_config()
    if len(sys.argv) < 2:
        print("Dùng: py run_task.py <task_id>")
        print("task_id hợp lệ:", [t["id"] for t in cfg["tasks"]])
        return 2

    task = E.get_task(cfg, sys.argv[1])
    if not task:
        print(f"[run_task] Không có task id '{sys.argv[1]}'.")
        return 2

    engine_name, engine_def = E.resolve_engine(cfg, task)
    prompt = E.build_prompt(cfg, task)
    wrapped_fwd = E.write_wrapped(task["id"], prompt)
    launch_prompt = E.launch_prompt_for(wrapped_fwd, cfg)
    cmd = E.build_launch_argv(engine_def, launch_prompt)
    root = E.repo_root(cfg)

    print("=" * 70)
    print(f"  {cfg.get('title','PIPELINE')} · TASK {task['id']} — {task['label']}")
    print(f"  engine : {engine_name}  ({cmd[0]})")
    print(f"  cwd    : {root}")
    print(f"  output : {task.get('output')}")
    print(f"  prompt : {wrapped_fwd}")
    print(f"  mode   : INTERACTIVE / BYPASS-PERMISSIONS")
    print("=" * 70)
    print(f"[run_task] Mở TUI {engine_name} (bypass permissions). Bạn giám sát cửa sổ này.")
    print("[run_task] agent tự chạy mark_done.py khi xong. Gõ /exit (hoặc thoát) để đóng phiên.\n")

    try:
        env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE_CODE_CHILD")}
        rc = subprocess.run(cmd, cwd=root, env=env).returncode
    except FileNotFoundError:
        print(f"[run_task] LỖI: không tìm thấy '{engine_def.get('exe')}' trong PATH.")
        print("           Cài CLI tương ứng, hoặc dùng backup_prompts.txt để chạy thủ công.")
        return 1

    print(f"\n[run_task] phiên {engine_name} kết thúc (mã {rc}). Kiểm tra lại output...")
    ok, msg = E.verify_output(cfg, task)
    print(f"[run_task] kiểm tra output: {msg}")
    E.mark_status(cfg, task, "✅ Hoàn thành" if ok else "❌ Lỗi (chưa tạo file)")
    if not ok:
        print("[run_task] CHƯA hoàn thành — không thấy file output hợp lệ. Xem log trên.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
