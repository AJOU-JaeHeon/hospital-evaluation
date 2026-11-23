from 앱.질의 import list_users


def test_list_users_reads_from_db(sample_db):
    rows = list_users(sample_db)
    assert rows == [{"사용자번호": 1, "이름": "시험사용자", "시도명": "서울", "시군구명": "종로구"}]


def test_list_users_empty(schema_db):
    assert list_users(schema_db) == []
