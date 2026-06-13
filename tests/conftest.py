from pathlib import Path
import sys
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
@pytest.fixture
def basic_repository(tmp_path):
    r=tmp_path/'sample'; r.mkdir()
    (r/'README.md').write_text("# Sample Project\n\n## Purpose\nExample.\n\n## Features\n- One\n\n## Installation\n`pip install -r requirements.txt`\n\n## Usage\n`python app.py`\n\n## Requirements\nSee requirements.txt.\n\n## License\nMIT License.\n",encoding='utf-8')
    for n,c in [('LICENSE','MIT License'),('.gitignore','.env\n.venv/'),('requirements.txt','requests'),('CONTRIBUTING.md','# Contributing')]: (r/n).write_text(c,encoding='utf-8')
    (r/'app.py').write_text("print('ok')\n",encoding='utf-8')
    (r/'tests').mkdir(); (r/'tests'/'test_app.py').write_text('def test_ok(): assert True\n',encoding='utf-8')
    (r/'.github'/'workflows').mkdir(parents=True); (r/'.github'/'workflows'/'tests.yml').write_text('name: tests',encoding='utf-8')
    (r/'.github'/'ISSUE_TEMPLATE').mkdir(parents=True); (r/'.github'/'ISSUE_TEMPLATE'/'bug.md').write_text('# Bug',encoding='utf-8')
    return r
