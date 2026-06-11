# 03 · Năm bài học xương máu + nhật ký gỡ lỗi

Chắt từ phiên gỡ lỗi thực tế của bản gốc (`pipeline-orchestrator`) + mở rộng cho đa-engine.
Tất cả đã mã hoá trong `engine/_engine.py`. **Đừng phá.**

## 3.1. Prompt bị "cụt" — chỉ còn dòng đầu  ⟶  LUẬT: prompt dòng-lệnh PHẢI 1 DÒNG
**Triệu chứng:** phiên con chỉ nhận dòng tiêu đề rồi hỏi "bạn muốn làm gì?".
**Nguyên nhân:** trên Windows nhiều CLI là `*.CMD` (batch wrapper). Truyền chuỗi **nhiều dòng**
làm tham số → bị **cắt ở `\n` đầu tiên**. Dấu `"` trong JSON cũng làm vỡ tham số.
**Luật rút ra:** prompt truyền qua **dòng lệnh** phải là **ĐÚNG 1 DÒNG** — **dài hay ngắn không
quan trọng, xuống dòng mới là thứ làm vỡ**.
**Cách trị (tối ưu):** viết prompt **chi tiết, nhiều dòng, ra FILE** (`run_cache/taskN_wrapped.txt`
qua `build_prompt`+`write_wrapped`), rồi chỉ truyền cho CLI **một câu 1-dòng** trỏ tới file đó —
kiểu *"đọc file ... ở thư mục ... rồi tiến hành"* (`launch_prompt_for`). Dùng forward-slash để né
backslash-escaping. Hàm `_one_line()` ép cứng **mọi** tham số argv về 1 dòng (gộp `\n`/`\r`/tab →
khoảng trắng) nên dù ai sửa flag cũng không lỡ xuống dòng. **Áp dụng cho cả 3 engine.**

## 3.2. Phiên con bị "hijack" bởi luật của dự án khác
**Triệu chứng:** agent đọc `SKILL.md`/`CLAUDE.md`/`AGENTS.md`/`research-briefs` của repo (luật
"recon trước, hỏi trước khi viết") rồi **đứng hình hỏi lại** thay vì làm.
**Nguyên nhân:** agent dò repo và tuân theo file luật của dự án khác.
**Cách trị:** preamble chống-hijack liệt kê `anti_hijack_files` và ra lệnh **bỏ qua hết, cấm
hỏi, làm ngay**. (Gemini/agy cũng đọc `AGENTS.md` → đã thêm vào danh sách mặc định.)

## 3.3. ✅ giả (false positive)
**Triệu chứng:** bảng tiến độ báo ✅ nhưng thư mục output **rỗng**.
**Nguyên nhân:** chỉ dựa vào exit-code; agent thoát mã 0 dù chỉ hỏi lại, không tạo file. Mỗi CLI
lại có quy ước exit-code khác nhau → càng không tin được khi trộn engine.
**Cách trị:** `verify_output` — chỉ ✅ khi **file tồn tại & ≥ `min_bytes`**. Kiểm tra **2 lớp**:
agent tự gọi `mark_done.py` (cũng verify), và `run_task.py` verify lại sau khi phiên đóng.
Verify dựa trên FILE nên **engine-agnostic**.

## 3.4. UnicodeEncodeError khi in tiếng Việt
**Nguyên nhân:** console Windows mặc định cp1252.
**Cách trị:** `reconf_utf8()` ép `stdout/stderr` UTF-8 ở đầu mỗi script.

## 3.5. Theo dõi phiên con = tốn token + dễ treo
**Triệu chứng (nếu làm sai):** trợ lý/script tail log N phiên → ngữ cảnh phình, tốn token, treo
chờ TUI.
**Cách trị:** **fire-and-forget**. `run_task.py`/`orchestrate_commands.py` không stream/parse log
phiên con (subprocess thừa kế stdio cho cửa sổ, người dùng tự nhìn). **Claude (trợ lý) tuyệt đối
không** đọc `run_cache/`, không poll `progress.md`, không spawn theo dõi sau khi bàn giao. Nguồn
trạng thái = file output + `progress.md` (do chính các ô tự cập nhật).

## 4. Chế độ YOLO & dialog bypass permissions
Mỗi ô mở agent ở chế độ bypass (claude/agy: `--dangerously-skip-permissions`; gemini: `--yolo`)
= auto-accept mọi thao tác. Lần đầu trong một thư mục, CLI hiện cảnh báo bypass — đây là **cổng
an toàn cố ý**, Accept **một lần / project folder**. Không nên (và harness cũng chặn) việc lập
trình để vô hiệu hoá cổng này.

## 5. Vì sao Claude (trợ lý) không tự bấm chạy
Bộ phân loại an toàn của Claude Code **chặn trợ lý tự spawn** một phiên agent chạy auto-accept
kèm preamble "bỏ qua luật" (mẫu "unsafe autonomous agent"). Vì vậy trợ lý chỉ **sinh script +
đưa lệnh**, còn **người dùng tự chạy** `run_task.py` / `orchestrate_commands.py`. Trợ lý CHỈ tự
chạy các bước không spawn agent: `scaffold.py`, và `orchestrate_commands.py --dry-run`.

## 6. Tự kiểm trước khi giao cho người dùng
- [ ] `python orchestrate_commands.py --dry-run` in ra lệnh `wt` hợp lệ.
- [ ] `pipeline.json` có đủ `repo_root` (tuyệt đối), `default_engine`, `anti_hijack_files`; mỗi
      task có `output` và (nếu cần) `engine` hợp lệ (`claude`/`agy`/`gemini`).
- [ ] Mỗi `prompts/taskN.txt` **tự chứa** ràng buộc (không dựa ngữ cảnh repo).
- [ ] `progress.md` liệt kê đúng N task ở trạng thái ⏳, có cột Engine.
- [ ] **Tên output theo §3.1 của SKILL.md:** doc có tên mô tả + duy nhất; skill nằm ở thư mục
      riêng theo chủ đề; KHÔNG có 2 `SKILL.md` trong cùng thư mục.
- [ ] Các CLI cần dùng đã có trong PATH (hoặc đã dặn người dùng cài).
