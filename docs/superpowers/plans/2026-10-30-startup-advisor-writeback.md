# 创业顾问回写与一致性实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让顾问在讨论产生新结论时当轮回写，并在推翻旧结论时用结构化取代关系和确定性对账，保证 PLAN、纪要、decisions、TODO 不再前后矛盾。

**Architecture:** 在现有 `advisor.py` 上增加决议解析、漂移判定和 `validate --strict`；在 `SKILL.md` 和 `memory-model.md` 中增加「结论即回写」「方向变更协议」「启动对账」「矛盾扫描」；用 `tests/test_cli.py` 和 `tests/test_docs.py` 锁定行为。

**Tech Stack:** Python 3.10+ 标准库、`unittest`、Markdown、现有 `advisor.py` CLI。

## Global Constraints

- 所有用户可见输出和文档使用中文。
- 只使用 Python 标准库；不新增 pyproject、requirements 或第三方依赖。
- 所有文件 UTF-8、`\n` 换行；frontmatter 只使用单行 `key: value` 和逗号分隔列表。
- 不新增 CLI 命令；只给 `validate` 增加 `--strict` 参数。
- `ventures/` 是用户私人数据，测试一律用 `tempfile.TemporaryDirectory()`；实施任务不得在测试中改写真实 `ventures/`。
- 保留 `configure_stdio()` 的 UTF-8 输出约定。
- 不删除历史决议；用 `状态` 和 `取代` 表达变化。
- 现有测试必须继续通过。
- 计划中的 `git commit` 步骤是建议；执行前确认星辰是否允许提交。如果星辰说先不提交，跳过所有 commit 步骤，只保留工作区改动。
- 运行测试的命令统一为：
  - 全量：`python -m unittest discover -s .claude/skills/startup-advisor/tests -v`
  - 单文件：`python -m unittest discover -s .claude/skills/startup-advisor/tests -p "test_cli.py" -v`
  - 单用例：`python -m unittest discover -s .claude/skills/startup-advisor/tests -p "test_cli.py" -k <test_name> -v`

---

## File Structure

- Modify `.claude/skills/startup-advisor/scripts/advisor.py`：决议解析、漂移判定、`context` 新字段、`validate --strict`。
- Modify `.claude/skills/startup-advisor/SKILL.md`：结论即回写、方向变更协议、启动对账、收尾矛盾扫描。
- Modify `.claude/skills/startup-advisor/references/memory-model.md`：决策状态与取代、回写与对账、更新规则。
- Modify `.claude/skills/startup-advisor/templates/note.md`：增加 `## 回写` 小节。
- Modify `.claude/skills/startup-advisor/templates/PLAN.md`：方向起源加历史声明。
- Modify `.claude/skills/startup-advisor/tests/test_cli.py`：context 对账、strict、取代完整性测试。
- Modify `.claude/skills/startup-advisor/tests/test_docs.py`：文档与模板结构测试。
- Modify `CLAUDE.md`：命令、关键约束和文档陷阱说明。

---

### Task 1: 决议解析与 context 对账信息

**Files:**
- Modify: `.claude/skills/startup-advisor/scripts/advisor.py`
- Test: `.claude/skills/startup-advisor/tests/test_cli.py`

**Interfaces:**
- Consumes: existing `read_text`, `parse_frontmatter`, `body_section`, `latest_open_note`, `read_plan`.
- Produces:
  - `parse_decisions(direction: Path) -> list[dict]`
  - `collect_sync_state(direction: Path) -> dict`
  - `collect_active_decisions(direction: Path, limit: int = 5) -> list[dict]`
  - `context --json` 新增 `sync` 与 `active_decisions` 字段。

- [ ] **Step 1: 在 `test_cli.py` 增加测试辅助函数**

同时把 `valid_workspace` 中 `ai-kb/notes/2026-10-26-定价.md` 的 `next_step: 访谈 3 家` 改为 `next_step: 访谈 3 家团队`，与 PLAN 的 `next_action` 对齐，避免现有 `validate` 用例多出对账提示。

在 `make_plan` 之后加入：

```python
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
```

- [ ] **Step 2: 增加 `ContextSyncTests`**

在 `ContextTests` 之后加入：

```python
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
```

- [ ] **Step 3: 运行测试，确认失败**

Run:

```bash
python -m unittest discover -s .claude/skills/startup-advisor/tests -p "test_cli.py" -k ContextSyncTests -v
```

Expected: FAIL，错误包含 `KeyError: 'sync'` 或 `AttributeError`。

- [ ] **Step 4: 在 `advisor.py` 增加常量与解析辅助**

在文件顶部 `import argparse` 之后加入：

```python
import difflib
```

在 `REQUIRED_PLAN_KEYS` 之后加入：

```python
DECISION_HEADING_RE = re.compile(r"^##\s+(\d{4}-\d{2}-\d{2})\s*·\s*(.+?)\s*$")
DECISION_REF_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})\s*·\s*(.+?)\s*$")
PLAN_FIELD_RE = re.compile(
    r"^已更新\s*(?:[（(]\s*(\d{4}-\d{2}-\d{2})\s*[）)])?$"
)
```

在 `section_items` 之后加入：

```python
def normalize_text(value: str) -> str:
    return re.sub(r"\s+", "", value).rstrip("。；;，,")


def text_similarity(left: str, right: str) -> float:
    return difflib.SequenceMatcher(
        None, normalize_text(left), normalize_text(right)
    ).ratio()


def is_iso_date(value: str) -> bool:
    return bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", value.strip()))


def parse_bullet_field(line: str) -> tuple[str, str] | None:
    stripped = line.strip()
    if not stripped.startswith("- "):
        return None
    item = stripped[2:].strip()
    for separator in ("：", ":"):
        if separator in item:
            key, value = item.split(separator, 1)
            return key.strip(), value.strip()
    return None
```

- [ ] **Step 5: 增加决议解析与对账函数**

在 `latest_open_note` 之后、`open_todos` 之前加入：

```python
def parse_decisions(direction: Path) -> list[dict]:
    text = read_text(direction / "decisions.md")
    if text is None:
        return []
    _meta, body, _errors = parse_frontmatter(text)
    decisions: list[dict] = []
    current: dict | None = None
    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith("## "):
            if current is not None:
                decisions.append(current)
                current = None
            heading = DECISION_HEADING_RE.match(stripped)
            if heading:
                current = {
                    "date": heading.group(1),
                    "title": heading.group(2).strip(),
                    "status": "有效",
                    "status_raw": "",
                    "supersedes": [],
                    "plan": "",
                }
            continue
        if current is None:
            continue
        field = parse_bullet_field(line)
        if field is None:
            continue
        key, value = field
        if key == "状态":
            current["status_raw"] = value
            if value.startswith("已被取代"):
                current["status"] = "已被取代"
            elif value.startswith("已撤销"):
                current["status"] = "已撤销"
            elif value.startswith("有效"):
                current["status"] = "有效"
            else:
                current["status"] = "非法"
        elif key == "取代":
            reference = DECISION_REF_RE.match(value)
            if reference:
                current["supersedes"].append(
                    {
                        "date": reference.group(1),
                        "title": reference.group(2).strip(),
                    }
                )
        elif key == "PLAN":
            current["plan"] = value
    if current is not None:
        decisions.append(current)
    return decisions


def note_marks_plan_pending(body: str) -> bool:
    section = body_section(body, "回写")
    return bool(re.search(r"PLAN\.md\s*[：:]\s*待确认", section))


def collect_sync_state(direction: Path) -> dict:
    plan, _plan_body, _plan_errors = read_plan(direction)
    plan_updated = plan.get("updated", "").strip()
    plan_next_action = plan.get("next_action", "").strip()
    found = latest_open_note(direction)
    if found is None:
        return {
            "plan_updated": plan_updated,
            "latest_note_date": "",
            "plan_next_action": plan_next_action,
            "note_next_step": "",
            "pending": False,
            "drift": [],
            "hints": [],
        }
    _path, meta, body = found
    note_date = meta.get("date", "").strip()
    note_next_step = meta.get("next_step", "").strip()
    drift: list[str] = []
    hints: list[str] = []
    if plan_updated and not is_iso_date(plan_updated):
        hints.append(f"PLAN.updated 日期格式无法解析：{plan_updated}")
    if note_date and not is_iso_date(note_date):
        hints.append(f"最新纪要 date 日期格式无法解析：{note_date}")
    if is_iso_date(plan_updated) and is_iso_date(note_date):
        if note_date > plan_updated:
            drift.append(
                "PLAN.updated 早于最新纪要日期"
                f"（PLAN={plan_updated}，纪要={note_date}）"
            )
    if plan_next_action and note_next_step:
        if text_similarity(plan_next_action, note_next_step) < 0.5:
            hints.append("PLAN.next_action 与最新纪要 next_step 不一致")
    return {
        "plan_updated": plan_updated,
        "latest_note_date": note_date,
        "plan_next_action": plan_next_action,
        "note_next_step": note_next_step,
        "pending": note_marks_plan_pending(body),
        "drift": drift,
        "hints": hints,
    }


def collect_active_decisions(direction: Path, limit: int = 5) -> list[dict]:
    decisions = [
        decision
        for decision in parse_decisions(direction)
        if decision["status"] == "有效"
    ]
    decisions.sort(key=lambda item: item["date"], reverse=True)
    return [
        {"date": decision["date"], "title": decision["title"]}
        for decision in decisions[:limit]
    ]
```

- [ ] **Step 6: 把 `sync` 与 `active_decisions` 接进 `collect_context`**

找到 `collect_context` 中 `latest = None` 开始的块，替换为：

```python
    latest = None
    open_questions: list[str] = []
    todos: list[str] = []
    sync: dict = {}
    active_decisions: list[dict] = []
    if main_slug and (ventures / main_slug).is_dir():
        direction = ventures / main_slug
        found = latest_open_note(direction)
        if found:
            path, note_meta, note_body = found
            latest = {
                "path": path.relative_to(ventures.parent).as_posix(),
                "title": note_meta.get("title", ""),
                "date": note_meta.get("date", ""),
                "next_step": note_meta.get("next_step", ""),
            }
            open_questions = section_items(note_body, "未决问题")
        todos = open_todos(direction)
        sync = collect_sync_state(direction)
        active_decisions = collect_active_decisions(direction)
```

在返回字典中加入：

```python
        "sync": sync,
        "active_decisions": active_decisions,
```

放在 `"latest_open_note": latest,` 之后。

- [ ] **Step 7: 在 `print_context` 中输出对账与有效决议**

在 `if latest:` 块之后、`if context["todos"]:` 之前加入：

```python
    sync = context.get("sync", {})
    if sync:
        drift = sync.get("drift", [])
        hints = sync.get("hints", [])
        if drift or hints:
            print("对账提示：")
            for item in drift:
                print(f"- {item}")
            for item in hints:
                print(f"- {item}（弱信号，请人工确认）")
        if sync.get("pending"):
            print("对账：待确认提案（PLAN 未同步）")
        elif not drift and not hints:
            print("对账：正常")
    if context.get("active_decisions"):
        print("有效决策（最近 5 条）：")
        for decision in context["active_decisions"]:
            print(f"- {decision['date']} · {decision['title']}")
```

- [ ] **Step 8: 运行 Task 1 测试**

Run:

```bash
python -m unittest discover -s .claude/skills/startup-advisor/tests -p "test_cli.py" -k ContextSyncTests -v
```

Expected: PASS（5 个用例）。

- [ ] **Step 9: 运行全量测试**

Run:

```bash
python -m unittest discover -s .claude/skills/startup-advisor/tests -v
```

Expected: 全部 PASS。

- [ ] **Step 10: 提交**

```bash
git add .claude/skills/startup-advisor/scripts/advisor.py .claude/skills/startup-advisor/tests/test_cli.py
git commit -m "feat: 增加顾问上下文对账与有效决议"
```

---

### Task 2: `validate --strict` 与决议完整性

**Files:**
- Modify: `.claude/skills/startup-advisor/scripts/advisor.py`
- Test: `.claude/skills/startup-advisor/tests/test_cli.py`

**Interfaces:**
- Consumes: `parse_decisions`, `collect_sync_state`, `normalize_text`, `is_iso_date`.
- Produces:
  - `parse_plan_field(value: str) -> dict`
  - `decision_format_errors(decisions: list[dict]) -> list[str]`
  - `decision_integrity_checks(decisions: list[dict], plan_updated: str) -> list[str]`
  - `validate_workspace(...) -> tuple[list[str], list[str], list[str]]`（第三个返回值是 strict 检查）
  - `cmd_validate(root: Path, strict: bool = False) -> int`

- [ ] **Step 1: 增加 `StrictValidateTests`**

在 `ValidateTests` 之后加入：

```python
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
```

- [ ] **Step 2: 运行测试，确认失败**

Run:

```bash
python -m unittest discover -s .claude/skills/startup-advisor/tests -p "test_cli.py" -k StrictValidateTests -v
```

Expected: FAIL，错误包含 `unrecognized arguments: --strict` 或 `AttributeError`。

- [ ] **Step 3: 增加 `parse_plan_field` 与决议检查**

在 `collect_active_decisions` 之后加入：

```python
def parse_plan_field(value: str) -> dict:
    value = value.strip()
    if value.startswith("待确认"):
        return {"status": "待确认", "date": ""}
    if value.startswith("无需更新"):
        return {"status": "无需更新", "date": ""}
    match = PLAN_FIELD_RE.match(value)
    if match:
        return {"status": "已更新", "date": match.group(1) or ""}
    return {"status": "未知", "date": ""}


def decision_format_errors(decisions: list[dict]) -> list[str]:
    errors: list[str] = []
    for decision in decisions:
        if decision["status"] == "非法":
            errors.append(
                f"非法决议状态：{decision['date']} · {decision['title']}："
                f"{decision['status_raw']}"
            )
    return errors


def decision_integrity_checks(
    decisions: list[dict], plan_updated: str
) -> list[str]:
    checks: list[str] = []
    by_key: dict[tuple[str, str], list[dict]] = {}
    for decision in decisions:
        by_key.setdefault(
            (decision["date"], decision["title"]), []
        ).append(decision)
    referenced: set[int] = set()
    for decision in decisions:
        label = f"{decision['date']} · {decision['title']}"
        if decision["status"] == "非法":
            continue
        for reference in decision["supersedes"]:
            matches = by_key.get(
                (reference["date"], reference["title"]), []
            )
            if not matches:
                checks.append(
                    f"决议「{label}」的取代引用不存在："
                    f"{reference['date']} · {reference['title']}"
                )
                continue
            if len(matches) > 1:
                checks.append(
                    f"决议「{label}」的取代引用有歧义："
                    f"{reference['date']} · {reference['title']}"
                )
                continue
            old = matches[0]
            referenced.add(id(old))
            if old is decision:
                checks.append(f"决议「{label}」不能取代自己")
                continue
            if old["status"] != "已被取代":
                checks.append(
                    f"旧决议未标记为已被取代："
                    f"{reference['date']} · {reference['title']}"
                )
        if decision["supersedes"]:
            if not decision["plan"]:
                checks.append(f"取代型决议缺少 PLAN 字段：{label}")
            else:
                plan_field = parse_plan_field(decision["plan"])
                if plan_field["status"] != "已更新":
                    checks.append(
                        f"取代型决议必须写 PLAN：已更新：{label}"
                    )
                elif plan_field["date"]:
                    if is_iso_date(plan_updated):
                        if plan_field["date"] > plan_updated:
                            checks.append(
                                f"PLAN：已更新日期晚于 PLAN.updated：{label}"
                            )
                elif is_iso_date(plan_updated):
                    if decision["date"] > plan_updated:
                        checks.append(f"PLAN.updated 早于决议日期：{label}")
    for decision in decisions:
        if decision["status"] != "已被取代":
            continue
        if id(decision) not in referenced:
            checks.append(
                f"旧决议标记为已被取代，但没有新决议引用它："
                f"{decision['date']} · {decision['title']}"
            )
    return checks
```

- [ ] **Step 4: 修改 `validate_workspace`**

在函数开头加入：

```python
    strict_checks: list[str] = []
```

在方向循环内、`outputs_dir` 处理之后加入：

```python
        decisions = parse_decisions(direction)
        for error in decision_format_errors(decisions):
            errors.append(f"{slug}: {error}")
        if slug == main:
            strict_checks.extend(
                f"{slug}: {check}"
                for check in decision_integrity_checks(
                    decisions, plan.get("updated", "").strip()
                )
            )
            sync = collect_sync_state(direction)
            for hint in sync.get("hints", []):
                warnings.append(f"{slug}: 对账提示：{hint}")
            if sync["drift"]:
                if sync["pending"]:
                    warnings.append(
                        f"{slug}: 对账待确认，PLAN 未同步（提案未拍板）"
                    )
                else:
                    strict_checks.extend(
                        f"{slug}: 对账：{item}" for item in sync["drift"]
                    )
```

把函数末尾的 `return errors, warnings` 改为：

```python
    return errors, warnings, strict_checks
```

- [ ] **Step 5: 修改 `cmd_validate` 与参数解析**

把 `cmd_validate` 替换为：

```python
def cmd_validate(root: Path, strict: bool = False) -> int:
    errors, warnings, strict_checks = validate_workspace(root / "ventures")
    for warning in warnings:
        print(f"警告：{warning}")
    if strict:
        for check in strict_checks:
            print(f"错误：{check}")
        all_errors = errors + strict_checks
    else:
        for check in strict_checks:
            print(f"提示：{check}")
        all_errors = list(errors)
    for error in errors:
        print(f"错误：{error}")
    if all_errors:
        print(f"校验失败：{len(all_errors)} 个错误，{len(warnings)} 个警告")
        return 1
    hints = 0 if strict else len(strict_checks)
    print(f"校验通过：0 个错误，{len(warnings)} 个警告，{hints} 个提示")
    return 0
```

在 `main` 中，把 `subparsers.add_parser("validate", help="校验工作区一致性")` 替换为：

```python
    validate_parser = subparsers.add_parser("validate", help="校验工作区一致性")
    validate_parser.add_argument(
        "--strict", action="store_true", help="把对账提示视为错误"
    )
```

把：

```python
        if args.command == "validate":
            return cmd_validate(base)
```

改为：

```python
        if args.command == "validate":
            return cmd_validate(base, args.strict)
```

- [ ] **Step 6: 更新 `ErrorBoundaryTests` 的 monkeypatch 签名**

把：

```python
            def boom(_root):
                raise OSError("磁盘读取失败")
```

改为：

```python
            def boom(_root, strict=False):
                raise OSError("磁盘读取失败")
```

- [ ] **Step 7: 运行 Task 2 测试**

Run:

```bash
python -m unittest discover -s .claude/skills/startup-advisor/tests -p "test_cli.py" -k StrictValidateTests -v
```

Expected: PASS（16 个用例）。

- [ ] **Step 8: 运行全量测试**

Run:

```bash
python -m unittest discover -s .claude/skills/startup-advisor/tests -v
```

Expected: 全部 PASS。

- [ ] **Step 9: 提交**

```bash
git add .claude/skills/startup-advisor/scripts/advisor.py .claude/skills/startup-advisor/tests/test_cli.py
git commit -m "feat: 增加 validate --strict 与取代完整性检查"
```

---

### Task 3: 协议、模板与文档测试

**Files:**
- Modify: `.claude/skills/startup-advisor/SKILL.md`
- Modify: `.claude/skills/startup-advisor/references/memory-model.md`
- Modify: `.claude/skills/startup-advisor/templates/note.md`
- Modify: `.claude/skills/startup-advisor/templates/PLAN.md`
- Modify: `.claude/skills/startup-advisor/tests/test_docs.py`
- Modify: `CLAUDE.md`

**Interfaces:**
- Consumes: Task 1/2 的 CLI 行为与字段名。
- Produces: 运行时协议、数据模型说明、模板结构测试。

- [ ] **Step 1: 修改 `test_docs.py`**

在 `SkillDocTests` 中加入：

```python
    def test_skill_mentions_writeback_protocol(self):
        text = (BASE / "SKILL.md").read_text(encoding="utf-8")
        for token in (
            "结论即回写",
            "方向变更协议",
            "启动对账",
            "矛盾扫描",
            "validate --strict",
            "已被取代",
            "取代：",
            "回写四问",
        ):
            self.assertIn(token, text)
```

在 `TEMPLATE_HEADINGS["note.md"]` 中加入 `"## 回写"`。

在 `MemoryModelTests.test_sections` 的 token 列表中追加：

```python
            "决策状态",
            "回写与对账",
```

- [ ] **Step 2: 运行文档测试，确认失败**

Run:

```bash
python -m unittest discover -s .claude/skills/startup-advisor/tests -p "test_docs.py" -v
```

Expected: FAIL，提示缺少 `结论即回写` 或 `## 回写`。

- [ ] **Step 3: 修改 `SKILL.md` 的启动步骤**

把「启动」第 2 步改为：

```markdown
2. 静默运行 `python .claude/skills/startup-advisor/scripts/advisor.py context --json`，读取主攻、阶段、下一步、最近未结束纪要、未决问题、对账提示和有效决议。
```

在第 2 步后插入：

```markdown
3. 若 `sync.drift` 或 `sync.hints` 非空，先做「启动对账」：读最新纪要「决定」和 PLAN 当前状态章节，问一句「这是已拍板还是提案？推翻了哪条旧结论？」确认后按「方向变更协议」回写，再进入本轮讨论。
```

原来的第 3、4 步顺延为第 4、5 步。

- [ ] **Step 4: 在 `SKILL.md` 增加「结论即回写」与「方向变更协议」**

在「讨论与记录」表格之后加入：

```markdown
## 结论即回写

**什么算新结论**：星辰明确拍板或确认；新证据改变关键假设；方向、定位、阶段、下一步变化；理解或约束发生明确变化；产生新的行动项。临时措辞、未确认的提案、顾问自己的建议不算。

**当轮写回**：出现新结论时，先写回，再继续下一个话题：

1. 当前纪要：结论、决定、行动项、`next_step`、`status`；
2. `decisions.md`：拍板且影响后续的决定；
3. `PLAN.md`：方向、用户、价值主张、解决方案、假设表、阶段目标、`next_action`、`updated`；
4. `TODO.md`：新增、完成或取消行动项；
5. `portfolio.md` / `me/`：主攻或个人认知变化时同步。

**提案与拍板分开**：未确认的提案只进纪要「当前理解 → 待确认」或「未决问题」，不改 PLAN；在纪要「回写」写 `PLAN.md：待确认（提案未拍板）`。如果提案同时导致下一步不一致，在 `next_step` 里写清提案内容。

**回写四问**：本轮有没有新结论？它推翻了哪条旧结论？旧结论在 decisions 里标失效了吗？PLAN 正文改了吗？

## 方向变更协议

新结论推翻旧结论时，五步同时完成：

1. `decisions.md` 新增一条，写 `取代：<旧日期> · <旧标题>`；
2. 旧决议状态改为 `已被取代（<新日期> · <新标题>）`，不删除；
3. `PLAN.md` 当前状态章节原地改写，不追加新方向让新旧并存；
4. `TODO.md` 中基于旧结论的任务标 `[x] [已取消]`，注明被哪条决议取代；
5. `PLAN.md` 的「方向起源」追加一行历史：日期 + 旧结论 + 指向新决议。

PLAN 正文只保留当前有效版本；旧版本的去向留在 `decisions.md`、纪要和「方向起源」里，不靠正文并存。

方向级改写前，用一句话说明改哪几节，然后直接写，不等待二次确认，除非星辰喊停。
```

- [ ] **Step 5: 修改 `SKILL.md` 的上下文核对与收尾**

在「给方案前核对上下文」的规则列表中，加入：

```markdown
- 先看 `decisions.md` 中「状态：有效」的决议；新方案若与有效决议冲突，先指出冲突，问星辰是否有意调整。
```

把「收尾」替换为：

```markdown
## 收尾

触发：星辰说“收尾 / 今天就到这”、话题自然结束、或上下文即将用完。

1. 更新当前纪要：当前理解、结论、未决问题、行动项、`next_step`、`status`。
2. 更新 `PLAN.md`：stage、关键假设与证据、当前阶段目标、`next_action`、`updated`。
3. 同步 `decisions.md`、`TODO.md`、`insights.md`、`profile.md`、`self.md`、`portfolio.md` 中本次涉及的内容。
4. 做一次矛盾扫描：用旧结论的关键词在 `PLAN.md`、`decisions.md`、`TODO.md`、最近纪要里搜一遍，逐条标「保留 / 改写 / 失效」；检查纪要「未决问题」和 `TODO.md` 中基于旧结论的条目。
5. 运行 `python .claude/skills/startup-advisor/scripts/advisor.py validate --strict`，修复本次引入的错误；不通过不收尾。
6. 输出：本次产出、被取代的旧结论、未决问题、下一步、下次接续点。
```

- [ ] **Step 6: 修改 `memory-model.md`**

在 `### 2.8 <方向>/decisions.md` 的示例后加入：

```markdown
**决策状态与取代**

决议条目支持可选字段：

- `- 状态：有效` / `- 状态：已被取代（<日期> · <新标题>）` / `- 状态：已撤销（原因）`；缺省视为 `有效`。
- `- 取代：<日期> · <旧标题>`：只在推翻旧结论时出现，可有多行。
- `- PLAN：已更新（<日期>）`：含 `取代` 的条目必填，表示 PLAN 已在当轮回写；不能写 `待确认` 或 `无需更新`。
- 提案不写进 `decisions.md`；拍板后才新增决议。
- 旧条目只改状态，不删除。
```

在「## 4. 更新规则」表格末尾加入：

```markdown
| 推翻旧结论 | `decisions.md` 新增取代关系 + 旧条目标已被取代；PLAN 原地改写；TODO 清理；纪要同步 |
```

在「## 7. 手改注意事项」末尾加入：

```markdown
- PLAN 正文只保留当前有效版本；旧版本放 `decisions.md` 和「方向起源」。
```

在文件末尾加入：

```markdown
## 8. 回写与对账

### 8.1 什么算新结论

星辰明确拍板或确认；新证据改变关键假设；方向、定位、阶段、下一步变化；理解或约束发生明确变化；产生新的行动项。临时措辞、未确认的提案、顾问自己的建议不算。

### 8.2 回写顺序

1. 当前纪要：结论、决定、行动项、`next_step`、`status`；
2. `decisions.md`：拍板且影响后续的决定；
3. `PLAN.md`：方向、用户、价值主张、解决方案、假设表、阶段目标、`next_action`、`updated`；
4. `TODO.md`：新增、完成或取消行动项；
5. `portfolio.md` / `me/`：主攻或个人认知变化时同步。

### 8.3 方向变更协议

新结论推翻旧结论时，五步同时完成：

1. `decisions.md` 新增一条，写 `取代：<旧日期> · <旧标题>`；
2. 旧决议状态改为 `已被取代（<新日期> · <新标题>）`，不删除；
3. `PLAN.md` 当前状态章节原地改写，不追加新方向；
4. `TODO.md` 中基于旧结论的任务标 `[x] [已取消]`，注明被哪条决议取代；
5. `PLAN.md` 的「方向起源」追加一行历史：日期 + 旧结论 + 指向新决议。

PLAN 正文只保留当前有效版本；旧版本的去向留在 `decisions.md`、纪要和「方向起源」里。

### 8.4 漂移与提示

`context` 和 `validate` 只检查当前主攻方向：

**强信号（`drift`，strict 失败）**：

- 最新 open 纪要的 `date` 晚于 `PLAN.updated`；

**弱信号（`hints`，只提示）**：

- `PLAN.next_action` 与最新 open 纪要的 `next_step` 不一致（去掉空白和末尾标点后，用相似度低于 0.5 判断）；
- 日期不是合法 ISO 格式。

**决议一致性（strict 失败）**：

- 取代型决议的引用不存在、旧决议未标失效、缺少 `PLAN：已更新`、`PLAN` 日期晚于 `PLAN.updated`。

未拍板的提案在纪要「回写」写 `PLAN.md：待确认（原因）`，`validate --strict` 不因 `drift` 失败；`hints` 始终只提示。

### 8.5 收尾硬门

收尾运行 `validate --strict`；`drift` 和决议一致性问题会让命令失败，修复后才能结束。
```

- [ ] **Step 7: 修改模板**

在 `templates/note.md` 的 `## 决定` 之后、`## 行动项` 之前加入：

```markdown
## 回写

- PLAN.md：已更新 / 无需更新 / 待确认（原因）
- decisions.md：已更新 / 无需更新
- TODO.md：已更新 / 无需更新
- 矛盾扫描：已扫描 / 无需扫描
```

在 `templates/PLAN.md` 的 `## 方向起源` 之后加入：

```markdown
> 以下为历史记录，不代表当前方案；当前有效结论以正文和 `decisions.md` 为准。
```

- [ ] **Step 8: 修改 `CLAUDE.md`**

在「常用命令」的 `validate` 示例后加入：

```bash
python .claude/skills/startup-advisor/scripts/advisor.py validate --strict
```

在「关键约束」中加入：

```markdown
- **结论即回写**：新结论当轮写回；推翻旧结论时 decisions 新旧互指、PLAN 原地改写、TODO 清理；收尾跑 `validate --strict`。
```

在「修改文档或模板时的陷阱」中加入：

```markdown
- `SKILL.md` 新增必选词：`结论即回写`、`方向变更协议`、`启动对账`、`矛盾扫描`、`validate --strict`、`已被取代`、`取代：`。
- `templates/note.md` 新增 `## 回写` 小节，调整章节结构要同步 `TEMPLATE_HEADINGS`。
```

- [ ] **Step 9: 运行文档测试**

Run:

```bash
python -m unittest discover -s .claude/skills/startup-advisor/tests -p "test_docs.py" -v
```

Expected: PASS。

- [ ] **Step 10: 运行全量测试**

Run:

```bash
python -m unittest discover -s .claude/skills/startup-advisor/tests -v
```

Expected: 全部 PASS。

- [ ] **Step 11: 提交**

```bash
git add .claude/skills/startup-advisor/SKILL.md \
  .claude/skills/startup-advisor/references/memory-model.md \
  .claude/skills/startup-advisor/templates/note.md \
  .claude/skills/startup-advisor/templates/PLAN.md \
  .claude/skills/startup-advisor/tests/test_docs.py \
  CLAUDE.md
git commit -m "docs: 增加结论回写与方向变更协议"
```

---

### Task 4: 用当前心域数据做第一次真实对账

**Files:**
- Read: `ventures/心域/PLAN.md`
- Read: `ventures/心域/decisions.md`
- Read: `ventures/心域/TODO.md`
- Read: `ventures/心域/notes/` 最近 1–2 篇
- Modify（经星辰确认后）: 上述 `ventures/心域/` 文件

**Interfaces:**
- Consumes: Task 1/2/3 的 CLI 与协议。
- Produces: 心域第一次真实对账记录；`validate --strict` 通过。

- [ ] **Step 1: 运行 context 与 strict**

Run:

```bash
python .claude/skills/startup-advisor/scripts/advisor.py context --json
python .claude/skills/startup-advisor/scripts/advisor.py validate --strict
```

先记录实际结果，不假设一定有漂移：当前数据可能已经对账过。若 `sync.drift` / `sync.hints` 都为空且 `validate --strict` 退出码 0，直接跳到 Step 4 做语义扫描；历史漂移场景由 Task 1/2 的测试用例覆盖，可作为回放证据写进纪要。

- [ ] **Step 2: 向星辰报告漂移，不直接改数据**

如果 `sync.drift` / `sync.hints` 为空，跳过本步。否则用一段话报告：

- PLAN 的 `updated` / `next_action`；
- 最新纪要的 `date` / `next_step`；
- `active_decisions` 中可能已经过时的决议；
- CLI 抓不到的语义冲突（例如画像状态冲突）。

然后只问一个关键问题：

> 「这条是已拍板还是提案？它推翻了哪条旧结论？」

- [ ] **Step 3: 按星辰回答执行**

若回答「提案」：

1. 在对应纪要的「回写」写 `PLAN.md：待确认（提案未拍板）`；
2. 不改 PLAN；
3. 运行 `validate --strict`，Expected: 退出码 0，输出「待确认」。

若回答「已拍板」：

1. 在 `decisions.md` 新增决议，写 `取代：<旧日期> · <旧标题>` 和 `PLAN：已更新（<日期>）`；
2. 把旧决议状态改为 `已被取代（<新日期> · <新标题>）`；
3. 原地改写 PLAN 的当前状态章节和 `next_action` / `updated`；
4. 清理 TODO 中基于旧结论的任务；
5. 在纪要记录结论、行动项和 `next_step`；
6. 运行 `validate --strict`，Expected: 退出码 0。

- [ ] **Step 4: 语义矛盾扫描**

即使 `validate --strict` 通过，也要人工检查：

- `decisions.md` 中是否有「暂缓 / 已撤销 / 待校准」但仍被 PLAN 当成确认结论的内容；
- `PLAN.md` 的目标用户、价值主张、解决方案是否还残留旧方向；
- `TODO.md` 是否有基于旧结论的任务；
- 最近纪要的「未决问题」是否有已经解决的条目。

发现冲突时按「方向变更协议」处理，并再跑一次：

```bash
python .claude/skills/startup-advisor/scripts/advisor.py validate --strict
```

Expected: 退出码 0。

- [ ] **Step 5: 记录本次对账**

在当前纪要的「回写」小节填写实际结果；如果本轮没有数据改动，写「无需更新」和「已扫描」：

```markdown
- PLAN.md：已更新 / 无需更新 / 待确认（原因）
- decisions.md：已更新 / 无需更新
- TODO.md：已更新 / 无需更新
- 矛盾扫描：已扫描 / 无需扫描
```

`ventures/` 是私人数据，不入库；本任务不需要 git commit。

---

## Self-Review

### Spec coverage

- 4.1 新结论定义 → Task 3 Step 4（SKILL.md「结论即回写」）。
- 4.2 回写顺序 → Task 3 Step 4。
- 4.3 方向变更协议 → Task 3 Step 4 + Task 2 决议完整性检查。
- 4.4 启动对账 → Task 3 Step 3 + Task 1 `context` 的 `drift` / `hints`。
- 4.5 收尾矛盾扫描 → Task 3 Step 5 + Task 4。
- 4.6 提案与拍板分开 → Task 1 `pending` + Task 2 strict + Task 3 模板。
- 5.1 decisions 格式 → Task 3 Step 6 + Task 1 parser。
- 5.2 context 输出 → Task 1。
- 5.3 漂移与提示 → Task 1（`drift` / `hints`）。
- 5.4 决议一致性 → Task 2。
- 5.5 validate --strict → Task 2。
- 5.6 错误边界 → Task 1/2 的缺失文件、非法状态、日期跳过逻辑。
- 6.1–6.5 文档/模板 → Task 3。
- 6.6 advisor.py → Task 1/2。
- 7 测试 → Task 1/2/3。
- 8 验收 → Task 4。
- 9 实施顺序 → Task 1 → 2 → 3 → 4。
- 10 风险 → 协议与 strict 边界。
- 11 待确认 → 无。

### Placeholder scan

无 TBD、TODO、未填写的代码步骤；所有代码、命令和文档片段均已给出。

### Type consistency

- `parse_decisions(direction: Path) -> list[dict]` 在 Task 1 定义，Task 2 复用。
- `collect_sync_state(direction: Path) -> dict` 在 Task 1 定义，Task 2 在 `validate_workspace` 中复用。
- `validate_workspace` 返回值从二元组改为三元组，Task 2 的 `cmd_validate` 同步修改。
- `parse_plan_field` 在 Task 2 定义，`decision_integrity_checks` 复用。
- `sync` / `sync.drift` / `sync.hints` / `active_decisions` 字段名在 Task 1 的 context、测试和 Task 3 文档中一致。
- `validate --strict` 参数名在 Task 2、Task 3、Task 4 中一致。

## Execution Handoff

计划已完成并保存到 `docs/superpowers/plans/2026-10-30-startup-advisor-writeback.md`。两种执行方式：

1. **Subagent-Driven（推荐）**：每个任务派发独立子代理，任务之间由我审查，迭代快。
2. **Inline Execution**：在当前会话按任务批量执行，带检查点。

选哪种？
