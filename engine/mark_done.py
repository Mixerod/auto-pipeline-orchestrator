#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mark_done.py — agent tự gọi cuối phiên:  python <pipeline>/mark_done.py <task_id>

Luôn VERIFY file output (qua _engine.verify_output) trước khi tick ✅ -> chống ✅ giả
dù engine nào (claude/agy/gemini) gọi. Cũng được run_task.py gọi lại như lưới an toàn.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _engine as E  # noqa: E402

E.reconf_utf8()


def main() -> int:
    cfg = E.load_config()
    if len(sys.argv) < 2:
        print("Dùng: python mark_done.py <task_id>")
        return 2
    task = E.get_task(cfg, sys.argv[1])
    if not task:
        print(f"[mark_done] Không có task id '{sys.argv[1]}'.")
        return 2
    ok, msg = E.verify_output(cfg, task)
    print(f"[mark_done] kiểm tra output: {msg}")
    E.mark_status(cfg, task, "✅ Hoàn thành" if ok else "❌ Lỗi (chưa tạo file)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
