# 02 · Bảng tham chiếu 3 CLI engine (cách gọi bypass-permissions)

Tổng hợp cú pháp gọi từng agent CLI ở chế độ **non-interactive (headless)** và **bypass
permissions / YOLO**. Đây là tri thức đã mã hoá vào bảng `ENGINES` trong `engine/_engine.py`.

> ⚠️ Flag có thể đổi theo phiên bản CLI. Luôn xác nhận bằng `<cli> --help` trên máy bạn.
> Engine layer được thiết kế để override flag qua `pipeline.json["engines"]` mà không sửa code.

## 1. Bảng tóm tắt

| Engine | `exe` | Headless (1 phát rồi thoát) | Interactive + seed prompt | Bypass permissions / YOLO |
| --- | --- | --- | --- | --- |
| **Claude Code** | `claude` | `claude -p "prompt"` | `claude "prompt"` (positional) | `--dangerously-skip-permissions` |
| **Antigravity** | `agy` | `agy -p "prompt"` | `agy "prompt"` (positional) | `--dangerously-skip-permissions` |
| **Gemini CLI** | `gemini` | `gemini -p "prompt"` | `gemini -i "prompt"` | `--yolo` / `-y` / `--approval-mode=yolo` |

**Mặc định trong engine (interactive, để người dùng giám sát cửa sổ):**
```
claude  "<câu ngắn>" --dangerously-skip-permissions
agy     "<câu ngắn>" --dangerously-skip-permissions
gemini  -i "<câu ngắn>" --yolo
```

## 2. Claude Code CLI (`claude`)

- **Headless:** `claude -p "<prompt>"` — in 1 phản hồi rồi thoát.
- **Interactive seed:** truyền prompt **positional** → mở REPL với prompt khởi tạo.
- **Bypass:** `--dangerously-skip-permissions` (auto-accept mọi thao tác: ghi file, bash, web).
  Lần đầu trong 1 thư mục hiện dialog "Bypass Permissions mode" — Accept 1 lần / folder.
- **Windows:** `claude` thường là `claude.CMD` → BÀI HỌC 1 (đừng truyền prompt nhiều dòng/`"`).

## 3. Antigravity CLI (`agy`) — Google

- Binary tên **`agy`** (không phải `antigravity`). Cài: trên Windows nằm ở
  `%LOCALAPPDATA%\Antigravity\`; Unix `~/.local/bin/`. Thêm vào PATH theo hướng dẫn installer.
- **Headless:** `agy -p "<prompt>"` — chạy không mở TUI, hữu ích cho automation/script.
- **Bypass:** `agy --dangerously-skip-permissions` — **dùng đúng tên flag như claude**,
  auto-approve mọi tool/lệnh (YOLO no-confirmation). Cũng có `/permissions` → auto-accept trong TUI.
- **Sandbox:** agy có sandbox cấp HĐH (nsjail/sandbox-exec). Lưu ý đã có báo cáo
  `--dangerously-skip-permissions` vô hiệu hoá cả `--sandbox` → cân nhắc khi chạy mã không tin cậy.
- Hỗ trợ Gemini + tuỳ chọn Claude/open-source backend; có spawn subagent nội bộ (khác với skill
  này — ở đây ta điều phối nhiều process `agy` thật trên các ô).

## 4. Gemini CLI (`gemini`) — Google

- **Headless:** `gemini -p "<prompt>"` — 1 phản hồi rồi thoát. (Lưu ý: ở chế độ non-interactive
  một số bản từng "hỏi lại thay vì làm" → kết hợp YOLO để auto-approve công cụ.)
- **Interactive seed:** `gemini -i "<prompt>"` (`--prompt-interactive`) — chạy prompt rồi vào TUI.
- **YOLO / auto-approve:** `--yolo` (alias `-y`) **hoặc** `--approval-mode=yolo`. Các mode:
  `default` (hỏi mỗi tool), `auto_edit` (tự duyệt edit, hỏi cái khác), `yolo` (tự duyệt tất cả).
  **Không** dùng `--yolo` và `--approval-mode` cùng lúc.
- YOLO bỏ qua xác nhận an toàn → chỉ dùng trong môi trường cô lập/dùng-một-lần.

## 5. Đổi sang headless cho engine bất kỳ (không sửa code)

Trong `spec.json` (hoặc `pipeline.json`) thêm khoá `engines` để override `argv`:

```json
"engines": {
  "gemini": { "exe": "gemini", "argv": ["-p", "{LAUNCH}", "--yolo"] },
  "agy":    { "exe": "agy",    "argv": ["-p", "{LAUNCH}", "--dangerously-skip-permissions"] }
}
```

Lưu ý: headless thì cửa sổ ô đóng nhanh hơn; vẫn an toàn vì `run_task.py` verify file output
sau khi tiến trình kết thúc. Với headless + prompt dài, BÀI HỌC 1 vẫn áp dụng (truyền câu ngắn
trỏ file, để agent tự đọc file nhiệm vụ).

## Nguồn (đã tra cứu)

- Gemini CLI configuration — google-gemini.github.io/gemini-cli, geminicli.com/docs
- Gemini CLI YOLO mode (`--yolo`, `-y`, `--approval-mode`) — inventivehq.com knowledge-base
- Antigravity CLI hands-on (`agy`, `-p`, headless) — dev.to (arindam), medium google-cloud,
  datacamp; antigravity.google/docs/cli-using
- Antigravity `--dangerously-skip-permissions` & YOLO — dev.to (gde), Google AI Developers Forum,
  github.com/google-antigravity/antigravity-cli
