# 01 · Kiến trúc & luồng dữ liệu (đa-engine)

Tài liệu này giải thích **cách** pipeline hoạt động và **vì sao** thiết kế như vậy. Đọc kèm
`SKILL.md` và `docs/03-hard-lessons.md`.

## 1. Mục tiêu

Đưa **1 yêu cầu bất kỳ** → Claude tự chia thành N task độc lập → mỗi task chạy trong **1 ô
Windows Terminal** bằng một phiên agent CLI riêng (claude / agy / codex), interactive +
auto-accept → mỗi ô tự ghi file kết quả và tự cập nhật bảng tiến độ. Người điều phối **buông
tay** sau khi kích hoạt (fire-and-forget). **Claude (trợ lý) không theo dõi** → tiết kiệm token.

Không dùng cơ chế **subagent**: song song ở đây là **nhiều tiến trình CLI thật**.

## 2. Luồng dữ liệu

```
spec.json ──scaffold.py──► pipelines/<slug>/
                              ├─ pipeline.json        (tasks, repo_root, default_engine,
                              │                          engines override, anti_hijack_files)
                              ├─ prompts/taskN.txt     (chỉ dẫn từng task, tự chứa)
                              ├─ _engine.py + 3 CLI    (generic, đa-engine)
                              ├─ progress.md           (bảng ⏳/✅/❌ + cột Engine)
                              └─ backup_prompts.txt    (chạy tay dự phòng, đúng engine)

orchestrate_commands.py ─► wt chia N ô ─► mỗi ô: cmd /k py run_task.py <id>
run_task.py <id> ─► resolve_engine(task)                         (claude|agy|codex)
                 ─► build_prompt (preamble + spec + footer)
                 ─► GHI run_cache/taskN_wrapped.txt
                 ─► build_launch_argv(engine, "<câu ngắn: đọc file wrapped>")
                 ─► <engine> ...  (bypass permissions / yolo)
                 ─► agent tự ghi output + tự chạy mark_done.py
                 ─► (sau /exit) run_task verify lại + cập nhật progress
```

## 3. Lớp ENGINE (điểm khác biệt so với bản gốc chỉ-claude)

`_engine.py` có **bảng `ENGINES`** mô tả cách gọi từng CLI ở chế độ interactive + bypass:

```python
ENGINES = {
  "claude": {"exe": "claude", "argv": ["{LAUNCH}", "--dangerously-skip-permissions"]},
  "agy":    {"exe": "agy",    "argv": ["-i", "{LAUNCH}", "--dangerously-skip-permissions"]},  # agy cần -i, KHÔNG positional
  "codex":  {"exe": "codex",  "argv": ["{LAUNCH}", "--yolo"]},
}
```

- `{LAUNCH}` = câu khởi động ngắn 1 dòng ASCII (BÀI HỌC 1) trỏ tới file prompt đầy đủ.
- `resolve_engine(cfg, task)`: chọn engine theo thứ tự `task["engine"]` → `cfg["default_engine"]`
  → `"claude"`.
- `build_launch_argv()`: `shutil.which(exe)` rồi thay `{LAUNCH}` → argv hoàn chỉnh cho `subprocess`.
- **Override không cần sửa code:** khoá `engines` trong `pipeline.json` (hoặc `spec.json`) được
  *merge nông* lên bảng mặc định — đổi flag, đổi sang headless (`-p`), hay thêm engine mới đều được.

**Tất cả phần còn lại engine-agnostic:** `verify_output` (kiểm tra FILE, không phụ thuộc CLI),
`mark_done.py`, `orchestrate_commands.py`. Vì verify dựa trên file nên chống ✅-giả đúng cho mọi
engine — điều này càng quan trọng khi trộn nhiều CLI có hành vi exit-code khác nhau.

## 4. Vì sao verify dựa trên FILE chứ không exit-code

Mỗi CLI có quy ước exit-code riêng và đều có thể "thoát sạch" mà chưa làm gì (hỏi lại rồi bị
/exit). Nguồn-sự-thật duy nhất đáng tin là: **file output có tồn tại & đủ lớn không**. Xem
`verify_output()` và BÀI HỌC 3 trong `docs/03-hard-lessons.md`.

## 5. Vì sao fire-and-forget (không theo dõi)

- **Token:** đọc/stream log của N phiên agent vào ngữ cảnh Claude là rất tốn token và vô ích —
  kết quả đã nằm ở file output + `progress.md`.
- **Ổn định:** không treo chờ TUI, không phụ thuộc định dạng log.
- **An toàn:** classifier của Claude Code chặn trợ lý tự spawn agent-YOLO; nên người dùng tự bấm
  chạy, Claude chỉ sinh script + đưa lệnh. Xem `docs/03` §6.
