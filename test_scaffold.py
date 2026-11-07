#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_scaffold.py — Unit test cho scaffold.py và cơ chế đa-engine (claude / agy / codex).

Kiểm tra 4 yêu cầu chính:
1. spec có codex sinh ra đúng lệnh chạy (backup_prompts, build_launch_argv, TUI & bypass flag).
2. rules_file được chèn vào prompt (prompts/taskN.txt và backup_prompts.txt).
3. cảnh báo context_limit có báo khi vượt (ngưỡng 60%).
4. spec dùng engine lạ phải báo lỗi (ValueError / exit code != 0).
"""
import os
import sys
import json
import io
import tempfile
import unittest
import importlib.util
from contextlib import redirect_stdout, redirect_stderr

THIS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, THIS)

import scaffold as S


class TestScaffold(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.root = os.path.abspath(self.tmp_dir.name)

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_01_spec_codex_generates_correct_command(self):
        """1. spec có codex sinh ra đúng lệnh chạy: backup_prompts.txt và build_launch_argv."""
        spec = {
            "slug": "pipe-codex-test",
            "title": "Pipeline Codex Test",
            "repo_root": self.root,
            "out_dir": "pipelines",
            "default_engine": "codex",
            "tasks": [
                {
                    "id": "1",
                    "label": "Task Codex 1",
                    "engine": "codex",
                    "output": "out/task1.md",
                    "prompt_text": "Làm nhiệm vụ 1 bằng codex.",
                }
            ],
        }
        spec_path = os.path.join(self.root, "spec.json")
        with open(spec_path, "w", encoding="utf-8") as f:
            json.dump(spec, f)

        rc = S.scaffold(spec_path)
        self.assertEqual(rc, 0, "scaffold phải trả về mã 0 thành công")

        pipe_dir = os.path.join(self.root, "pipelines", "pipe-codex-test")
        self.assertTrue(os.path.isdir(pipe_dir))

        # Kiểm tra pipeline.json
        with open(os.path.join(pipe_dir, "pipeline.json"), "r", encoding="utf-8") as f:
            cfg = json.load(f)
        self.assertEqual(cfg["default_engine"], "codex")
        self.assertEqual(cfg["tasks"][0]["engine"], "codex")

        # Kiểm tra backup_prompts.txt có lệnh manual cho codex với bypass flag
        with open(os.path.join(pipe_dir, "backup_prompts.txt"), "r", encoding="utf-8") as f:
            backup_text = f.read()
        self.assertIn("codex exec", backup_text)
        self.assertIn("--yolo", backup_text)

        # Kiểm tra _engine.py được copy vào và resolve đúng argv cho codex
        engine_file = os.path.join(pipe_dir, "_engine.py")
        self.assertTrue(os.path.isfile(engine_file))

        # Tải module _engine từ pipe_dir
        spec_mod = importlib.util.spec_from_file_location("pipe_engine", engine_file)
        pipe_engine = importlib.util.module_from_spec(spec_mod)
        spec_mod.loader.exec_module(pipe_engine)

        self.assertIn("codex", pipe_engine.ENGINES)
        eng_name, eng_def = pipe_engine.resolve_engine(cfg, cfg["tasks"][0])
        self.assertEqual(eng_name, "codex")
        self.assertEqual(eng_def["exe"], "codex")
        self.assertIn("--yolo", eng_def["argv"])

        # Kiểm tra build_launch_argv
        launch_prompt = "Nhiem vu cua ban nam tron trong file run_cache/task1_wrapped.txt"
        argv = pipe_engine.build_launch_argv(eng_def, launch_prompt)
        self.assertTrue(argv[0].endswith("codex") or argv[0].endswith("codex.CMD") or argv[0] == "codex")
        self.assertIn(launch_prompt, argv)
        self.assertIn("--yolo", argv)

    def test_02_rules_file_inserted_into_prompt(self):
        """2. rules_file được chèn vào đầu prompt của mọi task và backup_prompts.txt."""
        rules_path = os.path.join(self.root, "my_rules.md")
        rules_text = "# GLOBAL RULES\n1. Tuân thủ định dạng markdown.\n2. Không bịa thông tin."
        with open(rules_path, "w", encoding="utf-8") as rf:
            rf.write(rules_text)

        spec = {
            "slug": "pipe-rules-test",
            "title": "Pipeline Rules Test",
            "repo_root": self.root,
            "out_dir": "pipelines",
            "default_engine": "claude",
            "rules_file": "my_rules.md",
            "tasks": [
                {
                    "id": "1",
                    "label": "Task 1 with rules",
                    "output": "out/t1.md",
                    "prompt_text": "Viết tài liệu phần 1.",
                },
                {
                    "id": "2",
                    "label": "Task 2 with rules",
                    "output": "out/t2.md",
                    "prompt_text": "Viết tài liệu phần 2.",
                },
            ],
        }
        spec_path = os.path.join(self.root, "spec.json")
        with open(spec_path, "w", encoding="utf-8") as f:
            json.dump(spec, f)

        rc = S.scaffold(spec_path)
        self.assertEqual(rc, 0)

        pipe_dir = os.path.join(self.root, "pipelines", "pipe-rules-test")

        # Kiểm tra prompts/task1.txt và prompts/task2.txt đều có rules_text ở đầu
        for tid, expected_tail in [("1", "Viết tài liệu phần 1."), ("2", "Viết tài liệu phần 2.")]:
            prompt_file = os.path.join(pipe_dir, "prompts", f"task{tid}.txt")
            with open(prompt_file, "r", encoding="utf-8") as pf:
                content = pf.read()
            self.assertTrue(
                content.startswith(rules_text),
                f"Task {tid} prompt phải bắt đầu bằng rules_file",
            )
            self.assertIn(expected_tail, content)

        # Kiểm tra backup_prompts.txt cũng chứa rules_text
        with open(os.path.join(pipe_dir, "backup_prompts.txt"), "r", encoding="utf-8") as bf:
            backup_content = bf.read()
        self.assertIn(rules_text, backup_content)

        # Kiểm tra pipeline.json có lưu rules_file
        with open(os.path.join(pipe_dir, "pipeline.json"), "r", encoding="utf-8") as jf:
            pipe_json = json.load(jf)
        self.assertEqual(pipe_json.get("rules_file"), "my_rules.md")

    def test_03_context_limit_warning_when_exceeded(self):
        """3. cảnh báo context_limit có báo khi prompt + files đọc vượt 60% giới hạn."""
        # Tạo file tài liệu cần đọc dài ~3000 ký tự (~750 tokens)
        big_ref_file = os.path.join(self.root, "ref_document.md")
        with open(big_ref_file, "w", encoding="utf-8") as bf:
            bf.write("Nội dung tài liệu tham khảo quan trọng.\n" * 80)

        # Giới hạn context_limit đặt nhỏ: 1000 tokens. 60% = 600 tokens.
        spec = {
            "slug": "pipe-ctx-test",
            "title": "Pipeline Context Limit Test",
            "repo_root": self.root,
            "out_dir": "pipelines",
            "default_engine": "codex",
            "context_limit": {
                "codex": 1000,
            },
            "tasks": [
                {
                    "id": "1",
                    "label": "Task Vuot Nguong",
                    "engine": "codex",
                    "output": "out/res.md",
                    "prompt_text": "Hãy đọc file ref_document.md để tổng hợp nội dung.",
                    "read_files": ["ref_document.md"],
                },
                {
                    "id": "2",
                    "label": "Task Nho An Toan",
                    "engine": "codex",
                    "output": "out/res2.md",
                    "prompt_text": "Nhiệm vụ siêu ngắn gọn.",
                },
            ],
        }
        spec_path = os.path.join(self.root, "spec.json")
        with open(spec_path, "w", encoding="utf-8") as f:
            json.dump(spec, f)

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = S.scaffold(spec_path)

        self.assertEqual(rc, 0)
        output_str = buf.getvalue()

        # Task 1 phải kích hoạt cảnh báo context_limit vượt 60%
        self.assertIn("CẢNH BÁO", output_str)
        self.assertIn("Task 1", output_str)
        self.assertIn("60%", output_str)

        # Task 2 (nhỏ) không được bị cảnh báo
        self.assertNotIn("Task 2", output_str)

    def test_04_unknown_engine_reports_error(self):
        """4. spec dùng engine lạ phải báo lỗi (ValueError / thông báo rõ ràng)."""
        # Trường hợp 1: default_engine lạ
        spec_bad_default = {
            "slug": "pipe-bad-eng-1",
            "repo_root": self.root,
            "default_engine": "gemini_unknown_cli",
            "tasks": [
                {"id": "1", "label": "T1", "output": "a.md", "prompt_text": "Do it"}
            ],
        }
        with self.assertRaises(ValueError) as ctx1:
            S.validate_spec(spec_bad_default)
        self.assertIn("default_engine 'gemini_unknown_cli' không hợp lệ", str(ctx1.exception))

        # Trường hợp 2: task có engine lạ
        spec_bad_task = {
            "slug": "pipe-bad-eng-2",
            "repo_root": self.root,
            "default_engine": "claude",
            "tasks": [
                {"id": "1", "label": "T1", "engine": "phantom_agent", "output": "a.md", "prompt_text": "Do it"}
            ],
        }
        with self.assertRaises(ValueError) as ctx2:
            S.validate_spec(spec_bad_task)
        self.assertIn("engine 'phantom_agent' không hợp lệ", str(ctx2.exception))

        # Trường hợp 3: chạy qua scaffold() cũng phải bắt lỗi
        with self.assertRaises(ValueError):
            S.scaffold(spec_bad_task)

        # Trường hợp 4: chạy qua main() CLI trả về mã lỗi 1 và in ra stderr
        spec_bad_file = os.path.join(self.root, "bad_spec.json")
        with open(spec_bad_file, "w", encoding="utf-8") as f:
            json.dump(spec_bad_task, f)

        orig_argv = sys.argv
        sys.argv = ["scaffold.py", spec_bad_file]
        err_buf = io.StringIO()
        try:
            with redirect_stderr(err_buf):
                exit_code = S.main()
            self.assertEqual(exit_code, 1)
            self.assertIn("phantom_agent", err_buf.getvalue())
        finally:
            sys.argv = orig_argv


class TestChainMode(unittest.TestCase):
    """Chế độ nối đợt: wait_done nhận ra trạng thái cuối, auto_close đổi /k thành /c."""

    def setUp(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "engine"))
        import wait_done
        import orchestrate_commands
        self.W, self.O = wait_done, orchestrate_commands

    def test_unfinished_lists_only_tasks_without_final_status(self):
        text = "| A | ✅ Hoàn thành | t | -- |" + chr(10) + "| B | ⏳ Chưa chạy | -- | -- |" + chr(10) + "| C | ❌ Lỗi (chưa tạo file) | t | -- |" + chr(10)
        self.assertEqual(self.W.unfinished(text, ["A", "B", "C", "D"]), ["B", "D"])
        self.assertEqual(self.W.unfinished(text, ["A", "C"]), [])

    def test_auto_close_uses_slash_c_and_default_keeps_slash_k(self):
        self.assertEqual(self.O.pane_cmd("1")[1], "/k")
        self.assertEqual(self.O.pane_cmd("1", True)[1], "/c")


if __name__ == "__main__":
    unittest.main()
