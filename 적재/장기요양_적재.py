"""장기요양 엑셀(시설별 현황)과 평가 API 원본 JSON을 hospital DB에 적재한다.

엑셀은 표준 라이브러리(zipfile, xml)로 읽는다. 평가 JSON은 적재/장기요양_수집.py가 저장한 것이다.
기관코드가 맞지 않는 평가는 이름으로 잇지 않고 센다(짐작 금지).
"""
import datetime as dt
import json
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from db import SQL_DIR, connect, query, target_db_name  # noqa: E402
from 적재.정제 import SIDO_SHORT, hira_sggu_key, mois_sggu_key, mois_sido_code  # noqa: E402

XLSX_DEFAULT = ROOT.parent / "02_데이터" / "01_구현용" / "장기요양_20260610" / "시설별현황.xlsx"
RAW_DIR = ROOT / "결과" / "원본"
LTC_TABLES = ["요양기관유형", "요양기관", "요양기관_정원", "요양기관_인력", "요양기관_평가",
              "요양평가_영역점수", "관심요양기관"]
STAFF_COLS = ["시설장", "사무국장", "사회복지사", "의사_전임", "의사_촉탁", "간호사", "간호조무사",
              "치위생사", "물리치료사", "작업치료사", "요양보호사", "영양사", "기타"]
INSTITUTION_TYPES = ("A01", "A02", "A03", "A04", "A05", "S41")

# 인천 개편 구(옛 서구·중구·동구 → 새 구). 공식 법정동 대응 출처를 확인하지 못해 비어 있다(결과/적재검증.md).
# 출처를 확인하면 {(옛 구 이름, 법정동명): 새 시군구코드}를 여기에 넣고 출처를 주석으로 적는다.
INCHEON_REORG: dict[tuple[str, str], str] = {}

_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_RID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"

# 평가 행에서 영역 점수가 아닌 열. 나머지 열은 영역 점수로 본다.
_META = {"평가구분", "장기요양기관기호", "장기요양기관명", "급여종류", "설립주체", "기관설립주체",
         "관할시도명", "관할시군구명", "평가일자", "평가등급", "최종등급", "평가총점", "평가점수",
         "NO", "연번"}


def _nfc(s) -> str:
    return unicodedata.normalize("NFC", str(s)).strip() if s is not None else ""


def _col_index(ref: str) -> int:
    n = 0
    for ch in ref:
        if not ch.isalpha():
            break
        n = n * 26 + ord(ch.upper()) - 64
    return n - 1


def read_xlsx(path: Path) -> dict[str, list[list[str]]]:
    """시트 이름 → 행 목록(머리줄 포함, 값이 없는 행 제외). 모든 값은 문자열."""
    with zipfile.ZipFile(path) as z:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in z.namelist():
            for _, el in ET.iterparse(z.open("xl/sharedStrings.xml")):
                if el.tag == _NS + "si":
                    shared.append("".join(t.text or "" for t in el.iter(_NS + "t")))
                    el.clear()
        rels = {r.get("Id"): r.get("Target")
                for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
        out: dict[str, list[list[str]]] = {}
        for s in ET.fromstring(z.read("xl/workbook.xml")).find(_NS + "sheets"):
            target = rels[s.get(_RID)]
            target = target.lstrip("/") if target.startswith("/") else "xl/" + target
            rows: list[list[str]] = []
            for _, el in ET.iterparse(z.open(target)):
                if el.tag != _NS + "row":
                    continue
                cells: dict[int, str] = {}
                for c in el.iter(_NS + "c"):
                    t, v = c.get("t"), c.find(_NS + "v")
                    if t == "s" and v is not None:
                        val = shared[int(v.text)]
                    elif t == "inlineStr":
                        val = "".join(x.text or "" for x in c.iter(_NS + "t"))
                    else:
                        val = v.text if v is not None and v.text is not None else ""
                    cells[_col_index(c.get("r"))] = val
                el.clear()
                if not any(cells.values()):
                    continue
                rows.append([cells.get(i, "") for i in range(max(cells) + 1)])
            width = len(rows[0]) if rows else 0
            out[s.get("name")] = [r + [""] * (width - len(r)) for r in rows]
    return out


def _records(rows: list[list[str]]) -> list[dict]:
    head = rows[0]
    return [dict(zip(head, r)) for r in rows[1:]]


def _num(v):
    if v is None or str(v).strip() == "":
        return None
    try:
        return float(str(v).replace(",", ""))
    except ValueError:
        return None


def _date(v):
    s = re.sub(r"\D", "", str(v or ""))
    if len(s) != 8:
        return None
    try:
        return dt.date(int(s[:4]), int(s[4:6]), int(s[6:]))
    except ValueError:
        return None


_KIND = re.compile(r"(\d{4})\s*년\s*(정기|수시)")


def normalize_eval(row: dict, 판: str) -> dict | None:
    """평가 API 행 하나를 표 모양으로 바꾼다. 등급이 A~E가 아니거나 평가구분을 못 읽으면 None."""
    grade = _nfc(row.get("평가등급") if row.get("평가등급") is not None else row.get("최종등급")).upper()
    if grade not in ("A", "B", "C", "D", "E"):
        return None
    m = _KIND.search(_nfc(row.get("평가구분")))
    if not m:
        return None
    total = row.get("평가총점") if "평가총점" in row else row.get("평가점수")
    areas = {}
    for k, v in row.items():
        if k in _META:
            continue
        f = _num(v)
        if f is not None:
            areas[_nfc(k)] = f
    return {
        "기관코드": re.sub(r"\D", "", str(row.get("장기요양기관기호") or "")),
        "평가구분": m.group(2), "평가연도": int(m.group(1)),
        "급여종류": _nfc(row.get("급여종류")),
        "평가일자": _date(row.get("평가일자")),
        "등급": grade, "총점": _num(total),
        "설립주체": _nfc(row.get("설립주체") if row.get("설립주체") is not None else row.get("기관설립주체")) or None,
        "영역점수": areas, "원본판": 판,
    }


def _split_place(addr: str, name_col: str) -> tuple[str, list[str], str]:
    """'시도 시군구 법정동명' 열(비면 상세주소)에서 (시도명, 시군구 후보 토큰들, 법정동명)."""
    tokens = _nfc(name_col).split() or _nfc(addr).split()
    if not tokens:
        return "", [], ""
    return tokens[0], tokens[1:], (tokens[-1] if len(tokens) > 2 and name_col.strip() else "")


def match_sggu(conn, 일반현황_rows: list[list[str]]):
    """기관코드 → (시도코드, 시군구코드)와 실패 목록.

    ① 원본 행정코드(시도코드+시군구코드 5자리) = 시군구.행정기관코드 앞 5자리
    ② 시도명 + 시군구명(우리 표의 '광주동구'처럼 시도 약칭이 붙은 이름 포함)
    ③ 실패. 시도명으로 시도코드를 알면 시도코드만 채운다.
    """
    sggu = query(conn, "SELECT 시군구코드, 시도코드, 시군구명, 행정기관코드 FROM 시군구")
    by_code: dict[str, list[dict]] = {}
    by_name: dict[tuple[str, str], list[dict]] = {}
    for s in sggu:
        if s["행정기관코드"]:
            by_code.setdefault(s["행정기관코드"][:5], []).append(s)
        by_name.setdefault((s["시도코드"], hira_sggu_key(SIDO_SHORT[s["시도코드"]], s["시군구명"])), []).append(s)
    by_sggu = {s["시군구코드"]: s for s in sggu}

    result: dict[str, tuple] = {}
    fails: list[dict] = []
    for r in _records(일반현황_rows):
        code = _nfc(r["장기요양기관코드"])
        raw5 = _nfc(r["시도코드"]) + _nfc(r["시군구코드"]) if r["시도코드"] and r["시군구코드"] else ""
        sido_name, cand, dong = _split_place(r.get("기관별 상세주소", ""), r.get("시도 시군구 법정동명", ""))
        sgg_text_options = [" ".join(cand[:2]), cand[0]] if cand else []
        if sido_name.startswith("세종"):
            sgg_text_options.append("")  # mois_sggu_key("")는 세종
        hit = None
        hits = by_code.get(raw5, []) if raw5 else []
        if len(hits) == 1:
            hit = hits[0]
        if hit is None and sido_name:
            for opt in sgg_text_options:
                try:
                    sido_code = mois_sido_code(sido_name, opt)
                except KeyError:
                    break
                found = by_name.get((sido_code, mois_sggu_key(opt)), [])
                if len(found) == 1:
                    hit = found[0]
                    break
        if hit is None and sido_name.startswith("인천") and cand:
            new = INCHEON_REORG.get((cand[0], dong))
            if new:
                hit = by_sggu.get(new)
        if hit is not None:
            result[code] = (hit["시도코드"], hit["시군구코드"])
            continue
        sido_code = None
        if sido_name:
            try:
                sido_code = mois_sido_code(sido_name, " ".join(cand[:1]))
            except KeyError:
                sido_code = None
        result[code] = (sido_code, None)
        fails.append({"기관코드": code, "기관명": _nfc(r["장기요양기관이름"]), "시도명": sido_name,
                      "시군구": " ".join(cand[:2]), "원본행정코드": raw5, "시도코드": sido_code})
    return result, fails


def ensure_ltc_schema(conn) -> list[str]:
    """01_DDL.sql의 장기요양 표와 인구.고령인구수가 없으면 만든다(이미 있으면 아무것도 하지 않는다)."""
    done = []
    existing = {r["t"] for r in query(
        conn, "SELECT table_name AS t FROM information_schema.tables WHERE table_schema=DATABASE()")}
    text = (SQL_DIR / "01_DDL.sql").read_text(encoding="utf-8")
    for m in re.finditer(r"CREATE TABLE (\S+) \(.*?\n\) ENGINE[^;\n]*;", text, flags=re.S):
        if m.group(1) in LTC_TABLES and m.group(1) not in existing:
            with conn.cursor() as cur:
                cur.execute(m.group(0).rstrip(";"))
            done.append(m.group(1))
    has = query(conn, "SELECT 1 FROM information_schema.columns WHERE table_schema=DATABASE() "
                      "AND table_name='인구' AND column_name='고령인구수'")
    if not has:
        with conn.cursor() as cur:
            cur.execute("ALTER TABLE 인구 ADD COLUMN 고령인구수 INT NULL AFTER 세대수, "
                        "ADD CONSTRAINT chk_인구_고령인구수 CHECK (고령인구수 >= 0)")
        done.append("인구.고령인구수")
    if not query(conn, "SELECT 1 FROM 요양기관유형 LIMIT 1"):
        code = (SQL_DIR / "02_코드입력.sql").read_text(encoding="utf-8")
        m = re.search(r"INSERT INTO 요양기관유형.*?;\n", code, flags=re.S)
        with conn.cursor() as cur:
            cur.execute(m.group(0).strip().rstrip(";"))
        done.append("요양기관유형 행")
    conn.commit()
    return done


def _bulk(cur, table: str, cols: list[str], rows: list, batch: int = 5000) -> int:
    sql = f"INSERT INTO `{table}` ({','.join('`'+c+'`' for c in cols)}) VALUES ({','.join(['%s']*len(cols))})"
    for i in range(0, len(rows), batch):
        cur.executemany(sql, rows[i:i + batch])
    return len(rows)


def read_eval_files(raw_dir: Path) -> list[tuple[str, list[dict]]]:
    """(판, 행 목록)을 판 날짜 오름차순으로."""
    out = []
    for p in sorted(Path(raw_dir).glob("장기요양평가_*.json")):
        판 = p.stem.split("_", 1)[1]
        out.append((판, json.loads(p.read_text(encoding="utf-8"))))
    return sorted(out, key=lambda t: t[0])


def load_ltc(conn, xlsx_path: Path, raw_dir: Path) -> dict:
    """장기요양 표를 비우고 다시 넣는다. 적재 검증에 쓸 수치를 돌려준다."""
    if not query(conn, "SELECT 1 FROM 시군구 WHERE 행정기관코드 IS NOT NULL LIMIT 1"):
        print("경고: 시군구.행정기관코드가 모두 비어 있다(인구 수집 전). 행정코드 대응 없이 이름으로만 시군구를 붙인다.",
              file=sys.stderr, flush=True)
    sheets = read_xlsx(Path(xlsx_path))
    general = _records(sheets["일반현황"])
    stat = {}

    types = {r["유형코드"]: r["입소여부"] for r in query(conn, "SELECT 유형코드, 입소여부 FROM 요양기관유형")}
    match, fails = match_sggu(conn, sheets["일반현황"])

    # 관심요양기관은 요양기관 삭제 때 CASCADE로 사라지므로 미리 복사해 둔다.
    saved_fav = query(conn, "SELECT 사용자번호, 기관코드, 등록일, 메모 FROM 관심요양기관")

    inst_rows, zip6, zip_other = [], [], []
    for r in general:
        code = _nfc(r["장기요양기관코드"])
        z = _nfc(r["우편번호"])
        if len(z) == 6:
            zip6.append((code, z))
            z = None
        elif len(z) != 5:
            zip_other.append((code, z))
            z = None
        sido, sg = match[code]
        _, cand, dong = _split_place(r.get("기관별 상세주소", ""), r.get("시도 시군구 법정동명", ""))
        raw5 = _nfc(r["시도코드"]) + _nfc(r["시군구코드"]) if r["시도코드"] and r["시군구코드"] else None
        inst_rows.append((code, _nfc(r["장기요양기관이름"]), sido, sg, raw5, dong or None,
                          _nfc(r["기관별 상세주소"]) or None, z,
                          _date(r["지정일자"]), _date(r["설치신고일자"]), None))
    null_dates = sum(1 for x in inst_rows if x[8] is None or x[9] is None)

    cap_rows, cap_skipped, unknown_types = [], 0, Counter()
    codes = {x[0] for x in inst_rows}
    cap_orphan = 0
    for r in _records(sheets["입소인원"]):
        code, t = _nfc(r["장기요양기관코드"]), _nfc(r["기관유형코드"])
        if code not in codes:
            cap_orphan += 1
            continue
        if t not in types:
            unknown_types[t] += 1
            continue
        if _nfc(r["정원"]) == "":
            cap_skipped += 1
            continue
        cap_rows.append((code, t, int(float(r["정원"]))))
    staff_rows, staff_orphan = [], 0
    for r in _records(sheets["인력현황"]):
        code, t = _nfc(r["장기요양기관코드"]), _nfc(r["기관유형코드"])
        if code not in codes:
            staff_orphan += 1
            continue
        if t not in types:
            unknown_types[t] += 1
            continue
        staff_rows.append((code, t) + tuple(int(float(r[c] or 0)) for c in STAFF_COLS))

    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM 요양평가_영역점수")
            cur.execute("DELETE FROM 요양기관_평가")
            cur.execute("DELETE FROM 요양기관_정원")
            cur.execute("DELETE FROM 요양기관_인력")
            cur.execute("DELETE FROM 관심요양기관")
            cur.execute("DELETE FROM 요양기관")
            _bulk(cur, "요양기관", ["기관코드", "기관명", "시도코드", "시군구코드", "원본행정코드", "법정동명",
                                   "주소", "우편번호", "지정일자", "설치신고일자", "설립주체"], inst_rows)
            _bulk(cur, "요양기관_정원", ["기관코드", "유형코드", "정원"], cap_rows)
            _bulk(cur, "요양기관_인력", ["기관코드", "유형코드"] + STAFF_COLS, staff_rows)
        # 여기서 commit하지 않는다. 평가 단계가 실패하면 삭제까지 되돌려 관심요양기관을 잃지 않는다

        # 평가: 판 오름차순으로 읽어 같은 키는 나중 판이 이긴다.
        chosen: dict[tuple, dict] = {}
        n_in, no_inst, bad_grade = Counter(), Counter(), Counter()
        no_inst_year = Counter()
        overlap = conflict = 0
        examples = []
        for 판, rows in read_eval_files(raw_dir):
            for raw in rows:
                n_in[판] += 1
                e = normalize_eval(raw, 판)
                if e is None:
                    bad_grade[판] += 1
                    continue
                if e["기관코드"] not in codes:
                    no_inst[판] += 1
                    no_inst_year[(판, e['평가구분'], e['평가연도'])] += 1
                    continue
                k = (e["기관코드"], e["평가구분"], e["평가연도"], e["급여종류"])
                old = chosen.get(k)
                if old is not None:
                    overlap += 1
                    if (old["등급"], old["총점"], old["평가일자"]) != (e["등급"], e["총점"], e["평가일자"]):
                        conflict += 1
                        if len(examples) < 5:
                            examples.append((k, old["원본판"], old["등급"], 판, e["등급"]))
                chosen[k] = e
        ev_rows, area_rows = [], []
        for k, e in chosen.items():
            ev_rows.append(k + (e["평가일자"], e["등급"], e["총점"], e["원본판"]))
            for name, score in e["영역점수"].items():
                area_rows.append(k + (name, score))
        latest_owner: dict[str, tuple] = {}
        for k, e in chosen.items():
            if e["설립주체"]:
                cur_best = latest_owner.get(k[0])
                rank = (e["평가연도"], e["평가일자"] or dt.date.min, e["원본판"])
                if cur_best is None or rank > cur_best[0]:
                    latest_owner[k[0]] = (rank, e["설립주체"])
        with conn.cursor() as cur:
            _bulk(cur, "요양기관_평가", ["기관코드", "평가구분", "평가연도", "급여종류", "평가일자", "등급",
                                       "총점", "원본판"], ev_rows)
            _bulk(cur, "요양평가_영역점수", ["기관코드", "평가구분", "평가연도", "급여종류", "영역명", "점수"],
                  area_rows)
            cur.executemany("UPDATE 요양기관 SET 설립주체=%s WHERE 기관코드=%s",
                            [(v[1], c) for c, v in latest_owner.items()])
            restored = 0
            for f in saved_fav:
                if f["기관코드"] in codes:
                    cur.execute("INSERT INTO 관심요양기관 (사용자번호, 기관코드, 등록일, 메모) "
                                "VALUES (%s,%s,%s,%s)", (f["사용자번호"], f["기관코드"], f["등록일"], f["메모"]))
                    restored += 1
        conn.commit()
    except Exception:
        conn.rollback()
        raise

    inst_codes = set()
    cap_by_inst = Counter()
    for code, t, n in cap_rows:
        if types[t]:
            inst_codes.add(code)
            cap_by_inst[code] += n
    fail_regions = Counter(f"{f['시도명'] or '시도 없음'} {f['시군구']}".strip() for f in fails)
    stat.update({
        "기관수": len(inst_rows), "입소기관수": len(inst_codes), "정원행수": len(cap_rows),
        "인력행수": len(staff_rows), "평가행수": len(ev_rows), "영역점수행수": len(area_rows),
        "시군구실패수": len(fails), "시군구실패_지역": fail_regions, "시군구실패_목록": fails,
        "평가_기관없음수": dict(no_inst), "평가_기관없음_판연도": dict(no_inst_year), "판충돌수": conflict, "판겹침수": overlap, "충돌예시": examples,
        "정원0기관수": sum(1 for c in inst_codes if cap_by_inst[c] == 0),
        "평가_원본행수": dict(n_in), "평가_등급무효수": dict(bad_grade),
        "우편번호_6자리": zip6, "우편번호_기타": zip_other, "정원_빈값_제외행수": cap_skipped,
        "입소인원_기관없음": cap_orphan, "인력_기관없음": staff_orphan, "알수없는유형": dict(unknown_types),
        "날짜_NULL기관수": null_dates, "관심요양기관_복원수": restored,
        "시군구_채움수": sum(1 for v in match.values() if v[1]),
    })
    return stat


SECTION = "## 장기요양 (엑셀 2026-06-10, 평가 API 5판)"


def _table(head: list[str], rows: list[list]) -> list[str]:
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return out + [""]


def verification_lines(conn, st: dict) -> list[str]:
    """결과/적재검증.md 장기요양 절(설계 5.5 목록). 모든 값은 DB와 load_ltc 반환값에서 센 것이다."""
    one = lambda sql: list(query(conn, sql)[0].values())[0]
    L = [SECTION, ""]
    L += _table(["표", "행 수"], [[t, f"{one(f'SELECT COUNT(*) FROM {t}'):,}"] for t in LTC_TABLES])
    inst = st["입소기관수"]
    matched_inst = one("SELECT COUNT(DISTINCT p.기관코드) FROM 요양기관_정원 p JOIN 요양기관유형 t USING (유형코드) "
                       "JOIN 요양기관 k USING (기관코드) WHERE t.입소여부=1 AND k.시군구코드 IS NOT NULL")
    L += [f"- 입소시설(A01~A05, S41) 기관 {inst:,}곳, 입소 정원 합 "
          f"{one('SELECT SUM(p.정원) FROM 요양기관_정원 p JOIN 요양기관유형 t USING (유형코드) WHERE t.입소여부=1'):,}명",
          f"- 시군구가 붙은 기관 {st['시군구_채움수']:,}곳 / 전체 {st['기관수']:,}곳, 입소시설 {matched_inst:,}곳 / {inst:,}곳 "
          f"({matched_inst / inst * 100:.1f}%)",
          f"- 시군구 대응 실패 {st['시군구실패수']:,}곳(시도코드는 이름으로 채움). 입소시설 중 실패 "
          f"{inst - matched_inst:,}곳. 짐작으로 붙이지 않았다. 기관 목록은 DB에서 `시군구코드 IS NULL`로 찾는다.", ""]
    reg = Counter((f["시도명"] or "시도 없음") + (" " + f["시군구"].split()[0] if f["시군구"] else "")
                  for f in st["시군구실패_목록"])
    L += ["### 시군구 대응 실패 지역", ""]
    L += _table(["지역(원본 시도·시군구)", "기관 수"], [[k.strip(), v] for k, v in sorted(reg.items(), key=lambda kv: -kv[1])])

    L += ["### 평가 원본과 기관코드 불일치", ""]
    eds = sorted(st["평가_원본행수"])
    L += _table(["판", "원본 행", "등급이 A~E가 아니어서 뺀 행", "기관코드가 요양기관에 없어 뺀 행"],
                [[e, f"{st['평가_원본행수'][e]:,}", st["평가_등급무효수"].get(e, 0),
                  f"{st['평가_기관없음수'].get(e, 0):,}"] for e in eds]
                + [["합계", f"{sum(st['평가_원본행수'].values()):,}", sum(st["평가_등급무효수"].values()),
                    f"{sum(st['평가_기관없음수'].values()):,}"]])
    L += ["판과 평가연도별 기관코드 불일치(설계 5.1 비교용, 2025년 정기평가는 20260625판):", ""]
    L += _table(["판", "평가구분", "평가연도", "기관코드 없음 행"],
                [[a, b, c, f"{n:,}"] for (a, b, c), n in sorted(st["평가_기관없음_판연도"].items())])

    L += [f"- 판 사이 겹침 {st['판겹침수']:,}건, 이 중 등급·총점·평가일자가 다른 충돌 {st['판충돌수']}건(최신 판 값을 썼다). 충돌 예:", ""]
    L += _table(["기관코드", "평가구분", "평가연도", "급여종류", "옛 판", "옛 등급", "새 판", "새 등급"],
                [[k[0], k[1], k[2], k[3], a, b, c, d] for k, a, b, c, d in st["충돌예시"]])

    L += ["### 이상 행 목록(DB와 엑셀에서 만든 것)", ""]
    def listing(title, sql):
        rows = query(conn, sql)
        L.append(f"{title}: {len(rows)}곳")
        L.append("")
        L.extend(_table(["기관코드", "기관명", "원본행정코드", "주소"],
                        [[r["기관코드"], r["기관명"], r["원본행정코드"] or "-", r["주소"] or "-"] for r in rows]))
    cols = "SELECT 기관코드, 기관명, 원본행정코드, 주소 FROM 요양기관 WHERE "
    listing("시도코드가 빈 기관", cols + "시도코드 IS NULL ORDER BY 기관코드")
    listing("옛 전북 코드(원본 시도코드 45) 기관", cols + "원본행정코드 LIKE '45%' ORDER BY 기관코드")
    listing("주소가 빈 기관", cols + "주소 IS NULL ORDER BY 기관코드")
    listing("입소시설인데 입소 정원 합이 0인 기관",
            "SELECT k.기관코드, k.기관명, k.원본행정코드, k.주소 FROM 요양기관 k JOIN 요양기관_정원 p USING (기관코드) "
            "JOIN 요양기관유형 t USING (유형코드) WHERE t.입소여부=1 GROUP BY k.기관코드, k.기관명, k.원본행정코드, k.주소 "
            "HAVING SUM(p.정원)=0 ORDER BY k.기관코드")
    L += [f"우편번호 6자리 {len(st['우편번호_6자리'])}행은 CHAR(5)에 맞지 않아 NULL로 적재했다. 그 밖에 5자리가 아닌 값 "
          f"{len(st['우편번호_기타'])}행(빈 값)도 NULL이다. 6자리 목록:", ""]
    z = st["우편번호_6자리"]
    L += _table(["기관코드", "우편번호", "기관코드", "우편번호"],
                [[*z[i], *(z[i + 1] if i + 1 < len(z) else ("", ""))] for i in range(0, len(z), 2)])

    L += [f"- 날짜가 비어 NOT NULL 열에 못 넣은 기관 {st['날짜_NULL기관수']}곳",
          f"- 정원 값이 비어 적재하지 않은 입소인원 행 {st['정원_빈값_제외행수']}",
          f"- 기관이 요양기관에 없는 입소인원 행 {st['입소인원_기관없음']}, 인력현황 행 {st['인력_기관없음']}, "
          f"요양기관유형에 없는 유형코드 {len(st['알수없는유형'])}종",
          f"- 설립주체가 빈 기관(평가가 없거나 평가에 값이 없음) {one('SELECT COUNT(*) FROM 요양기관 WHERE 설립주체 IS NULL'):,}곳"]
    dem = query(conn, "SELECT p.기관코드, SUM(CASE WHEN LEFT(p.유형코드,1) IN ('G','M') THEN p.정원 ELSE 0 END) d, "
                      "SUM(CASE WHEN t.입소여부=1 THEN p.정원 ELSE 0 END) m FROM 요양기관_정원 p "
                      "JOIN 요양기관유형 t USING (유형코드) GROUP BY p.기관코드 HAVING d > 0")
    zero = sum(1 for r in dem if r["m"] == 0)
    gt = sum(1 for r in dem if r["m"] > 0 and r["d"] > r["m"])
    L += [f"- 치매전담실(G·M) 정원이 있는 기관 {len(dem)}곳 중 입소 정원이 치매전담실 정원보다 작은 기관이 {zero + gt}곳이다"
          f"(입소 정원 0 {zero}곳, 0보다 크지만 작은 {gt}곳). 이 기관들은 치매전담실이 입소 정원 밖에 더해진 값으로 보여 "
          "치매전담실을 입소 정원 합에서 빼는 규칙이 정원을 적게 셀 수 있다. 항상 입소 정원 안에 들어 있다고 볼 수 없어 "
          "이중 집계 여부를 확정하지 못했다. 규칙은 그대로다.",
          "- 인천 개편 구(옛 서구·중구·동구): 법정동을 새 구(영종구·제물포구·서해구·검단구)에 대응시키는 공식 출처를 "
          "인천시 안내 페이지와 법령 검색에서 찾지 못했다(구 단위 개편 설명만 있고 법정동 목록이 없었다). "
          "그래서 이 기관들의 시군구는 확인하지 못했다. NULL로 두었다(위 지역 표)."]
    return L


def write_verification(lines: list[str], path: Path | None = None) -> None:
    """적재검증.md에서 기존 장기요양 절을 지우고 끝에 붙인다."""
    path = path or ROOT / "결과" / "적재검증.md"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    if SECTION in text:
        head, _, tail = text.partition("\n" + SECTION)
        nxt = tail.find("\n## ")
        text = head + (tail[nxt:] if nxt >= 0 else "")
    path.write_text(text.rstrip("\n") + "\n\n" + "\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    conn = connect(target_db_name())
    try:
        made = ensure_ltc_schema(conn)
        if made:
            print("만든 것:", made)
        st = load_ltc(conn, XLSX_DEFAULT, RAW_DIR)
        lines = verification_lines(conn, st)
    finally:
        conn.close()
    write_verification(lines)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
