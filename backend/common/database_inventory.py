"""Read expected object names from the repository installation scripts."""

import re
from pathlib import Path

from django.conf import settings

from common.sql_scripts import split_install_script


def expected_objects():
    root = Path(settings.BASE_DIR).parent / "sql"
    expected = {"tables": set(), "procedures": set(), "triggers": set()}
    patterns = {
        "tables": r"CREATE TABLE(?: IF NOT EXISTS)?\s+`?(\w+)",
        "procedures": r"CREATE PROCEDURE\s+`?(\w+)",
        "triggers": r"CREATE TRIGGER\s+`?(\w+)",
    }
    for path in [root / "schema.sql", *sorted((root / "backend").glob("*.sql"))]:
        for statement in split_install_script(path.read_text(encoding="utf-8")):
            for kind, pattern in patterns.items():
                match = re.match(pattern, statement, re.I)
                if match:
                    expected[kind].add(match[1])
    return expected


def missing_objects(cursor, database, strict=False):
    expected = expected_objects()
    queries = {
        "tables": "SELECT table_name FROM information_schema.tables WHERE table_schema=%s AND table_type='BASE TABLE'",
        "procedures": "SELECT routine_name FROM information_schema.routines WHERE routine_schema=%s AND routine_type='PROCEDURE'",
        "triggers": "SELECT trigger_name FROM information_schema.triggers WHERE trigger_schema=%s",
    }
    missing = {}
    for kind in ("tables", "procedures", "triggers") if strict else ("tables", "procedures"):
        cursor.execute(queries[kind], [database])
        absent = sorted(expected[kind] - {row[0] for row in cursor.fetchall()})
        if absent:
            missing[kind] = absent
    return missing
