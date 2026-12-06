"""MySQL에 실제 생성된 테이블과 제약에서 물리 관계도를 만든다."""
from collections import defaultdict
from html import escape

from graphviz import Digraph

from db import ROOT, connect, query


def diagram(conn):
    columns = defaultdict(list)
    for row in query(conn, """SELECT c.TABLE_NAME AS 이름, c.COLUMN_NAME AS 열, c.COLUMN_TYPE AS 자료형,
                                    c.IS_NULLABLE AS 널, c.COLUMN_KEY AS 종류
                             FROM information_schema.COLUMNS c
                             JOIN information_schema.TABLES t USING (TABLE_SCHEMA, TABLE_NAME)
                             WHERE c.TABLE_SCHEMA = DATABASE() AND t.TABLE_TYPE = 'BASE TABLE'
                             ORDER BY c.TABLE_NAME, c.ORDINAL_POSITION"""):
        columns[row["이름"]].append(row)
    constraints = defaultdict(list)
    for row in query(conn, """SELECT TABLE_NAME AS 자식, REFERENCED_TABLE_NAME AS 부모, CONSTRAINT_NAME AS 이름,
                                    COLUMN_NAME AS 열, REFERENCED_COLUMN_NAME AS 참조열
                             FROM information_schema.KEY_COLUMN_USAGE
                             WHERE TABLE_SCHEMA = DATABASE() AND REFERENCED_TABLE_SCHEMA = DATABASE()
                             ORDER BY TABLE_NAME, CONSTRAINT_NAME, ORDINAL_POSITION"""):
        constraints[row["자식"], row["부모"], row["이름"]].append((row["열"], row["참조열"]))
    foreign = {(child, column) for (child, _, _), parts in constraints.items() for column, _ in parts}

    graph = Digraph("hospital_physical", format="svg")
    font = "Apple SD Gothic Neo"
    graph.attr(rankdir="LR", nodesep="0.3", ranksep="1.0", bgcolor="white",
               labelloc="t", label="병원평가 · MySQL 물리 관계도\n기본키(PK) · 외래키(FK) · 고유열(UK)",
               fontname=font, fontsize="24")
    graph.attr("node", shape="plain", fontname=font, fontsize="10")
    graph.attr("edge", fontname=font, fontsize="8", color="#8796a7", arrowsize="0.55")
    for name, rows in columns.items():
        header = f'<TR><TD COLSPAN="3" BGCOLOR="#dbeaf8"><B>{escape(name)}</B></TD></TR>'
        contents = []
        for row in rows:
            key = "PK" if row["종류"] == "PRI" else "UK" if row["종류"] == "UNI" else ""
            if (name, row["열"]) in foreign:
                key = (key + " FK").strip()
            field = escape(row["열"])
            datatype = escape(row["자료형"]) + (" NULL" if row["널"] == "YES" else "")
            contents.append(f'<TR><TD>{key}</TD><TD ALIGN="LEFT">{field}</TD><TD ALIGN="LEFT">{datatype}</TD></TR>')
        label = '<<TABLE BORDER="1" COLOR="#9aadc4" CELLBORDER="0" CELLSPACING="0" CELLPADDING="4">'
        graph.node(name, label=label + header + "".join(contents) + "</TABLE>>")
    for (child, parent, name), parts in constraints.items():
        mapped = ", ".join(f"{column} → {target}" for column, target in parts)
        graph.edge(child, parent, tooltip=f"{name} · {mapped}")
    return graph, len(columns), len(constraints)


def main():
    with connect() as conn:
        graph, tables, keys = diagram(conn)
    output = ROOT / "결과" / "물리관계도.svg"
    output.write_bytes(graph.pipe())
    print(f"테이블 {tables}개, 외래키 {keys}개 · {output.name}")


if __name__ == "__main__":
    main()
