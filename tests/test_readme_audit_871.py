"""🧾 #871: README の表と workflow 一覧が、いまの原稿と workflow に合っている。"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def readme():
    return (ROOT / 'README.md').read_text(encoding='utf-8')


def workflow_list(text):
    """The bullet list under 「主な workflow」, not later mentions of the same files."""
    start = text.index('主な workflow')
    listed = []
    seen_item = False
    for line in text[start:].splitlines()[1:]:
        if line.startswith('- '):
            listed.append(line)
            seen_item = True
        elif seen_item:
            break
    return '\n'.join(listed)


def test_every_tools_row_in_the_readme_has_a_description():
    text = readme()
    table = text.split('<!-- 🧰 tools:', 1)[1].split('<!-- /🧰 tools -->', 1)[0]
    rows = [line for line in table.splitlines() if line.startswith('| ') and not line.startswith('| 🏷️')]
    assert rows
    for row in rows:
        cells = [cell.strip() for cell in row.strip('|').split('|')]
        assert cells[1], row


def test_readme_names_every_workflow_file():
    listed = workflow_list(readme())
    workflows = sorted([*(ROOT / '.github/workflows').glob('*.yml'), *(ROOT / '.github/workflows').glob('*.yaml')])
    assert workflows
    for workflow in workflows:
        assert f'.github/workflows/{workflow.name}' in listed, workflow.name


def test_readme_repository_table_does_not_say_the_description_is_unset():
    assert 'GitHub 説明文は未設定' not in readme()
