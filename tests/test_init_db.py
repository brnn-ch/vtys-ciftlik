import re

from scripts.init_db import SQL_DIR, split_batches, sql_files


def test_every_sql_file_is_in_the_setup():
    expected = {p for p in SQL_DIR.rglob("*.sql") if p.parent.name != "demo"}
    assert set(sql_files()) == expected
    assert len(sql_files()) == len(expected)


def test_tables_come_after_the_tables_they_reference():
    created = set()
    for path in sql_files():
        if path.parent.name != "tablolar":
            continue
        sql = path.read_text(encoding="utf-8")
        for table in re.findall(r"CREATE TABLE (\w+)", sql):
            assert path.stem.split("_")[1] == table
            assert set(re.findall(r"REFERENCES (\w+)", sql)) <= created
            created.add(table)
    assert len(created) == 10


def test_split_batches_on_go_lines():
    sql = "CREATE TABLE A (x INT);\nGO\n  go  \nSELECT 1;\nGO\n"
    assert split_batches(sql) == ["CREATE TABLE A (x INT);", "SELECT 1;"]


def test_go_inside_a_word_is_not_a_separator():
    sql = "SELECT 'GOAL' AS Gol;\nGOTO_LABEL:"
    assert split_batches(sql) == [sql]
