from scripts.init_db import split_batches


def test_split_batches_on_go_lines():
    sql = "CREATE TABLE A (x INT);\nGO\n  go  \nSELECT 1;\nGO\n"
    assert split_batches(sql) == ["CREATE TABLE A (x INT);", "SELECT 1;"]


def test_go_inside_a_word_is_not_a_separator():
    sql = "SELECT 'GOAL' AS Gol;\nGOTO_LABEL:"
    assert split_batches(sql) == [sql]
