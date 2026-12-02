---
name: auto-pipeline-orchestrator
description: >
  Điều phối NHIỀU phiên agent CLI (Claude Code, Antigravity `agy`, OpenAI Codex CLI `codex`) chạy SONG SONG
  trên Windows Terminal — mỗi ô = 1 task độc lập, fire-and-forget, bypass permissions (YOLO),
  tự cập nhật tiến độ. Dùng cho BẤT KỲ chủ đề/nhiệm vụ nào (không khoá lĩnh vực): khi người
  dùng đưa MỘT yêu cầu lớn và muốn chia nhỏ thành nhiều task chạy đồng thời, hoặc giao nhiều
  việc cho nhiều engine khác nhau. Tương thích Claude Code, Freebuff (`/skill:auto-pipeline-orchestrator`),
  và các agent hỗ trợ Agent Skills (`SKILL.md`). Mỗi lần gọi: agent điều phối TỰ phân tích yêu cầu
  → lên kế hoạch chia task → HỎI người dùng giao engine nào cho từng task → sinh spec JSON → chạy
  scaffold.py để sinh thư mục pipeline (script .py + prompt + bảng tiến độ) → HỎI người dùng có
  muốn tự mở bung TUI Windows Terminal và theo dõi để báo cáo khi xong không. KHÔNG dùng
  subagent. Việc GIAO ENGINE cho session do NGƯỜI DÙNG quyết định (agent phải hỏi, không tự chọn).
  Mặc định không poll log/progress; chỉ khi người dùng đồng ý tự chạy & theo dõi thì chạy nền
  `wait_done.py` (chờ theo sự kiện, 0 token khi chờ) rồi báo cáo ngay khi các pipeline hoàn tất.
---

# Auto Pipeline Orchestrator (đa-engine, local, Windows Terminal)

Skill **sinh ra một pipeline** điều phối nhiều phiên agent CLI chạy song song trên các ô
Windows Terminal. Người dùng chỉ đưa **1 yêu cầu** → bạn (agent điều phối: Claude Code,
Freebuff, v.v.) **tự phân tích, lên kế hoạch**, chia thành N task và sinh bộ script chạy được,
**không bắt người dùng gõ prompt dài**. Riêng việc **giao engine nào** (`claude` / `agy` / `codex`)
cho mỗi task là **quyết định của người dùng** → bạn **HỎI** (gợi ý theo thế mạnh ở `docs/04`),
**không tự chọn**.

> Đây là bản nâng cấp generic + đa-engine của `pipeline-orchestrator/` (vốn chỉ gọi `claude`,
> chỉ cho Minecraft). Bản này **không khoá lĩnh vực** và **gọi được 3 CLI**.

> ⚠️ **Triết lý cố định (đừng phá):**
> - **Fire-and-forget:** sau khi sinh script + (nếu được yêu cầu) kích hoạt, **KHÔNG** theo dõi/
>   đọc log ô con. **Agent điều phối tuyệt đối không** tail log, không đọc `run_cache/`, không
>   poll `progress.md`, không spawn theo dõi — để **tiết kiệm token** và tránh treo. Người dùng
>   tự giám sát các cửa sổ (trừ khi người dùng bật theo dõi qua `wait_done.py`).
> - **KHÔNG subagent:** không dùng cơ chế subagent nội bộ (như Agent của Claude Code hay spawn agent của Freebuff). Song song = nhiều process CLI
>   thật (`claude` / `agy` / `codex`) trên các ô `wt`.
> - **Interactive YOLO:** mỗi ô mở TUI agent ở chế độ bypass permissions / approvals. Dialog cảnh báo là
>   cổng an toàn — người dùng Accept **1 lần / thư mục**.

## 0. Năm BÀI HỌC XƯƠNG MÁU (đã mã hoá trong engine — đừng phá)

1. **Prompt truyền qua DÒNG LỆNH phải là ĐÚNG 1 DÒNG (không xuống dòng).** Dài hay ngắn **không
   quan trọng** — chỉ cần **không có `\n`**. Trên Windows nhiều CLI là `*.CMD` (batch) → tham số
   **bị cắt ở ký tự xuống dòng đầu tiên**, dấu `"` trong JSON cũng làm vỡ. ⇒ Cách tối ưu (engine
   đã làm): viết prompt **chi tiết, nhiều dòng, ra 1 FILE** (`run_cache/taskN_wrapped.txt`), rồi
   chỉ truyền qua dòng lệnh **một câu 1-dòng** kiểu *"đọc file ... ở thư mục ... rồi tiến hành"*.
   `_one_line()` trong `_engine.py` ép cứng mọi tham số về 1 dòng để không bao giờ lỡ xuống dòng.
2. **Chống hijack ngữ cảnh repo.** Phiên con dò repo dễ vớ phải `SKILL.md`/`CLAUDE.md`/`AGENTS.md`
   của dự án khác (luật "recon trước / hỏi trước khi viết") → đứng hình hỏi lại. ⇒ Preamble ép bỏ
   qua các file đó (`anti_hijack_files`), cấm hỏi, làm ngay.
3. **Chống ✅ GIẢ.** Agent có thể thoát mã 0 **dù chỉ hỏi lại** (không tạo file). ⇒ Chỉ tick
   `✅ Hoàn thành` khi **file output thật sự tồn tại & ≥ `min_bytes`**. Verify 2 lần: agent tự gọi
   `mark_done.py`, và `run_task.py` verify lại sau khi phiên đóng. (Đúng cho mọi engine.)
4. **Console Windows cp1252.** Ép `stdout/stderr` UTF-8 nếu không sẽ `UnicodeEncodeError` khi in
   tiếng Việt/emoji.
5. **Fire-and-forget = không theo dõi.** Engine không stream log phiên con; agent điều phối không poll.
   Đây vừa là an toàn vừa là tiết kiệm token — **bắt buộc**.

## 1. Ba engine hỗ trợ (xem chi tiết `docs/02-cli-engines.md`)

| Engine | `exe` | Cách gọi interactive + bypass (mặc định trong engine) | Headless thay thế |
| --- | --- | --- | --- |
| **claude** | `claude` | `claude "<câu ngắn>" --dangerously-skip-permissions` | `claude -p "..." --dangerously-skip-permissions` |
| **agy** (Antigravity) | `agy` | `agy -i "<câu ngắn>" --dangerously-skip-permissions` (BẮT BUỘC `-i` — agy KHÔNG nhận prompt positional, thiếu `-i` sẽ mở TUI nhưng không chạy task) | `agy -p "..." --dangerously-skip-permissions` |
| **codex** (Codex CLI) | `codex` | `codex "<câu ngắn>" --yolo` (bỏ qua mọi hỏi duyệt & sandbox) | `codex exec "<câu ngắn>" --yolo` |

- Chọn engine: đặt `default_engine` ở spec (mặc định `claude`) và/hoặc `engine` cho từng task.
- Muốn đổi flag/headless: override trong `pipeline.json["engines"]` hoặc `spec["engines"]` —
  **không cần sửa code** (xem `_engine.py` bảng `ENGINES` + cơ chế merge).

## 2. Kiến trúc

```
auto-pipeline-orchestrator/   ← THƯ MỤC RIÊNG, tự chứa toàn bộ skill này (ở gốc repo)
  SKILL.md                ← bạn đang đọc
  scaffold.py             ← sinh 1 pipeline từ spec JSON
  pipeline.example.json   ← mẫu spec (đa-engine)
  docs/                   ← tài liệu (kiến trúc, bảng CLI, bài học, cách viết task)
  engine/                 ← 4 script GENERIC (copy vào mỗi pipeline)
    _engine.py            ← lõi: ENGINES, resolve_engine, build_prompt, verify_output...
    run_task.py           ← py run_task.py <id> : mở TUI engine YOLO cho 1 task
    mark_done.py          ← py mark_done.py <id> : verify + tick progress
    orchestrate_commands.py ← mở wt chia ô tất cả task (fire-and-forget)

<repo>/pipelines/<slug>/  ← MỖI pipeline sinh ra ở đây (self-contained)
  _engine.py run_task.py mark_done.py orchestrate_commands.py
  pipeline.json  prompts/taskN.txt  progress.md  backup_prompts.txt  run_cache/
```

## 3. QUY TRÌNH khi người dùng gọi skill kèm 1 yêu cầu

Khi người dùng nói đại loại *"/auto-pipeline-orchestrator làm X, chia ra chạy song song"*:

1. **Tự phân tích + lên kế hoạch.** Phân rã yêu cầu thành 2–6 task **độc lập** (không phụ thuộc
   nhau để chạy song song được), mỗi task có:
   - `id` (1,2,3...), `label` ngắn, `output` (đường dẫn file kết quả tương đối repo root) —
     **theo QUY TẮC ĐẶT TÊN ở §3.1**,
   - `prompt_text`: chỉ dẫn chi tiết, **tự chứa** (KHÔNG dựa vào ngữ cảnh repo). Nhúng mọi ràng
     buộc cứng ngay trong prompt. Nếu task TẠO RA skill/doc, prompt phải **ép tên file/thư mục
     theo §3.1**.
1b. **HỎI người dùng giao engine.** Sau khi đã chốt danh sách task, **trình bày bảng task và HỎI
   người dùng muốn dùng engine nào** (`claude` / `agy` / `codex`) cho từng task — đây là **quyết định
   của họ**, KHÔNG tự chọn. Hỏi trực tiếp trong chat hoặc dùng công cụ hỏi tương tác (nếu agent có). Có
   thể gợi ý theo thế mạnh (bảng ở `docs/04-authoring-pipelines.md` §2):
   - `claude`: việc lớn, đa-file, refactor, viết code theo repo
   - `agy`: reasoning đa-bước, tool-calling phức tạp, multi-file editing của Google stack
   - `codex`: việc nhỏ, rõ ràng, đọc ít file (nhanh, gọn, ngữ cảnh ~254k)
   nhưng để người dùng chốt. Ghi lựa chọn vào field `engine` của từng task (và/hoặc `default_engine`).
   Nếu người dùng bảo "tuỳ bạn" thì mới được tự chọn.
   *(Lưu ý: `freebuff` có thể chạy skill này với vai trò agent điều phối, nhưng không dùng làm worker
   engine trong `wt` vì `freebuff` CLI chỉ chạy tương tác và không nhận prompt/YOLO qua dòng lệnh.)*
2. **Viết file spec JSON** (xem `pipeline.example.json`) vào nơi tạm, ví dụ
   `<repo>/pipelines/<slug>.spec.json`. Đặt `repo_root` = đường dẫn tuyệt đối repo,
   `default_engine`, và `anti_hijack_files` (luôn gồm `SKILL.md`, `research-briefs`, `CLAUDE.md`,
   `AGENTS.md`, và file luật riêng nếu có).
3. **Chạy scaffold:** `python "auto-pipeline-orchestrator/scaffold.py" "<repo>/pipelines/<slug>.spec.json"`.
   Nó sinh ra `pipelines/<slug>/` đầy đủ và in sẵn lệnh chạy.
4. **HỎI người dùng có muốn tự chạy (mở bung TUI) & theo dõi để báo cáo không.**
   Sau khi `scaffold.py` chạy xong (có thể tự kiểm bằng `orchestrate_commands.py --dry-run`), **HỎI người dùng**:
   *"Pipeline đã sẵn sàng. Bạn có muốn mình tự chạy `orchestrate_commands.py` (mở bung các ô TUI trên Windows Terminal, không chạy ngầm) và theo dõi đến khi xong để báo cáo kết quả luôn không, hay để bạn tự bấm chạy?"*
   - **Nếu người dùng muốn tự chạy (fire-and-forget):** đưa lệnh chạy rồi **dừng**, KHÔNG theo dõi ô con:
     - Thử 1 ô trước: `python "pipelines/<slug>/run_task.py" 1`
     - Bung tất cả: `python "pipelines/<slug>/orchestrate_commands.py"`
   - **Nếu người dùng đồng ý ("OK" / bảo tự chạy & theo dõi):**
     1. **Mở bung TUI:** chạy `python "pipelines/<slug>/orchestrate_commands.py"` để mở Windows Terminal chia ô (TUYỆT ĐỐI KHÔNG chuyển agent con sang chạy ngầm/headless — mỗi ô phải mở bung TUI tương tác).
     2. **Chờ theo sự kiện (0 token khi chờ):** chạy NỀN (background command của agent) lệnh
        `python "pipelines/<slug>/wait_done.py"`. Không poll định kỳ, không đọc `run_cache/`.
        *(Nếu agent đang dùng không hỗ trợ chạy nền dài hạn, hãy báo người dùng khi các ô xong
        thì nhắn lại để agent kiểm tra `progress.md` và báo cáo.)*
     3. **Báo cáo ngay khi xong:** khi `wait_done.py` kết thúc và gọi bạn dậy (exit `0` = đủ ✅, `2` = có ❌, `3` = hết giờ), đọc kết quả `wait_done.py` / `progress.md` và **báo cáo đầy đủ ngay** cho người dùng (task nào ✅/❌, đường dẫn file output, lỗi nếu có). Nếu đang nối nhiều đợt, xử lý tiếp theo §5.

> Lưu ý: Bạn CÓ THỂ tự chạy `scaffold.py` và `orchestrate_commands.py --dry-run` bất cứ lúc nào.
> Chỉ tự chạy `orchestrate_commands.py` thật (mở bung TUI) + `wait_done.py` (chạy nền) **sau khi đã hỏi
> và được người dùng đồng ý**.

## 3.1. QUY TẮC ĐẶT TÊN OUTPUT (BẮT BUỘC — chống trùng `SKILL.md`)

> Vì sao: pipeline sinh ra nhiều skill/doc con. Nếu cái nào cũng tên `SKILL.md` hoặc tên chung
> chung thì **đụng nhau / ghi đè / khó gọi**. Mỗi `output` (và mỗi file/thư mục task tạo ra) phải
> có **TÊN RIÊNG, mô tả rõ nội dung**.

- **DOC** → tên file **mô tả + duy nhất**, có số thứ tự nếu nhiều: `docs/<chu-de>/NN-mo-ta.md`.
  **TUYỆT ĐỐI KHÔNG** đặt doc tên `SKILL.md` hay tên chung như `doc.md`, `output.md`, `index.md`.
- **SKILL** (file Claude nhận diện được) → đặt trong **THƯ MỤC RIÊNG tên theo chủ đề**:
  `skills/<chu-de-duy-nhat>/SKILL.md`. Claude **chỉ nhận diện skill qua file đúng tên `SKILL.md`
  + frontmatter** → giữ tên file `SKILL.md`, **uniqueness nằm ở TÊN THƯ MỤC**. **CẤM ghi 2
  `SKILL.md` vào cùng một thư mục**.
- **THƯ MỤC doc** → tên **rõ ràng theo chủ đề**, không đổ chung vào một `docs/` mơ hồ.
- Khi viết `prompt_text` cho task tạo skill/doc: **ép sẵn đường dẫn + tên** trong prompt.
- **Ngoại lệ duy nhất:** `auto-pipeline-orchestrator/SKILL.md` (chính skill này) giữ nguyên tên.

## 4. Lưu ý vận hành

- **Dialog bypass permissions:** Accept 1 lần / thư mục, sau đó không hỏi lại trong repo đó.
  (claude & agy dùng `--dangerously-skip-permissions`, codex dùng `--yolo`.)
- **Cài đặt CLI:** đảm bảo `claude` / `agy` / `codex` có trong PATH. `run_task.py` báo lỗi rõ
  nếu thiếu, và `backup_prompts.txt` in sẵn lệnh chạy tay đúng engine.
- **Layout ô:** `orchestrate_commands.py` chia ô xen kẽ V/H (cascade), hợp lệ với số task bất kỳ;
  tiêu đề ô có kèm tên engine. Chỉnh `build_wt_args()` nếu muốn lưới đẹp hơn.
- **Khi 1 ô báo ❌:** mở file output (nếu có) hoặc xem TUI; chạy lại `run_task.py <id>` hoặc dùng
  `backup_prompts.txt`.

Chi tiết: `docs/01-architecture.md` (kiến trúc + luồng), `docs/02-cli-engines.md` (bảng flag 3 CLI
+ nguồn), `docs/03-hard-lessons.md` (5 bài học + nhật ký gỡ lỗi), `docs/04-authoring-pipelines.md`
(cách chia task & **hỏi người dùng** chọn engine), `docs/05-templates.md` (**template spec sẵn để
ĐIỀN** — Claude không tự viết `.py`, chỉ điền spec JSON).

## 5. Chế độ nối đợt (opt-in, người dùng bật theo từng lần)

Mặc định vẫn là fire-and-forget: agent điều phối không theo dõi. Khi người dùng bật **nối đợt** ("tự chạy và theo dõi, xong thì chạy tiếp"):

- **Chờ theo sự kiện, không hỏi định kỳ.** Sau khi bung pipeline, agent chạy NỀN (background command) `py "<pipe>/wait_done.py"`. Lệnh tự đứng chờ tới khi mọi dòng `progress.md` có ✅ hoặc ❌, rồi thoát (0 = đủ ✅, 2 = có ❌, 3 = hết giờ, mặc định 240 phút) và gọi agent dậy một lần. Lúc chờ tốn 0 token; hỏi định kỳ thì mỗi lần hỏi là một lượt đọc lại cả hội thoại. Không dùng cron/timer định kỳ để hỏi.
- **Ô tự đóng:** spec có `"auto_close": true` thì ô chạy `cmd /c` thay `cmd /k`; nhật ký vẫn ở `run_cache/`.
- **Trước mỗi lần nối:** chạy cổng kiểm của dự án (ví dụ `phieu.py check`). Có lỗi, có ❌ hay hết giờ thì **dừng và báo người dùng**, không chạy tiếp.
- **Dừng ở chỗ người dùng phải nhìn** (chọn bản chuẩn, xem trong game, duyệt ảnh). Chỉ tự nối khi bước sau không cần người quyết.
- Phiên agent điều phối phải còn mở thì mới được gọi dậy. Chuỗi dài nên chạy trong phiên mới cho ngữ cảnh nhỏ.
- Pipeline sinh trước khi có `wait_done.py`: chép `engine/wait_done.py` vào thư mục pipeline (không chạy lại scaffold, vì scaffold ghi lại `progress.md`).
