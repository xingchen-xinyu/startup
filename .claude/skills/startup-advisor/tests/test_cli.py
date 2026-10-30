import json
import tempfile
import unittest
from pathlib import Path

from helpers import advisor, init_workspace, run_cli, write


class InitTests(unittest.TestCase):
    def test_init_creates_workspace_and_templates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            code, out, err = run_cli(root, "init")
            self.assertEqual(code, 0, out + err)
            ventures = root / "ventures"
            for rel in (
                "portfolio.md",
                "me/profile.md",
                "me/self.md",
                "me/writing-style.md",
            ):
                self.assertTrue((ventures / rel).is_file(), rel)
            self.assertIn("已创建：ventures/portfolio.md", out)

    def test_init_is_idempotent_and_preserves_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(run_cli(root, "init")[0], 0)
            profile = root / "ventures/me/profile.md"
            profile.write_text(
                profile.read_text(encoding="utf-8") + "\n- 称呼：星辰\n",
                encoding="utf-8",
                newline="\n",
            )
            code, out, err = run_cli(root, "init")
            self.assertEqual(code, 0, out + err)
            self.assertIn("称呼：星辰", profile.read_text(encoding="utf-8"))
            self.assertIn("已跳过：ventures/me/profile.md", out)

    def test_init_migrates_legacy_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            legacy = root / "ventures/profile.md"
            write(legacy, "---\nupdated: 2026-10-20\n---\n\n## 基本信息\n- 称呼：星辰\n")
            code, out, err = run_cli(root, "init")
            self.assertEqual(code, 0, out + err)
            new_profile = root / "ventures/me/profile.md"
            self.assertTrue(new_profile.is_file())
            self.assertIn("称呼：星辰", new_profile.read_text(encoding="utf-8"))
            self.assertTrue(legacy.is_file())
            self.assertIn("已迁移：", out)


class ProfileBomTests(unittest.TestCase):
    def test_bom_profile_parses_frontmatter_and_is_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "profile.md"
            path.write_text(
                "---\nupdated: 2026-10-26\n---\n\n## 基本信息\n- 称呼：\n",
                encoding="utf-8-sig",
                newline="\n",
            )
            text = advisor.read_text(path)
            self.assertIsNotNone(text)
            self.assertFalse(text.startswith(chr(0xFEFF)))
            meta, _, _ = advisor.parse_frontmatter(text)
            self.assertEqual(meta.get("updated"), "2026-10-26")
            self.assertEqual(advisor.profile_state(path), "empty")


class WorkspaceProfileStateTests(unittest.TestCase):
    def test_fresh_workspace_writing_style_is_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = init_workspace(root)
            writing_style = ventures / "me/writing-style.md"
            self.assertEqual(advisor.profile_state(writing_style), "empty")
            code, out, err = run_cli(root, "context", "--json")
            self.assertEqual(code, 0, out + err)
            data = json.loads(out)
            self.assertEqual(data["me"]["writing_style"], "empty")


def make_plan(name="AI 知识库", stage="validating"):
    return (
        "---\n"
        f"name: {name}\n"
        f"stage: {stage}\n"
        "one_liner: 帮小团队做内部知识库\n"
        "created: 2026-10-20\n"
        "updated: 2026-10-26\n"
        "next_action: 访谈 3 家团队\n"
        "---\n\n"
        f"# 方向：{name}\n"
    )


def synced_workspace(root: Path) -> Path:
    ventures = init_workspace(root)
    write(
        ventures / "portfolio.md",
        "---\nmain: ai-kb\nincubating:\narchived:\nupdated: 2026-10-27\n---\n",
    )
    write(
        ventures / "ai-kb/PLAN.md",
        "---\nname: AI 知识库\nstage: validating\n"
        "one_liner: 帮小团队做内部知识库\n"
        "created: 2026-10-20\nupdated: 2026-10-27\n"
        "next_action: 确认主产品容器\n---\n",
    )
    write(
        ventures / "ai-kb/notes/2026-10-27-容器.md",
        "---\ntitle: 容器\ndate: 2026-10-27\ndirection: ai-kb\n"
        "mode: coach\nstatus: open\nnext_step: 确认主产品容器\n---\n\n"
        "## 未决问题\n- 容器选哪个？\n",
    )
    return ventures


def write_decisions(direction: Path, *entries: str) -> None:
    write(direction / "decisions.md", "\n\n".join(entries) + "\n")


def decision_entry(
    date: str,
    title: str,
    status: str | None = None,
    supersedes: str | None = None,
    plan: str | None = None,
) -> str:
    lines = [f"## {date} · {title}"]
    if status is not None:
        lines.append(f"- 状态：{status}")
    if supersedes is not None:
        lines.append(f"- 取代：{supersedes}")
    if plan is not None:
        lines.append(f"- PLAN：{plan}")
    lines.append("- 决定：测试决议。")
    return "\n".join(lines)


def write_supersede_decisions(direction: Path) -> None:
    write_decisions(
        direction,
        decision_entry(
            "2026-10-26",
            "8 周为主产品",
            status="已被取代（2026-10-27 · 主产品改为花园长周期）",
        ),
        decision_entry(
            "2026-10-27",
            "主产品改为花园长周期",
            status="有效",
            supersedes="2026-10-26 · 8 周为主产品",
            plan="已更新（2026-10-27）",
        ),
    )


class ContextTests(unittest.TestCase):
    def test_context_on_empty_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            code, out, err = run_cli(root, "context")
            self.assertEqual(code, 0, out + err)
            self.assertIn("主攻：未设置", out)
            self.assertIn("最近未结束：无", out)
            self.assertIn("警告：", out)

    def test_context_json_populated(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = init_workspace(root)
            write(ventures / "ai-kb/PLAN.md", make_plan())
            write(ventures / "pet-social/PLAN.md", make_plan("宠物社交", "idea"))
            write(
                ventures / "portfolio.md",
                "---\nmain: ai-kb\nincubating: pet-social\narchived:\n"
                "updated: 2026-10-26\n---\n\n# 创业组合\n",
            )
            write(
                ventures / "ai-kb/notes/2026-10-26-定价.md",
                "---\ntitle: 定价\ndate: 2026-10-26\ndirection: ai-kb\n"
                "mode: coach\nstatus: open\nnext_step: 访谈 3 家\n---\n\n"
                "# 讨论：定价\n\n## 未决问题\n- 企业版定价锚点是多少？\n- 谁做付费决策？\n",
            )
            write(ventures / "ai-kb/TODO.md", "- [ ] 访谈 3 家\n- [ ] 整理竞品\n")
            write(
                ventures / "me/self.md",
                "---\nupdated: 2026-10-26\n---\n\n# 星辰画像\n\n"
                "## 性格与决策风格\n- 偏好小步验证\n",
            )
            code, out, err = run_cli(root, "context", "--json")
            self.assertEqual(code, 0, out + err)
            data = json.loads(out)
            self.assertEqual(data["main"]["slug"], "ai-kb")
            self.assertEqual(data["main"]["name"], "AI 知识库")
            self.assertEqual(data["main"]["stage"], "validating")
            self.assertEqual(
                data["latest_open_note"]["path"],
                "ventures/ai-kb/notes/2026-10-26-定价.md",
            )
            self.assertEqual(
                data["open_questions"],
                ["企业版定价锚点是多少？", "谁做付费决策？"],
            )
            self.assertEqual(data["todos"], ["访谈 3 家", "整理竞品"])
            self.assertEqual(data["me"]["self"], "filled")
            self.assertEqual(data["me"]["profile"], "empty")
            self.assertEqual(len(data["incubating"]), 1)
            self.assertEqual(data["incubating"][0]["name"], "宠物社交")

    def test_context_ignores_closed_notes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = init_workspace(root)
            write(ventures / "ai-kb/PLAN.md", make_plan())
            write(
                ventures / "portfolio.md",
                "---\nmain: ai-kb\nincubating:\narchived:\nupdated: 2026-10-26\n---\n",
            )
            write(
                ventures / "ai-kb/notes/2026-10-25-旧.md",
                "---\ntitle: 旧\ndate: 2026-10-25\ndirection: ai-kb\n"
                "mode: coach\nstatus: open\nnext_step: 继续\n---\n\n"
                "## 未决问题\n- 旧问题\n",
            )
            write(
                ventures / "ai-kb/notes/2026-10-26-新.md",
                "---\ntitle: 新\ndate: 2026-10-26\ndirection: ai-kb\n"
                "mode: coach\nstatus: closed\nnext_step:\n---\n\n"
                "## 未决问题\n- 新问题\n",
            )
            code, out, err = run_cli(root, "context", "--json")
            self.assertEqual(code, 0, out + err)
            data = json.loads(out)
            self.assertEqual(data["latest_open_note"]["title"], "旧")
            self.assertEqual(data["open_questions"], ["旧问题"])

    def test_context_human_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = init_workspace(root)
            write(ventures / "ai-kb/PLAN.md", make_plan())
            write(
                ventures / "portfolio.md",
                "---\nmain: ai-kb\nincubating:\narchived:\nupdated: 2026-10-26\n---\n",
            )
            code, out, err = run_cli(root, "context")
            self.assertEqual(code, 0, out + err)
            self.assertIn("主攻：AI 知识库（validating）", out)
            self.assertIn("下一步：访谈 3 家团队", out)

    def test_context_empty_plan_name_falls_back_to_slug(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = init_workspace(root)
            write(ventures / "ai-kb/PLAN.md", make_plan(name=""))
            write(ventures / "pet-social/PLAN.md", make_plan("", "idea"))
            write(
                ventures / "portfolio.md",
                "---\nmain: ai-kb\nincubating: pet-social\narchived:\n"
                "updated: 2026-10-26\n---\n",
            )
            code, out, err = run_cli(root, "context", "--json")
            self.assertEqual(code, 0, out + err)
            data = json.loads(out)
            self.assertEqual(data["main"]["name"], "ai-kb")
            self.assertEqual(data["incubating"][0]["name"], "pet-social")


class ContextSyncTests(unittest.TestCase):
    def test_context_reports_sync_and_active_decisions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = synced_workspace(root)
            write_supersede_decisions(ventures / "ai-kb")
            code, out, err = run_cli(root, "context", "--json")
            self.assertEqual(code, 0, out + err)
            data = json.loads(out)
            self.assertEqual(data["sync"]["plan_updated"], "2026-10-27")
            self.assertEqual(data["sync"]["latest_note_date"], "2026-10-27")
            self.assertEqual(data["sync"]["drift"], [])
            self.assertEqual(data["sync"]["hints"], [])
            self.assertFalse(data["sync"]["pending"])
            self.assertEqual(
                data["active_decisions"],
                [{"date": "2026-10-27", "title": "主产品改为花园长周期"}],
            )

    def test_context_detects_plan_note_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = synced_workspace(root)
            write(
                ventures / "ai-kb/notes/2026-10-28-换方向.md",
                "---\ntitle: 换方向\ndate: 2026-10-28\ndirection: ai-kb\n"
                "mode: coach\nstatus: open\nnext_step: 先验证用户需求\n---\n",
            )
            code, out, err = run_cli(root, "context", "--json")
            self.assertEqual(code, 0, out + err)
            data = json.loads(out)
            drift = "\n".join(data["sync"]["drift"])
            hints = "\n".join(data["sync"]["hints"])
            self.assertIn("PLAN.updated 早于最新纪要日期", drift)
            self.assertIn("PLAN.next_action 与最新纪要 next_step 不一致", hints)

    def test_context_reports_next_action_hint(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = synced_workspace(root)
            write(
                ventures / "ai-kb/notes/2026-10-27-容器.md",
                "---\ntitle: 容器\ndate: 2026-10-27\ndirection: ai-kb\n"
                "mode: coach\nstatus: open\nnext_step: 先验证用户需求\n---\n",
            )
            code, out, err = run_cli(root, "context", "--json")
            self.assertEqual(code, 0, out + err)
            data = json.loads(out)
            self.assertEqual(data["sync"]["drift"], [])
            self.assertIn(
                "PLAN.next_action 与最新纪要 next_step 不一致",
                "\n".join(data["sync"]["hints"]),
            )

    def test_context_marks_pending_proposal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = synced_workspace(root)
            write(
                ventures / "ai-kb/notes/2026-10-28-提案.md",
                "---\ntitle: 提案\ndate: 2026-10-28\ndirection: ai-kb\n"
                "mode: coach\nstatus: open\nnext_step: 先验证用户需求\n---\n\n"
                "## 回写\n\n- PLAN.md：待确认（提案未拍板）\n",
            )
            code, out, err = run_cli(root, "context", "--json")
            self.assertEqual(code, 0, out + err)
            data = json.loads(out)
            self.assertTrue(data["sync"]["pending"])
            self.assertTrue(data["sync"]["drift"])

    def test_context_human_output_shows_drift_and_decisions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = synced_workspace(root)
            write_supersede_decisions(ventures / "ai-kb")
            write(
                ventures / "ai-kb/notes/2026-10-28-换方向.md",
                "---\ntitle: 换方向\ndate: 2026-10-28\ndirection: ai-kb\n"
                "mode: coach\nstatus: open\nnext_step: 先验证用户需求\n---\n",
            )
            code, out, err = run_cli(root, "context")
            self.assertEqual(code, 0, out + err)
            self.assertIn("对账提示：", out)
            self.assertIn("有效决策（最近 5 条）：", out)
            self.assertIn("2026-10-27 · 主产品改为花园长周期", out)


def valid_workspace(root: Path) -> Path:
    ventures = init_workspace(root)
    write(
        ventures / "portfolio.md",
        "---\nmain: ai-kb\nincubating: pet-social\narchived:\n"
        "updated: 2026-10-26\n---\n\n# 创业组合\n",
    )
    write(
        ventures / "ai-kb/PLAN.md",
        "---\nname: AI 知识库\nstage: validating\n"
        "one_liner: 帮小团队做内部知识库\n"
        "created: 2026-10-20\nupdated: 2026-10-26\n"
        "next_action: 访谈 3 家团队\n---\n",
    )
    write(
        ventures / "pet-social/PLAN.md",
        "---\nname: 宠物社交\nstage: idea\none_liner: 宠物主人社交\n"
        "created: 2026-10-20\nupdated: 2026-10-26\n"
        "next_action: 访谈 5 位宠物主\n---\n",
    )
    write(
        ventures / "ai-kb/notes/2026-10-26-定价.md",
        "---\ntitle: 定价\ndate: 2026-10-26\ndirection: ai-kb\n"
        "mode: coach\nstatus: open\nnext_step: 访谈 3 家团队\n---\n\n"
        "## 未决问题\n- 定价锚点？\n",
    )
    write(
        ventures / "ai-kb/briefs/2026-10-26-发布文案.md",
        "---\ntitle: 发布文案\ndate: 2026-10-26\ndirection: ai-kb\n"
        "output_type: launch-copy\nstatus: approved\ndue: 2026-10-28\n---\n\n"
        "## 参考材料\n- `PLAN.md`\n",
    )
    write(
        ventures / "ai-kb/outputs/2026-10-26-发布文案-v1.md",
        "---\ntitle: 发布文案\ndate: 2026-10-26\ndirection: ai-kb\n"
        "brief: briefs/2026-10-26-发布文案.md\nversion: 1\nstatus: draft\n"
        "author: execution-assistant\n---\n\n# 发布文案\n",
    )
    write(ventures / "ai-kb/TODO.md", "- [ ] 访谈 3 家\n")
    return ventures


class ValidateTests(unittest.TestCase):
    def test_valid_workspace_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            valid_workspace(root)
            code, out, err = run_cli(root, "validate")
            self.assertEqual(code, 0, out + err)
            self.assertIn("校验通过", out)

    def test_optional_files_may_be_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_workspace(root)
            code, out, err = run_cli(root, "validate")
            self.assertEqual(code, 0, out + err)

    def test_main_points_to_missing_direction(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = valid_workspace(root)
            write(
                ventures / "portfolio.md",
                "---\nmain: missing\nincubating: pet-social\narchived:\n"
                "updated: 2026-10-26\n---\n",
            )
            code, out, err = run_cli(root, "validate")
            self.assertEqual(code, 1, out + err)
            self.assertIn("main 指向不存在的方向：missing", out)

    def test_unregistered_direction(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = valid_workspace(root)
            write(
                ventures / "portfolio.md",
                "---\nmain: ai-kb\nincubating:\narchived:\n"
                "updated: 2026-10-26\n---\n",
            )
            code, out, err = run_cli(root, "validate")
            self.assertEqual(code, 1, out + err)
            self.assertIn("方向未在 portfolio.md 登记：pet-social", out)

    def test_duplicate_registration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = valid_workspace(root)
            write(
                ventures / "portfolio.md",
                "---\nmain: ai-kb\nincubating: ai-kb, pet-social\narchived:\n"
                "updated: 2026-10-26\n---\n",
            )
            code, out, err = run_cli(root, "validate")
            self.assertEqual(code, 1, out + err)
            self.assertIn("main 与 incubating 重复：ai-kb", out)

    def test_invalid_stage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = valid_workspace(root)
            write(
                ventures / "ai-kb/PLAN.md",
                "---\nname: AI 知识库\nstage: foo\none_liner: x\n"
                "created: 2026-10-20\nupdated: 2026-10-26\nnext_action: x\n---\n",
            )
            code, out, err = run_cli(root, "validate")
            self.assertEqual(code, 1, out + err)
            self.assertIn("非法 stage: foo", out)

    def test_note_direction_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = valid_workspace(root)
            write(
                ventures / "ai-kb/notes/2026-10-26-定价.md",
                "---\ntitle: 定价\ndate: 2026-10-26\ndirection: other\n"
                "mode: coach\nstatus: open\nnext_step: 继续\n---\n",
            )
            code, out, err = run_cli(root, "validate")
            self.assertEqual(code, 1, out + err)
            self.assertIn("direction=other 与目录不一致", out)

    def test_open_note_missing_next_step(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = valid_workspace(root)
            write(
                ventures / "ai-kb/notes/2026-10-26-定价.md",
                "---\ntitle: 定价\ndate: 2026-10-26\ndirection: ai-kb\n"
                "mode: coach\nstatus: open\nnext_step:\n---\n",
            )
            code, out, err = run_cli(root, "validate")
            self.assertEqual(code, 1, out + err)
            self.assertIn("open 纪要缺少 next_step", out)

    def test_brief_invalid_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = valid_workspace(root)
            write(
                ventures / "ai-kb/briefs/2026-10-26-发布文案.md",
                "---\ntitle: 发布文案\ndate: 2026-10-26\ndirection: ai-kb\n"
                "output_type: launch-copy\nstatus: unknown\n---\n",
            )
            code, out, err = run_cli(root, "validate")
            self.assertEqual(code, 1, out + err)
            self.assertIn("非法 status: unknown", out)

    def test_brief_missing_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = valid_workspace(root)
            write(
                ventures / "ai-kb/briefs/2026-10-26-发布文案.md",
                "---\ntitle: 发布文案\ndate: 2026-10-26\ndirection: ai-kb\n"
                "output_type: launch-copy\nstatus: approved\n---\n\n"
                "## 参考材料\n- `notes/missing.md`\n",
            )
            code, out, err = run_cli(root, "validate")
            self.assertEqual(code, 1, out + err)
            self.assertIn("参考材料不存在：notes/missing.md", out)

    def test_output_missing_brief(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = valid_workspace(root)
            write(
                ventures / "ai-kb/outputs/2026-10-26-发布文案-v1.md",
                "---\ntitle: 发布文案\ndate: 2026-10-26\ndirection: ai-kb\n"
                "brief: briefs/missing.md\nversion: 1\nstatus: draft\n"
                "author: execution-assistant\n---\n",
            )
            code, out, err = run_cli(root, "validate")
            self.assertEqual(code, 1, out + err)
            self.assertIn("brief 不存在：briefs/missing.md", out)

    def test_output_bad_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = valid_workspace(root)
            write(
                ventures / "ai-kb/outputs/2026-10-26-发布文案-v1.md",
                "---\ntitle: 发布文案\ndate: 2026-10-26\ndirection: ai-kb\n"
                "brief: briefs/2026-10-26-发布文案.md\nversion: 0\n"
                "status: draft\nauthor: execution-assistant\n---\n",
            )
            code, out, err = run_cli(root, "validate")
            self.assertEqual(code, 1, out + err)
            self.assertIn("version 必须是 >=1 的整数", out)

    def test_missing_required_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = valid_workspace(root)
            (ventures / "me/profile.md").unlink()
            code, out, err = run_cli(root, "validate")
            self.assertEqual(code, 1, out + err)
            self.assertIn("缺少必填文件：ventures/me/profile.md", out)

    def test_legacy_state_file_is_warning_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = valid_workspace(root)
            write(ventures / ".state.json", "{}\n")
            code, out, err = run_cli(root, "validate")
            self.assertEqual(code, 0, out + err)
            self.assertIn("警告：发现旧 ventures/.state.json", out)

    def test_direction_name_rejects_comma(self):
        from helpers import advisor

        self.assertTrue(advisor.name_errors("bad,name", allow_comma=False))
        self.assertFalse(advisor.name_errors("bad,name", allow_comma=True))

    def test_incubating_archived_overlap(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = valid_workspace(root)
            write(
                ventures / "portfolio.md",
                "---\nmain: ai-kb\nincubating: pet-social\narchived: pet-social\n"
                "updated: 2026-10-26\n---\n",
            )
            code, out, err = run_cli(root, "validate")
            self.assertEqual(code, 1, out + err)
            self.assertIn("incubating 与 archived 重复：pet-social", out)

    def test_archived_stage_requires_archived_registration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = valid_workspace(root)
            write(ventures / "pet-social/PLAN.md", make_plan("宠物社交", "archived"))
            code, out, err = run_cli(root, "validate")
            self.assertEqual(code, 1, out + err)
            self.assertIn(
                "方向 stage 为 archived 但未登记在 archived：pet-social", out
            )

    def test_plan_placeholder_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = valid_workspace(root)
            write(ventures / "ai-kb/PLAN.md", make_plan(name="{{NAME}}"))
            code, out, err = run_cli(root, "validate")
            self.assertEqual(code, 1, out + err)
            self.assertIn("存在未替换的模板占位符", out)

    def test_note_placeholder_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = valid_workspace(root)
            write(
                ventures / "ai-kb/notes/2026-10-26-定价.md",
                "---\ntitle: {{TITLE}}\ndate: 2026-10-26\ndirection: ai-kb\n"
                "mode: coach\nstatus: open\nnext_step: 继续\n---\n",
            )
            code, out, err = run_cli(root, "validate")
            self.assertEqual(code, 1, out + err)
            self.assertIn("存在未替换的模板占位符", out)

    def test_brief_placeholder_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = valid_workspace(root)
            write(
                ventures / "ai-kb/briefs/2026-10-26-发布文案.md",
                "---\ntitle: {{TITLE}}\ndate: 2026-10-26\ndirection: ai-kb\n"
                "output_type: launch-copy\nstatus: approved\n---\n\n"
                "## 参考材料\n- `PLAN.md`\n",
            )
            code, out, err = run_cli(root, "validate")
            self.assertEqual(code, 1, out + err)
            self.assertIn("存在未替换的模板占位符", out)

    def test_output_placeholder_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = valid_workspace(root)
            write(
                ventures / "ai-kb/outputs/2026-10-26-发布文案-v1.md",
                "---\ntitle: {{TITLE}}\ndate: 2026-10-26\ndirection: ai-kb\n"
                "brief: briefs/2026-10-26-发布文案.md\nversion: 1\n"
                "status: draft\nauthor: execution-assistant\n---\n",
            )
            code, out, err = run_cli(root, "validate")
            self.assertEqual(code, 1, out + err)
            self.assertIn("存在未替换的模板占位符", out)


class StrictValidateTests(unittest.TestCase):
    def test_validate_strict_passes_when_synced(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            synced_workspace(root)
            code, out, err = run_cli(root, "validate", "--strict")
            self.assertEqual(code, 0, out + err)
            self.assertIn("校验通过", out)

    def test_validate_warns_on_drift_without_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = synced_workspace(root)
            write(
                ventures / "ai-kb/notes/2026-10-28-换方向.md",
                "---\ntitle: 换方向\ndate: 2026-10-28\ndirection: ai-kb\n"
                "mode: coach\nstatus: open\nnext_step: 先验证用户需求\n---\n",
            )
            code, out, err = run_cli(root, "validate")
            self.assertEqual(code, 0, out + err)
            self.assertIn(
                "提示：ai-kb: 对账：PLAN.updated 早于最新纪要日期",
                out,
            )

    def test_validate_strict_fails_on_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = synced_workspace(root)
            write(
                ventures / "ai-kb/notes/2026-10-28-换方向.md",
                "---\ntitle: 换方向\ndate: 2026-10-28\ndirection: ai-kb\n"
                "mode: coach\nstatus: open\nnext_step: 先验证用户需求\n---\n",
            )
            code, out, err = run_cli(root, "validate", "--strict")
            self.assertEqual(code, 1, out + err)
            self.assertIn(
                "错误：ai-kb: 对账：PLAN.updated 早于最新纪要日期",
                out,
            )

    def test_validate_strict_passes_with_next_action_hint(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = synced_workspace(root)
            write(
                ventures / "ai-kb/notes/2026-10-27-容器.md",
                "---\ntitle: 容器\ndate: 2026-10-27\ndirection: ai-kb\n"
                "mode: coach\nstatus: open\nnext_step: 先验证用户需求\n---\n",
            )
            code, out, err = run_cli(root, "validate", "--strict")
            self.assertEqual(code, 0, out + err)
            self.assertIn(
                "对账提示：PLAN.next_action 与最新纪要 next_step 不一致",
                out,
            )

    def test_validate_strict_passes_with_pending_note(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = synced_workspace(root)
            write(
                ventures / "ai-kb/notes/2026-10-28-提案.md",
                "---\ntitle: 提案\ndate: 2026-10-28\ndirection: ai-kb\n"
                "mode: coach\nstatus: open\nnext_step: 先验证用户需求\n---\n\n"
                "## 回写\n\n- PLAN.md：待确认（提案未拍板）\n",
            )
            code, out, err = run_cli(root, "validate", "--strict")
            self.assertEqual(code, 0, out + err)
            self.assertIn("待确认", out)

    def test_validate_strict_passes_with_supersede(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = synced_workspace(root)
            write_supersede_decisions(ventures / "ai-kb")
            code, out, err = run_cli(root, "validate", "--strict")
            self.assertEqual(code, 0, out + err)
            self.assertIn("校验通过", out)

    def test_supersede_missing_reference_fails_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = synced_workspace(root)
            write_decisions(
                ventures / "ai-kb",
                decision_entry(
                    "2026-10-27",
                    "新决议",
                    status="有效",
                    supersedes="2026-10-26 · 不存在",
                    plan="已更新（2026-10-27）",
                ),
            )
            code, out, err = run_cli(root, "validate", "--strict")
            self.assertEqual(code, 1, out + err)
            self.assertIn("取代引用不存在", out)

    def test_supersede_malformed_reference_fails_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = synced_workspace(root)
            write_decisions(
                ventures / "ai-kb",
                decision_entry(
                    "2026-10-27",
                    "新决议",
                    status="有效",
                    supersedes="8周为主产品",
                ),
            )
            code, out, err = run_cli(root, "validate", "--strict")
            self.assertEqual(code, 1, out + err)
            self.assertIn("取代引用格式无法解析", out)

    def test_supersede_old_status_missing_fails_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = synced_workspace(root)
            write_decisions(
                ventures / "ai-kb",
                decision_entry("2026-10-26", "旧决议"),
                decision_entry(
                    "2026-10-27",
                    "新决议",
                    status="有效",
                    supersedes="2026-10-26 · 旧决议",
                    plan="已更新（2026-10-27）",
                ),
            )
            code, out, err = run_cli(root, "validate", "--strict")
            self.assertEqual(code, 1, out + err)
            self.assertIn("旧决议未标记为已被取代", out)

    def test_supersede_orphan_fails_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = synced_workspace(root)
            write_decisions(
                ventures / "ai-kb",
                decision_entry(
                    "2026-10-26",
                    "旧决议",
                    status="已被取代（2026-10-27 · 新决议）",
                ),
                decision_entry("2026-10-27", "新决议", status="有效"),
            )
            code, out, err = run_cli(root, "validate", "--strict")
            self.assertEqual(code, 1, out + err)
            self.assertIn("但没有新决议引用它", out)

    def test_supersede_missing_plan_field_fails_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = synced_workspace(root)
            write_decisions(
                ventures / "ai-kb",
                decision_entry(
                    "2026-10-26",
                    "旧决议",
                    status="已被取代（2026-10-27 · 新决议）",
                ),
                decision_entry(
                    "2026-10-27",
                    "新决议",
                    status="有效",
                    supersedes="2026-10-26 · 旧决议",
                ),
            )
            code, out, err = run_cli(root, "validate", "--strict")
            self.assertEqual(code, 1, out + err)
            self.assertIn("缺少 PLAN 字段", out)

    def test_supersede_plan_pending_fails_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = synced_workspace(root)
            write_decisions(
                ventures / "ai-kb",
                decision_entry(
                    "2026-10-26",
                    "旧决议",
                    status="已被取代（2026-10-27 · 新决议）",
                ),
                decision_entry(
                    "2026-10-27",
                    "新决议",
                    status="有效",
                    supersedes="2026-10-26 · 旧决议",
                    plan="待确认（提案未拍板）",
                ),
            )
            code, out, err = run_cli(root, "validate", "--strict")
            self.assertEqual(code, 1, out + err)
            self.assertIn("必须写 PLAN：已更新", out)

    def test_supersede_plan_not_updated_fails_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = synced_workspace(root)
            write_decisions(
                ventures / "ai-kb",
                decision_entry(
                    "2026-10-26",
                    "旧决议",
                    status="已被取代（2026-10-27 · 新决议）",
                ),
                decision_entry(
                    "2026-10-27",
                    "新决议",
                    status="有效",
                    supersedes="2026-10-26 · 旧决议",
                    plan="无需更新",
                ),
            )
            code, out, err = run_cli(root, "validate", "--strict")
            self.assertEqual(code, 1, out + err)
            self.assertIn("必须写 PLAN：已更新", out)

    def test_supersede_plan_date_after_plan_updated_fails_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = synced_workspace(root)
            write_decisions(
                ventures / "ai-kb",
                decision_entry(
                    "2026-10-26",
                    "旧决议",
                    status="已被取代（2026-10-27 · 新决议）",
                ),
                decision_entry(
                    "2026-10-27",
                    "新决议",
                    status="有效",
                    supersedes="2026-10-26 · 旧决议",
                    plan="已更新（2026-10-28）",
                ),
            )
            code, out, err = run_cli(root, "validate", "--strict")
            self.assertEqual(code, 1, out + err)
            self.assertIn("PLAN：已更新日期晚于 PLAN.updated", out)

    def test_supersede_chain_passes_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = synced_workspace(root)
            write(
                ventures / "ai-kb/PLAN.md",
                "---\nname: AI 知识库\nstage: validating\n"
                "one_liner: 帮小团队做内部知识库\n"
                "created: 2026-10-20\nupdated: 2026-10-28\n"
                "next_action: 确认主产品容器\n---\n",
            )
            write(
                ventures / "ai-kb/notes/2026-10-28-容器.md",
                "---\ntitle: 容器\ndate: 2026-10-28\ndirection: ai-kb\n"
                "mode: coach\nstatus: open\nnext_step: 确认主产品容器\n---\n",
            )
            write_decisions(
                ventures / "ai-kb",
                decision_entry(
                    "2026-10-26",
                    "A",
                    status="已被取代（2026-10-27 · B）",
                ),
                decision_entry(
                    "2026-10-27",
                    "B",
                    status="已被取代（2026-10-28 · C）",
                    supersedes="2026-10-26 · A",
                    plan="已更新（2026-10-27）",
                ),
                decision_entry(
                    "2026-10-28",
                    "C",
                    status="有效",
                    supersedes="2026-10-27 · B",
                    plan="已更新（2026-10-28）",
                ),
            )
            code, out, err = run_cli(root, "validate", "--strict")
            self.assertEqual(code, 0, out + err)

    def test_decision_without_status_defaults_active(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = synced_workspace(root)
            write_decisions(
                ventures / "ai-kb",
                decision_entry("2026-10-27", "旧格式决议"),
            )
            code, out, err = run_cli(root, "context", "--json")
            self.assertEqual(code, 0, out + err)
            data = json.loads(out)
            self.assertEqual(
                data["active_decisions"],
                [{"date": "2026-10-27", "title": "旧格式决议"}],
            )
            code, out, err = run_cli(root, "validate", "--strict")
            self.assertEqual(code, 0, out + err)

    def test_invalid_decision_status_is_error_without_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ventures = synced_workspace(root)
            write_decisions(
                ventures / "ai-kb",
                decision_entry("2026-10-27", "坏状态", status="未知"),
            )
            code, out, err = run_cli(root, "validate")
            self.assertEqual(code, 1, out + err)
            self.assertIn("非法决议状态", out)


class OpenTodosTests(unittest.TestCase):
    def test_non_positive_limit_returns_empty(self):
        from helpers import advisor

        with tempfile.TemporaryDirectory() as tmp:
            direction = Path(tmp)
            write(direction / "TODO.md", "- [ ] 访谈 3 家\n")
            self.assertEqual(advisor.open_todos(direction, limit=0), [])
            self.assertEqual(advisor.open_todos(direction, limit=-1), [])
            self.assertEqual(advisor.open_todos(direction, limit=1), ["访谈 3 家"])


class ErrorBoundaryTests(unittest.TestCase):
    def test_oserror_prints_single_chinese_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            original = advisor.cmd_validate

            def boom(_root, strict=False):
                raise OSError("磁盘读取失败")

            advisor.cmd_validate = boom
            try:
                code, out, err = run_cli(root, "validate")
            finally:
                advisor.cmd_validate = original
            self.assertEqual(code, 1)
            self.assertIn("错误：磁盘读取失败", err)
            self.assertEqual(err.count("错误："), 1)
