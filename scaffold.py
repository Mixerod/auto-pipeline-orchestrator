#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scaffold.py — sinh 1 pipeline ĐA-ENGINE hoàn chỉnh từ file SPEC JSON.
Dùng: py scaffold.py <spec.json>

Tạo  <repo_root>/<out_dir>/<slug>/  gồm:
  _engine.py, run_task.py, mark_done.py, orchestrate_commands.py  (copy từ engine/)
  pipeline.json        (cấu hình task + default_engine + engines override)
  prompts/taskN.txt     (nội dung từng task, từ spec.tasks[].prompt_text)
  progress.md           (bảng tiến độ ⏳, kèm cột Engine)
  backup_prompts.txt    (prompt đầy đủ + lệnh chạy tay theo đúng engine)

SPEC JSON (xem ../pipeline.example.json):
{
  "slug": "ten-pipeline",
  "title": "Tiêu đề",
  "repo_root": "C:/duong/dan/repo",      # tuỳ chọn; mặc định = gốc repo chứa skill
  "out_dir": "pipelines",                  # tuỳ chọn; nơi tạo <slug>/
  "default_engine": "claude",              # claude | agy | gemini (mặc định claude)
  "engines": { ... },                       # tuỳ chọn: override/thêm flag cho engine
  "anti_hijack_files": ["SKILL.md", "research-briefs", "CLAUDE.md", "AGENTS.md"],
  "min_bytes": 400,
  "tasks": [
    {"id":"1","label":"Nhãn ngắn","engine":"gemini","output":"docs/abc/01.md",
     "prompt_text":"Nội dung task 1..."}
  ]
}
"""
import os
import sys
import json
import shutil

THIS = os.path.dirname(os.path.abspath(__file__))
ENGINE_DIR = os.path.join(THIS, "engine")
ENGINE_FILES = ["_engine.py", "run_task.py", "mark_done.py", "orchestrate_commands.py"]
# Gốc repo mặc định: lên 1 cấp từ auto-pipeline-orchestrator/ (thư mục này nằm ở gốc repo)
DEFAULT_REPO_ROOT = os.path.abspath(os.path.join(THIS, ".."))

# Lệnh chạy tay tương ứng từng engine (để in vào backup_prompts.txt).
MANUAL_CMD = {
    "claude": 'claude -p "<dán nội dung dưới>" --dangerously-skip-permissions',
    "agy": 'agy -p "<dán nội dung dưới>" --dangerously-skip-permissions',
    "gemini": 'gemini -p "<dán nội dung dưới>" --yolo',
}

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass


def main() -> int:
    if len(sys.argv) < 2:
        print("Dùng: py scaffold.py <spec.json>")
        return 2
    with open(sys.argv[1], "r", encoding="utf-8") as f:
        spec = json.load(f)

    slug = spec["slug"]
    repo_root = os.path.abspath(spec.get("repo_root", DEFAULT_REPO_ROOT))
    out_dir = spec.get("out_dir", "pipelines")
    default_engine = spec.get("default_engine", "claude")
    pipe_dir = os.path.join(repo_root, out_dir, slug)
    prompts_dir = os.path.join(pipe_dir, "prompts")
    os.makedirs(prompts_dir, exist_ok=True)

    # 1) copy engine
    for fn in ENGINE_FILES:
        shutil.copy2(os.path.join(ENGINE_DIR, fn), os.path.join(pipe_dir, fn))

    # 2) prompts + pipeline.json tasks
    cfg_tasks = []
    for t in spec["tasks"]:
        tid = str(t["id"])
        prompt_rel = f"prompts/task{tid}.txt"
        with open(os.path.join(pipe_dir, prompt_rel), "w", encoding="utf-8") as f:
            f.write(t.get("prompt_text", "").rstrip() + "\n")
        entry = {"id": tid, "label": t["label"], "prompt": prompt_rel, "output": t.get("output")}
        if t.get("engine"):
            entry["engine"] = t["engine"]
        if "min_bytes" in t:
            entry["min_bytes"] = t["min_bytes"]
        cfg_tasks.append(entry)

    pipeline = {
        "title": spec.get("title", slug),
        "repo_root": repo_root,
        "default_engine": default_engine,
        "anti_hijack_files": spec.get(
            "anti_hijack_files", ["SKILL.md", "research-briefs", "CLAUDE.md", "AGENTS.md"]
        ),
        "min_bytes": spec.get("min_bytes", 400),
        "progress": "progress.md",
        "tasks": cfg_tasks,
    }
    if spec.get("engines"):
        pipeline["engines"] = spec["engines"]
    with open(os.path.join(pipe_dir, "pipeline.json"), "w", encoding="utf-8") as f:
        json.dump(pipeline, f, ensure_ascii=False, indent=2)

    # 3) progress.md (kèm cột Engine)
    def eng_of(t):
        return t.get("engine") or default_engine

    rows = "\n".join(
        f"| {t['label']} | {eng_of(t)} | ⏳ Đang chạy | -- |" for t in cfg_tasks
    )
    progress = (
        f"# {pipeline['title']} — Tiến độ\n\n"
        "> Các ô tự cập nhật khi xong (qua run_task.py / mark_done.py). Người giám sát: BẠN.\n"
        "> Claude (trợ lý) KHÔNG theo dõi các ô này — fire-and-forget, tiết kiệm token.\n\n"
        "| Task | Engine | Trạng thái | Hoàn thành |\n| --- | --- | --- | --- |\n" + rows + "\n\n"
        "### Output kỳ vọng\n"
        + "\n".join(f"- {t['label']} ({eng_of(t)}) → `{t['output']}`" for t in cfg_tasks)
        + "\n"
    )
    with open(os.path.join(pipe_dir, "progress.md"), "w", encoding="utf-8") as f:
        f.write(progress)

    # 4) backup_prompts.txt (lệnh chạy tay theo đúng engine của từng task)
    blocks = []
    for t in spec["tasks"]:
        eng = t.get("engine") or default_engine
        manual = MANUAL_CMD.get(eng, MANUAL_CMD["claude"])
        blocks.append(
            f"=== PROMPT FOR TASK {t['id']} — {t['label']}  [engine: {eng}] ===\n"
            f"(chạy tay: {manual})\n"
            f"Ghi kết quả vào: {t.get('output')}\n\n"
            f"{t.get('prompt_text', '').rstrip()}\n"
        )
    backup = (
        "#" * 70 + f"\n# BACKUP PROMPTS — {pipeline['title']}\n"
        "# Chạy tay khi script lỗi: mở terminal tại repo root, mỗi task 1 cửa sổ.\n"
        + "#" * 70 + "\n\n\n" + "\n\n".join(blocks)
    )
    with open(os.path.join(pipe_dir, "backup_prompts.txt"), "w", encoding="utf-8") as f:
        f.write(backup)

    print(f"[scaffold] ✅ Đã tạo pipeline: {pipe_dir}")
    print(f"[scaffold] {len(cfg_tasks)} task. default_engine={default_engine}. Chạy thử 1 ô:")
    print(f'    python "{os.path.join(pipe_dir, "run_task.py")}" {cfg_tasks[0]["id"]}')
    print(f"[scaffold] Bung tất cả ô:")
    print(f'    python "{os.path.join(pipe_dir, "orchestrate_commands.py")}"')
    return 0


if __name__ == "__main__":
    sys.exit(main())
