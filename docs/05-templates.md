# 05 · Template sẵn để ĐIỀN (đừng nghĩ lại từ đầu mỗi lần)

Mục tiêu: mỗi lần gọi skill, Claude **chỉ điền vào template** dưới đây — KHÔNG nghĩ lại cấu trúc,
KHÔNG tự tay viết file `.py`.

## 0. AI cần hiểu: bạn KHÔNG viết file `.py` bằng tay

4 file `.py` của pipeline (`_engine.py`, `run_task.py`, `mark_done.py`, `orchestrate_commands.py`)
là **template cố định**, được `scaffold.py` **tự copy** từ `auto-pipeline-orchestrator/engine/`.
⇒ **Việc duy nhất Claude phải làm là điền 1 file `spec.json`.** Đừng sửa, đừng viết lại `.py`.

```
spec.json  (BẠN ĐIỀN)  ──scaffold.py──►  pipelines/<slug>/  (TẤT CẢ .py tự sinh)
```

Cấu trúc `.py` sẽ được sinh ra (để bạn biết, KHÔNG phải gõ lại):
```
pipelines/<slug>/
  _engine.py               ← copy nguyên (bảng ENGINES + verify + chống-hijack)
  run_task.py              ← copy nguyên (mở engine của task, bypass perms)
  mark_done.py             ← copy nguyên (verify + tick progress)
  orchestrate_commands.py  ← copy nguyên (chia ô wt, fire-and-forget)
  pipeline.json            ← scaffold sinh từ spec.json
  prompts/taskN.txt        ← scaffold sinh từ tasks[].prompt_text
  progress.md              ← scaffold sinh (bảng ⏳ + cột Engine)
  backup_prompts.txt       ← scaffold sinh (lệnh chạy tay đúng engine)
  run_cache/               ← tự tạo lúc chạy (prompt wrapped)
```

## 1. TEMPLATE `spec.json` — copy & điền chỗ `<...>`

> Điền: `<slug>`, `<title>`, `<repo_root tuyệt đối>`, engine cho từng task (HỎI người dùng — xem
> `04-authoring-pipelines.md` §2), `<output>` (theo §3.1 SKILL.md), `<prompt_text>`. Xoá task thừa,
> thêm task nếu cần (2–6 task).

```json
{
  "slug": "<kebab-mo-ta-ngan>",
  "title": "<Tieu de pipeline>",
  "repo_root": "<C:/duong/dan/tuyet/doi/repo>",
  "out_dir": "pipelines",
  "default_engine": "<claude|agy|codex — engine mac dinh, do NGUOI DUNG chon>",
  "context_limit": {
    "codex": 254000,
    "agy": 1000000,
    "claude": 200000
  },
  "rules_file": "<path/to/rules.md — tuy chon: chen vao dau prompt moi task>",
  "anti_hijack_files": ["SKILL.md", "research-briefs", "CLAUDE.md", "AGENTS.md"],
  "min_bytes": 400,
  "tasks": [
    {
      "id": "1",
      "label": "<nhan ngan khong dau>",
      "engine": "<claude|agy|codex — NGUOI DUNG chon; bo field nay de dung default_engine>",
      "output": "<docs/<chu-de>/01-mo-ta.md>",
      "prompt_text": "<chi dan day du, tu chua — xem template muc 2>",
      "read_files": ["<docs/ref.md — tuy chon: danh sach file can doc de check context_limit>"]
    },
    {
      "id": "2",
      "label": "<nhan ngan khong dau>",
      "engine": "<...>",
      "output": "<docs/<chu-de>/02-mo-ta.md>",
      "prompt_text": "<...>"
    }
  ]
}
```

Tuỳ chọn — override flag / đổi headless cho engine (KHÔNG cần sửa `.py`):
```json
  "engines": {
    "codex":  { "exe": "codex",  "argv": ["exec", "{LAUNCH}", "--yolo"] },
    "agy":    { "exe": "agy",    "argv": ["-p", "{LAUNCH}", "--dangerously-skip-permissions"] }
  }
```

## 2. TEMPLATE `prompt_text` — khung 1 task (tự chứa)

> Mỗi `prompt_text` phải tự đứng một mình (phiên con KHÔNG thấy chat). Điền các `<...>`.

```
Mục tiêu: <mô tả việc cần làm, 1-2 câu>.
Bối cảnh/ràng buộc cứng: <phiên bản, chuẩn, phạm vi, "cấm bịa", "trích nguồn URL", v.v.>.
Định dạng output: <Markdown tiếng Việt / code / cấu trúc mục...>.
GHI KẾT QUẢ VÀO ĐÚNG FILE: <docs/<chu-de>/NN-mo-ta.md>  (đúng tên này, KHÔNG tự đổi).
Yêu cầu: làm ngay, không hỏi lại, không recon, không đọc file luật nào khác trong repo.
<Nếu tạo skill/doc con: ép tên thư mục/file theo §3.1 SKILL.md.>
```

(Preamble chống-hijack + footer tự chạy `mark_done.py` đã được `_engine.build_prompt()` tự bọc
quanh `prompt_text` — bạn KHÔNG cần viết lại phần đó.)

## 3. Checklist điền xong spec (trước khi scaffold)

- [ ] `slug` kebab, `title` rõ, `repo_root` là đường dẫn **tuyệt đối**.
- [ ] `default_engine` + `engine` từng task = **đúng lựa chọn người dùng đã chốt** (đã HỎI).
- [ ] Mỗi task có `output` đặt tên theo §3.1 (mô tả + duy nhất, không trùng `SKILL.md`).
- [ ] Mỗi `prompt_text` tự chứa, ép đường dẫn output.
- [ ] 2–6 task, tất cả **độc lập** (chạy song song được).

## 4. Lệnh sau khi điền xong (xem SKILL.md §3)

```
python "auto-pipeline-orchestrator/scaffold.py" "<repo>/pipelines/<slug>.spec.json"
# (tự kiểm) python "pipelines/<slug>/orchestrate_commands.py" --dry-run
# đưa người dùng chạy:
python "pipelines/<slug>/run_task.py" 1
python "pipelines/<slug>/orchestrate_commands.py"
```
