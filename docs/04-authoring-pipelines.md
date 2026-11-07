# 04 · Cách chia task & chọn engine (dành cho Claude khi gọi skill)

Hướng dẫn thực hành để Claude **tự phân tích yêu cầu → lên kế hoạch → viết spec** cho một
pipeline đa-engine generic (bất kỳ lĩnh vực nào).

## 1. Nguyên tắc chia task

1. **Độc lập để chạy song song.** Mỗi task phải tự hoàn thành mà KHÔNG cần output của task khác.
   Nếu có phụ thuộc tuần tự → gộp vào 1 task, hoặc tách thành nhiều pipeline chạy theo đợt.
2. **2–6 task.** Ít quá thì không cần pipeline; nhiều quá thì khó giám sát + tốn tài nguyên máy.
3. **Mỗi task = 1 file output rõ ràng.** Đặt tên theo §3.1 của `SKILL.md` (mô tả + duy nhất).
4. **`prompt_text` tự chứa.** Nhúng MỌI ràng buộc cứng (phiên bản, định dạng, ngôn ngữ, "cấm
   bịa", "trích nguồn", đường dẫn output) ngay trong prompt — phiên con KHÔNG thấy ngữ cảnh chat.

## 2. Chọn engine — DO NGƯỜI DÙNG QUYẾT ĐỊNH (Claude phải HỎI)

> ⚠️ **Quy tắc cứng:** việc giao engine nào cho task/session nào là **quyết định của người dùng**.
> Claude **KHÔNG tự chọn** — sau khi chốt danh sách task, **trình bày bảng task và HỎI** người dùng
> (qua AskUserQuestion hoặc liệt kê rõ) muốn dùng `claude` / `agy` / `codex` cho từng task. Chỉ khi
> người dùng nói "tuỳ Claude" thì mới được tự quyết.

Bảng dưới chỉ là **gợi ý theo thế mạnh** để giúp người dùng cân nhắc — KHÔNG phải luật:

| Loại việc | Gợi ý | Lý do |
| --- | --- | --- |
| Mặc định / đa-file / refactor / viết code theo repo | `claude` | ổn định, bám đường dẫn output tốt, context 200k |
| Agentic coding đa-bước, multi-file editing của Google stack | `agy` | reasoning đa-bước, tool-calling, context 1M |
| Việc nhỏ, rõ ràng, đọc ít file, làm nhanh | `codex` | nhanh, gọn, tự chủ tốt trong phạm vi hẹp, context ~254k |

- Có thể **trộn engine** trong 1 pipeline (mỗi task 1 engine) để tận dụng quota/thế mạnh từng CLI.
- Người dùng chọn → ghi vào field `engine` của từng task (và/hoặc `default_engine`).
- Chỉ dùng engine người dùng đã cài (kiểm tra PATH, hoặc dặn cài trước).

Mẫu câu hỏi engine (gợi ý):
> "Tôi chia thành N task như bảng trên. Bạn muốn giao engine nào cho từng task?
>  (1) tất cả `claude`, (2) tất cả `agy`, (3) tất cả `codex`, hay (4) tự chỉ định từng task?"

## 3. Khung spec JSON

```json
{
  "slug": "kebab-mo-ta-ngan",
  "title": "Tiêu đề pipeline",
  "repo_root": "C:/duong/dan/tuyet/doi/repo",
  "out_dir": "pipelines",
  "default_engine": "claude",
  "context_limit": {
    "codex": 254000,
    "agy": 1000000,
    "claude": 200000
  },
  "rules_file": "path/to/rules.md",
  "anti_hijack_files": ["SKILL.md", "research-briefs", "CLAUDE.md", "AGENTS.md"],
  "min_bytes": 400,
  "tasks": [
    {
      "id": "1",
      "label": "Nhan ngan khong dau",
      "engine": "codex",
      "output": "docs/<chu-de>/01-mo-ta.md",
      "prompt_text": "Chỉ dẫn đầy đủ, tự chứa, ép đường dẫn output ở trên. Ràng buộc: ... Ngôn ngữ: tiếng Việt. Cấm hỏi lại.",
      "read_files": ["docs/tham-khao.md"]
    }
  ]
}
```

Mẹo: `label` nên **không dấu** (dùng để khớp dòng `progress.md` + đặt tiêu đề ô `wt`).

## 4. Viết `prompt_text` tốt (checklist)

- [ ] Nêu rõ **mục tiêu** + **định dạng output** (Markdown? code? cấu trúc mục?).
- [ ] **Ràng buộc cứng**: phiên bản, chuẩn, "cấm bịa", "trích nguồn URL", ngôn ngữ.
- [ ] **Ép đường dẫn + tên file output** (đúng cái khai ở `output`).
- [ ] "Không hỏi lại, không recon, làm ngay" (preamble đã có nhưng nhắc lại trong việc khó).
- [ ] Nếu tạo skill/doc con: ép tên thư mục/file theo §3.1.

## 5. Quy trình thực thi (tóm tắt, xem SKILL.md §3)

```
1. Phân tích yêu cầu → chia 2–6 task độc lập, chọn engine cho mỗi task.
2. Viết <repo>/pipelines/<slug>.spec.json.
3. python "auto-pipeline-orchestrator/scaffold.py" "<repo>/pipelines/<slug>.spec.json"
4. (tuỳ chọn tự kiểm) python "pipelines/<slug>/orchestrate_commands.py" --dry-run
5. Đưa người dùng lệnh chạy:
     python "pipelines/<slug>/run_task.py" 1            (thử 1 ô)
     python "pipelines/<slug>/orchestrate_commands.py"  (bung tất cả)
6. DỪNG. Không theo dõi ô con.
```

## 6. Ví dụ nhanh (3 lĩnh vực khác nhau)

- **Nghiên cứu sản phẩm:** task1 khảo sát đối thủ (`agy`), task2 phân tích pricing (`agy`),
  task3 đề xuất tính năng (`claude`) → 3 file `research/0N-*.md`.
- **Khởi tạo codebase:** task1 sinh schema DB (`claude`), task2 sinh API spec (`agy`), task3 viết
  README + hướng dẫn chạy (`claude`).
- **Viết tài liệu kỹ thuật:** mỗi chương 1 task, trộn engine theo tải, output `docs/<chu-de>/NN-*.md`.

Xem mẫu đầy đủ: `../pipeline.example.json`.
