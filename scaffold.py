#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scaffold.py — sinh 1 pipeline ĐA-ENGINE hoàn chỉnh từ file SPEC JSON.
Dùng: py scaffold.py <spec.json>

Tạo  <repo_root>/<out_dir>/<slug>/  gồm:
  _engine.py, run_task.py, mark_done.py, orchestrate_commands.py  (copy từ engine/)
  pipeline.json        (cấu hình task + default_engine + engines override + context_limit + rules_file)
  prompts/taskN.txt     (nội dung từng task, từ spec.tasks[].prompt_text, có chèn rules_file nếu có)
  progress.md           (bảng tiến độ ⏳, kèm cột Engine)
  backup_prompts.txt    (prompt đầy đủ + lệnh chạy tay theo đúng engine)

SPEC JSON (xem ../pipeline.example.json):
{
  "slug": "ten-pipeline",
  "title": "Tiêu đề",
  "repo_root": "C:/duong/dan/repo",      # tuỳ chọn; mặc định = gốc repo chứa skill
  "out_dir": "pipelines",                  # tuỳ chọn; nơi tạo <slug>/
  "default_engine": "claude",              # claude | agy | codex (mặc định claude)
  "engines": { ... },                       # tuỳ chọn: override/thêm flag cho engine
  "context_limit": {                       # tuỳ chọn: giới hạn context token theo engine
    "codex": 254000,
    "agy": 1000000,
    "claude": 200000
  },
  "rules_file": "path/to/rules.md",         # tuỳ chọn: chèn vào đầu prompt mọi task
  "anti_hijack_files": ["SKILL.md", "research-briefs", "CLAUDE.md", "AGENTS.md"],
  "min_bytes": 400,
  "tasks": [
    {"id":"1","label":"Nhãn ngắn","engine":"codex","output":"docs/abc/01.md",
     "prompt_text":"Nội dung task 1...", "read_files": ["docs/ref.md"]}
  ]
}
"""
import os
import sys
import json
import re
import shutil

THIS = os.path.dirname(os.path.abspath(__file__))
ENGINE_DIR = os.path.join(THIS, "engine")
ENGINE_FILES = ["_engine.py", "run_task.py", "mark_done.py", "orchestrate_commands.py", "wait_done.py"]
# Gốc repo mặc định: lên 1 cấp từ auto-pipeline-orchestrator/ (thư mục này nằm ở gốc repo)
DEFAULT_REPO_ROOT = os.path.abspath(os.path.join(THIS, ".."))

# Lệnh chạy tay tương ứng từng engine (để in vào backup_prompts.txt).
MANUAL_CMD = {
    "claude": 'claude -p "<dán nội dung dưới>" --dangerously-skip-permissions',
    "agy": 'agy -p "<dán nội dung dưới>" --dangerously-skip-permissions',
    "codex": 'codex exec "<dán nội dung dưới>" --yolo',
}

# Ngưỡng context limit mặc định theo engine (tokens)
DEFAULT_CONTEXT_LIMITS = {
    "codex": 254_000,
    "agy": 1_000_000,
    "claude": 200_000,
}

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass


def validate_spec(spec: dict) -> None:
    """Kiểm tra tính hợp lệ của engine trong spec."""
    valid_engines = set(MANUAL_CMD.keys()) | set((spec.get("engines") or {}).keys())
    default_engine = spec.get("default_engine", "claude")
    if default_engine not in valid_engines:
        raise ValueError(
            f"[scaffold] LỖI: default_engine '{default_engine}' không hợp lệ. "
            f"Các engine được hỗ trợ: {sorted(valid_engines)}"
        )
    for t in spec.get("tasks", []):
        eng = t.get("engine")
        if eng and eng not in valid_engines:
            raise ValueError(
                f"[scaffold] LỖI: task {t.get('id', '?')} dùng engine '{eng}' không hợp lệ. "
                f"Các engine được hỗ trợ: {sorted(valid_engines)}"
            )


def estimate_tokens(text: str) -> int:
    """Ước tính số token sơ bộ (~4 ký tự / token)."""
    return max(1, len(text) // 4)


def get_task_context_limit(spec: dict, task: dict, engine_name: str) -> int:
    """Xác định context_limit cho 1 task theo thứ tự ưu tiên."""
    if "context_limit" in task:
        try:
            return int(task["context_limit"])
        except (ValueError, TypeError):
            pass
    eng_cfg = (spec.get("engines") or {}).get(engine_name, {})
    if "context_limit" in eng_cfg:
        try:
            return int(eng_cfg["context_limit"])
        except (ValueError, TypeError):
            pass
    top_limit = spec.get("context_limit") or spec.get("context_limits")
    if isinstance(top_limit, dict):
        if engine_name in top_limit:
            try:
                return int(top_limit[engine_name])
            except (ValueError, TypeError):
                pass
    elif isinstance(top_limit, (int, float)):
        return int(top_limit)
    return DEFAULT_CONTEXT_LIMITS.get(engine_name, 200_000)


def get_task_read_files(task: dict, repo_root: str, spec_dir: str = None) -> list:
    """Thu thập danh sách file mà task cần đọc (từ field khai báo hoặc prompt)."""
    files = []
    for key in ("read_files", "files_to_read", "context_files", "files", "input_files"):
        val = task.get(key)
        if isinstance(val, list):
            for v in val:
                if isinstance(v, str) and v not in files:
                    files.append(v)
        elif isinstance(val, str) and val not in files:
            files.append(val)

    prompt_text = task.get("prompt_text", "")
    potential_paths = re.findall(r'[\w./\\-]+\.[a-zA-Z0-9]+', prompt_text)
    for p in potential_paths:
        if p not in files and not p.startswith("http://") and not p.startswith("https://"):
            candidates = [p, os.path.join(repo_root, p)]
            if spec_dir:
                candidates.append(os.path.join(spec_dir, p))
            if any(os.path.isfile(cp) for cp in candidates):
                files.append(p)
    return files


def load_rules_file(rules_file: str, repo_root: str, spec_dir: str = None) -> str:
    """Đọc nội dung rules_file nếu có."""
    candidates = [rules_file, os.path.join(repo_root, rules_file)]
    if spec_dir:
        candidates.append(os.path.join(spec_dir, rules_file))
    found = None
    for cp in candidates:
        if os.path.isfile(cp):
            found = cp
            break
    if not found:
        raise FileNotFoundError(f"[scaffold] LỖI: Không tìm thấy rules_file '{rules_file}'")
    with open(found, "r", encoding="utf-8") as f:
        return f.read().rstrip()


def scaffold(spec_input, spec_file_path: str = None) -> int:
    """Sinh pipeline từ spec dict hoặc file path."""
    if isinstance(spec_input, str):
        spec_file_path = os.path.abspath(spec_input)
        with open(spec_file_path, "r", encoding="utf-8") as f:
            spec = json.load(f)
    else:
        spec = spec_input

    spec_dir = os.path.dirname(spec_file_path) if spec_file_path else None

    # Validate engines
    validate_spec(spec)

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

    # 1b) rules_file (tuỳ chọn)
    rules_file = spec.get("rules_file")
    rules_content = ""
    if rules_file:
        rules_content = load_rules_file(rules_file, repo_root, spec_dir)

    # 2) prompts + pipeline.json tasks + context_limit warning
    cfg_tasks = []
    full_prompts_map = {}
    for t in spec["tasks"]:
        tid = str(t["id"])
        eng = t.get("engine") or default_engine
        prompt_rel = f"prompts/task{tid}.txt"
        base_prompt = t.get("prompt_text", "").rstrip()

        # Ghép rules_file vào đầu prompt nếu có
        if rules_content:
            full_prompt = f"{rules_content}\n\n{base_prompt}" if base_prompt else rules_content
        else:
            full_prompt = base_prompt

        full_prompts_map[tid] = full_prompt

        with open(os.path.join(pipe_dir, prompt_rel), "w", encoding="utf-8") as f:
            f.write(full_prompt + "\n")

        entry = {"id": tid, "label": t["label"], "prompt": prompt_rel, "output": t.get("output")}
        if t.get("engine"):
            entry["engine"] = t["engine"]
        if "min_bytes" in t:
            entry["min_bytes"] = t["min_bytes"]
        if "read_files" in t:
            entry["read_files"] = t["read_files"]
        cfg_tasks.append(entry)

        # Kiểm tra context_limit: prompt + files nó phải đọc
        task_files = get_task_read_files(t, repo_root, spec_dir)
        files_text_parts = []
        for rel_or_abs in task_files:
            cand = [rel_or_abs, os.path.join(repo_root, rel_or_abs)]
            if spec_dir:
                cand.append(os.path.join(spec_dir, rel_or_abs))
            read_path = next((cp for cp in cand if os.path.isfile(cp)), None)
            if read_path:
                try:
                    with open(read_path, "r", encoding="utf-8", errors="replace") as rf:
                        files_text_parts.append(rf.read())
                except Exception:
                    pass

        total_content = full_prompt + ("\n" + "\n".join(files_text_parts) if files_text_parts else "")
        est_tokens = estimate_tokens(total_content)
        task_limit = get_task_context_limit(spec, t, eng)
        threshold = int(task_limit * 0.60)
        if est_tokens > threshold:
            pct = (est_tokens / task_limit) * 100
            print(
                f"[scaffold] ⚠️ CẢNH BÁO: Task {tid} ('{t['label']}') ước tính ~{est_tokens:,} tokens "
                f"(prompt + files đọc), đạt {pct:.1f}% context_limit ({task_limit:,} tokens) của engine '{eng}' "
                f"(vượt ngưỡng 60%)!"
            )

    pipeline = {
        "title": spec.get("title", slug),
        "repo_root": repo_root,
        "default_engine": default_engine,
        "anti_hijack_files": spec.get(
            "anti_hijack_files", ["SKILL.md", "research-briefs", "CLAUDE.md", "AGENTS.md"]
        ),
        "min_bytes": spec.get("min_bytes", 400),
        "progress": "progress.md",
        "auto_close": bool(spec.get("auto_close", False)),
        "tasks": cfg_tasks,
    }
    if rules_file:
        pipeline["rules_file"] = rules_file
    if spec.get("context_limit"):
        pipeline["context_limit"] = spec["context_limit"]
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
        tid = str(t["id"])
        eng = t.get("engine") or default_engine
        manual = MANUAL_CMD.get(eng, MANUAL_CMD["claude"])
        prompt_body = full_prompts_map.get(tid, t.get("prompt_text", "").rstrip())
        blocks.append(
            f"=== PROMPT FOR TASK {t['id']} — {t['label']}  [engine: {eng}] ===\n"
            f"(chạy tay: {manual})\n"
            f"Ghi kết quả vào: {t.get('output')}\n\n"
            f"{prompt_body}\n"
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


def main() -> int:
    if len(sys.argv) < 2:
        print("Dùng: py scaffold.py <spec.json>")
        return 2
    try:
        return scaffold(sys.argv[1])
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 1
    except FileNotFoundError as e:
        print(str(e), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
