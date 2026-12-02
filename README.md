# auto-pipeline-orchestrator

Skill (Claude Code / **Freebuff** / chuẩn Agent Skills) điều phối **nhiều phiên agent CLI chạy song song** trên Windows Terminal —
mỗi ô = 1 task độc lập, **fire-and-forget**, **bypass permissions (YOLO)**, tự cập nhật tiến độ.
Generic cho **mọi chủ đề** (không khoá lĩnh vực) và gọi được **3 engine**:

| Engine | `exe` | Interactive + bypass (mặc định) |
| --- | --- | --- |
| Claude Code | `claude` | `claude "<câu 1 dòng>" --dangerously-skip-permissions` |
| Antigravity | `agy` | `agy -i "<câu 1 dòng>" --dangerously-skip-permissions` (bắt buộc `-i`) |
| Codex CLI | `codex` | `codex "<câu 1 dòng>" --yolo` |

## Ý tưởng

Người dùng đưa **1 yêu cầu** → Claude tự phân tích → chia 2–6 task độc lập → **hỏi người dùng
giao engine nào cho từng task** → sinh `spec.json` → chạy `scaffold.py` → sinh thư mục pipeline
self-contained (script `.py` + prompt + bảng tiến độ) → **hỏi người dùng** có muốn tự mở bung TUI
(`orchestrate_commands.py`) và theo dõi bằng `wait_done.py` để báo cáo khi xong không (nếu không,
chỉ đưa lệnh chạy và dừng để tiết kiệm token).

## Cấu trúc

```
SKILL.md                  ← định nghĩa skill (quy trình, quy tắc đặt tên, triết lý)
scaffold.py               ← sinh 1 pipeline từ spec JSON
pipeline.example.json     ← mẫu spec đa-engine (rules_file, context_limit)
test_scaffold.py          ← test của scaffold (codex, rules_file, context_limit, engine lạ)
engine/                   ← 5 script generic (scaffold tự copy vào mỗi pipeline)
  _engine.py              ← lõi: bảng ENGINES, resolve_engine, verify_output, chống-hijack...
  run_task.py             ← mở TUI engine của task (bypass perms)
  mark_done.py            ← verify + tick progress
  orchestrate_commands.py ← chia ô Windows Terminal, mở bung TUI
  wait_done.py            ← chờ theo sự kiện (chạy nền) tới khi mọi task ✅/❌ rồi báo cáo
docs/
  01-architecture.md      ← kiến trúc + luồng dữ liệu
  02-cli-engines.md       ← bảng flag 3 CLI (kèm nguồn)
  03-hard-lessons.md      ← 5 bài học xương máu + nhật ký gỡ lỗi
  04-authoring-pipelines.md ← cách chia task & hỏi người dùng chọn engine
  05-templates.md         ← template spec sẵn để ĐIỀN (Claude không tự viết .py)
```

## Cài đặt (Claude Code & Freebuff)

Skill tuân theo chuẩn **Agent Skills** (`SKILL.md`), dùng trực tiếp được trên cả **Claude Code** lẫn **Freebuff**:

```bash
# Cài global cho cả Claude Code và Freebuff (Freebuff tự quét ~/.claude/skills/ và ~/.agents/skills/)
git clone https://github.com/Mixerod/auto-pipeline-orchestrator.git ~/.claude/skills/auto-pipeline-orchestrator

# Hoặc cài riêng vào thư mục skills của Freebuff / workspace:
git clone https://github.com/Mixerod/auto-pipeline-orchestrator.git ~/.agents/skills/auto-pipeline-orchestrator
```

- **Trong Freebuff:** gọi `/skill:auto-pipeline-orchestrator <yêu cầu của bạn>`
- **Trong Claude Code:** gọi `/auto-pipeline-orchestrator <yêu cầu của bạn>`

> **Lưu ý:** Freebuff dùng làm **agent điều phối** (phân tích task, chạy `scaffold.py`, mở bung TUI và theo dõi qua `wait_done.py`). Các ô worker chạy song song hiện hỗ trợ `claude`, `agy`, `codex` (do `freebuff` CLI chỉ chạy tương tác, không nhận prompt hay cờ YOLO qua dòng lệnh).

## Dùng nhanh

```bash
# 1. Điền spec (xem docs/05-templates.md), lưu vào <repo>/pipelines/<slug>.spec.json
# 2. Sinh pipeline:
python "auto-pipeline-orchestrator/scaffold.py" "<repo>/pipelines/<slug>.spec.json"
# 3. (tự kiểm) in lệnh wt, không spawn:
python "pipelines/<slug>/orchestrate_commands.py" --dry-run
# 4. Người dùng chạy:
python "pipelines/<slug>/run_task.py" 1            # thử 1 ô
python "pipelines/<slug>/orchestrate_commands.py"  # bung tất cả ô
```

## 5 bài học cốt lõi (đã mã hoá trong engine)

1. **Prompt dòng lệnh phải ĐÚNG 1 DÒNG** (dài/ngắn không quan trọng, `\n` làm vỡ `*.CMD`) →
   prompt chi tiết ghi ra file, dòng lệnh chỉ truyền câu *"đọc file … rồi tiến hành"*.
2. **Chống hijack** ngữ cảnh repo (`SKILL.md`/`CLAUDE.md`/`AGENTS.md`/`research-briefs`).
3. **Chống ✅ giả** — chỉ tick khi file output thật sự tồn tại & đủ lớn (engine-agnostic).
4. **UTF-8** cho console Windows (cp1252).
5. **Fire-and-forget** — không stream/poll log phiên con (an toàn + tiết kiệm token).

> Bản nâng cấp generic + đa-engine của ý tưởng `pipeline-orchestrator` (vốn chỉ gọi `claude`).
> Thiết kế cho Windows + Windows Terminal (`wt`).
