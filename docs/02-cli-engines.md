# 02 · Bảng tham chiếu 3 CLI engine (cách gọi bypass-permissions)

Tổng hợp cú pháp gọi từng agent CLI ở chế độ **non-interactive (headless)** và **bypass
permissions / YOLO**. Đây là tri thức đã mã hoá vào bảng `ENGINES` trong `engine/_engine.py`.

> ⚠️ Flag có thể đổi theo phiên bản CLI. Luôn xác nhận bằng `<cli> --help` trên máy bạn.
> Engine layer được thiết kế để override flag qua `pipeline.json["engines"]` mà không sửa code.

## 1. Bảng tóm tắt

| Engine | `exe` | Headless (1 phát rồi thoát) | Interactive + seed prompt | Bypass permissions / YOLO |
| --- | --- | --- | --- | --- |
| **Claude Code** | `claude` | `claude -p "prompt"` | `claude "prompt"` (positional) | `--dangerously-skip-permissions` |
| **Antigravity** | `agy` | `agy -p "prompt"` | `agy -i "prompt"` (BẮT BUỘC `-i`; KHÔNG có positional) | `--dangerously-skip-permissions` |
| **Codex CLI** | `codex` | `codex exec "prompt" --yolo` | `codex "prompt"` (positional) | `--yolo` (hoặc `--dangerously-bypass-approvals-and-sandbox`) |

**Mặc định trong engine (interactive, để người dùng giám sát cửa sổ):**
```
claude  "<câu ngắn>" --dangerously-skip-permissions
agy     -i "<câu ngắn>" --dangerously-skip-permissions
codex   "<câu ngắn>" --yolo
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
- **Headless:** `agy -p "<prompt>"` (alias `--print`/`--prompt`) — chạy không mở TUI.
- **Interactive seed:** `agy -i "<prompt>"` (`--prompt-interactive`) — seed prompt rồi vào TUI.
  ⚠️ agy **KHÔNG** nhận prompt dạng **positional** (khác claude): `agy "<prompt>"` sẽ mở TUI
  nhưng **không nhận nhiệm vụ** → đứng hình. Engine vì vậy dùng `["-i", "{LAUNCH}", ...]`.
- **Bypass:** `agy --dangerously-skip-permissions` — **dùng đúng tên flag như claude**,
  auto-approve mọi tool/lệnh (YOLO no-confirmation). Cũng có `/permissions` → auto-accept trong TUI.
- **Sandbox:** agy có sandbox cấp HĐH (nsjail/sandbox-exec). Lưu ý đã có báo cáo
  `--dangerously-skip-permissions` vô hiệu hoá cả `--sandbox` → cân nhắc khi chạy mã không tin cậy.
- Backend Gemini, tuỳ chọn Claude/open-source; có spawn subagent nội bộ (khác với skill
  này — ở đây ta điều phối nhiều process `agy` thật trên các ô).

## 4. Codex CLI (`codex`) — OpenAI

- Binary tên **`codex`** (trên Windows thường là `codex.CMD` via npm global). Cài: `npm install -g @openai/codex` (hoặc binary độc lập).
- **Tra cứu từ `codex --help` (bản cài thực tế):**
  - Interactive: `codex [OPTIONS] [PROMPT]`
  - Non-interactive (headless): `codex exec [OPTIONS] [PROMPT]`
  - Bypass xác nhận & sandbox: `--yolo` (alias ngắn gọn, tiện lợi tương đương `--dangerously-bypass-approvals-and-sandbox` — bỏ qua mọi bước hỏi duyệt lệnh và sandbox).
- **Headless:** `codex exec "<prompt>" --yolo` — chạy không tương tác rồi thoát.
- **Interactive seed:** `codex "<prompt>" --yolo` — nhận prompt positional khởi tạo và mở TUI.
- **Ngữ cảnh (context window):** ~254k tokens.
- **Thế mạnh phù hợp:** Các tác vụ nhỏ, rõ ràng, đọc ít file (nhanh, gọn, không cần ngữ cảnh triệu token).

## 5. Đổi sang headless cho engine bất kỳ (không sửa code)

Trong `spec.json` (hoặc `pipeline.json`) thêm khoá `engines` để override `argv`:

```json
"engines": {
  "codex":  { "exe": "codex",  "argv": ["exec", "{LAUNCH}", "--yolo"] },
  "agy":    { "exe": "agy",    "argv": ["-p", "{LAUNCH}", "--dangerously-skip-permissions"] }
}
```

Lưu ý: headless thì cửa sổ ô đóng nhanh hơn; vẫn an toàn vì `run_task.py` verify file output
sau khi tiến trình kết thúc. Với headless + prompt dài, BÀI HỌC 1 vẫn áp dụng (truyền câu ngắn
trỏ file, để agent tự đọc file nhiệm vụ).

## Nguồn (đã tra cứu)

- Antigravity CLI hands-on (`agy`, `-p`, headless) — dev.to (arindam), medium google-cloud,
  datacamp; antigravity.google/docs/cli-using
- Antigravity `--dangerously-skip-permissions` & YOLO — dev.to (gde), Google AI Developers Forum,
  github.com/google-antigravity/antigravity-cli
