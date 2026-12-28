"""🧾 #871: README の表と workflow 一覧が、いまの原稿と workflow に合っている。"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def readme():
    return (ROOT / 'README.md').read_text(encoding='utf-8')


def test_every_tools_row_in_the_readme_has_a_description():
    text = readme()
    table = text.split('<!-- 🧰 tools:', 1)[1].split('<!-- /🧰 tools -->', 1)[0]
    rows = [line for line in table.splitlines() if line.startswith('| ') and not line.startswith('| 🏷️')]
    assert rows
    for row in rows:
        cells = [cell.strip() for cell in row.strip('|').split('|')]
        assert cells[1], row


def test_readme_names_every_workflow_file():
    text = readme()
    for workflow in sorted((ROOT / '.github/workflows').glob('*.yml')):
        assert f'.github/workflows/{workflow.name}' in text, workflow.name


def test_readme_repository_table_does_not_say_the_description_is_unset():
    assert 'GitHub 説明文は未設定' not in readme()
