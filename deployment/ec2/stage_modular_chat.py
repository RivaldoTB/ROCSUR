"""Stage a private n8n import and consistent rollback snapshot on EC2."""
import json
import sqlite3
import sys
from pathlib import Path

from modular_chat import AI_BRANCH, BRANCHES, MAIN_ID, add_gemini, build


def stage(database, directory, gemini_only=False):
    directory.mkdir(mode=0o700)
    database = database.resolve()
    with sqlite3.connect(database.as_uri() + '?mode=ro', uri=True) as conn:
        conn.row_factory = sqlite3.Row
        original = conn.execute(
            'SELECT id, name, nodes, connections, settings FROM workflow_entity WHERE id=? AND active=1',
            (MAIN_ID,),
        ).fetchone()
        if original is None:
            raise RuntimeError('The active ROCSUR workflow is missing')
        owners = conn.execute(
            'SELECT projectId FROM shared_workflow WHERE workflowId=? AND role=?',
            (MAIN_ID, 'workflow:owner'),
        ).fetchall()
        if len(owners) != 1:
            raise RuntimeError('Expected one owner project')
        for wid, _, _ in ((AI_BRANCH,) if gemini_only else (*BRANCHES, AI_BRANCH)):
            if conn.execute('SELECT 1 FROM workflow_entity WHERE id=?', (wid,)).fetchone():
                raise RuntimeError('A target sub-workflow already exists')
        existing = dict(original)
        for key in ('nodes', 'settings', 'connections'):
            existing[key] = json.loads(existing[key])
        workflows = add_gemini(existing) if gemini_only else build(existing)
        with sqlite3.connect(directory / 'before.sqlite') as backup:
            conn.backup(backup)
    (directory / 'workflows.json').write_text(json.dumps(workflows, ensure_ascii=False), encoding='utf8')
    (directory / 'project.txt').write_text(owners[0]['projectId'], encoding='utf8')


if __name__ == '__main__':
    stage(Path(sys.argv[1]), Path(sys.argv[2]), '--gemini-only' in sys.argv[3:])
