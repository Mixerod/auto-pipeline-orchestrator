#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
wait_done.py — chế độ nối đợt: đứng chờ tới khi mọi task trong progress.md có trạng thái cuối (✅ hoặc ❌).

Chạy NỀN từ phiên Claude (run_in_background), không hỏi định kỳ: lúc chờ không tốn token, xong mới
gọi Claude dậy một lần. Không gọi model, không đọc log.

Dùng:  py wait_done.py [--timeout-min 240] [--every-sec 30]
Thoát: 0 mọi task ✅ · 2 có task ❌ · 3 hết giờ.
"""
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
FINAL = ("✅", "❌")


def status_of(progress_text, label):
    """Ô trạng thái của dòng có nhãn label trong bảng progress.md, hoặc None nếu không có dòng."""
    match = re.search(r"\|\s*" + re.escape(label) + r"\s*\|([^|]*)\|", progress_text)
    return match.group(1).strip() if match else None


def unfinished(progress_text, labels):
    """Nhãn chưa có trạng thái cuối (thiếu dòng cũng tính là chưa xong)."""
    return [lb for lb in labels if not (status_of(progress_text, lb) or "").startswith(FINAL)]


def arg(name, default):
    return int(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    with open(os.path.join(HERE, "pipeline.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    labels = [t["label"] for t in cfg["tasks"]]
    progress = os.path.join(HERE, cfg.get("progress", "progress.md"))
    deadline = time.time() + arg("--timeout-min", 240) * 60
    every = arg("--every-sec", 30)
    while True:
        with open(progress, encoding="utf-8") as f:
            text = f.read()
        left = unfinished(text, labels)
        if not left or time.time() > deadline:
            break
        time.sleep(every)
    for lb in labels:
        print(f"[wait] {lb}: {status_of(text, lb)}")
    if left:
        print(f"[wait] HẾT GIỜ, còn: {', '.join(left)}")
        return 3
    return 2 if any((status_of(text, lb) or "").startswith("❌") for lb in labels) else 0


if __name__ == "__main__":
    sys.exit(main())
