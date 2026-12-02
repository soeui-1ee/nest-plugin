#!/usr/bin/env python3
"""Nest ledger builder: merge normalized bank/card rows into the Nest "ledger" doc and categorize them.

Usage:
  python3 -I nest_ledger.py merge <current.json | -> <new_rows.json> <out.json>
  python3 -I nest_ledger.py recat <current.json> <out.json>          # re-apply rules only
  python3 -I nest_ledger.py check <new_rows.json>                     # validate rows, print a summary

current.json  the ledger doc as read from the artifact db (a {"data": {...}} wrapper is fine), or "-" for a new ledger.
new_rows.json {"accounts": {"H": "하나은행 (입출금)", ...},
               "rows": [{"date": "2026-11-03 14:22", "acct": "H", "type": "체크카드", "memo": "스타벅스", "amount": -5600}, ...],
               "category": {"<row index>": "식비·카페"}}   # optional: categories Claude decided for specific rows
  amount: KRW, negative = money out, positive = money in. date: "YYYY-MM-DD HH:MM" (time optional).

Doc shape (what the Nest page reads):
  {asOf, builtAt, accounts{code: label}, tx[[id, datetime, acct, type, memo, amount, category]],
   over{id: category} (edits made on the page), notes{id: text}, rules[[regex, category]] (user rules), note}

Replace policy: for every account in the new file, existing rows of that account inside the file's date range
are dropped and replaced by the file's rows (a newer export of the same period wins; older months stay).
"""
import json, sys, re, hashlib, datetime

# Default rules: (regex on memo or type, category). First match wins; user rules (doc.rules) are checked before these.
# Categories must exist in the page's LG_GROUPS (or start with "제외:" / "일회성:").
DEFAULT_RULES = [
    # not real spending / income
    (r"카드\s?대금|카드결제|(현대|신한|삼성|국민|KB|롯데|하나|우리|비씨|BC|농협|NH)카드$", "카드대금"),
    (r"증권|투자|주식|CMA", "제외:증권 계좌 이체"),
    (r"^내계좌|본인계좌|계좌이동|자동이체\(본인\)|오픈뱅킹", "제외:내 계좌 간 이체"),
    # fixed monthly costs
    (r"관리비|아파트|도시가스|가스요금|전기요금|한전|수도|난방", "관리비·공과금"),
    (r"SKT|SK텔레콤|KT\b|케이티|LG\s?U\+|LGU|엘지유플러스|알뜰폰|인터넷|통신", "통신·인터넷"),
    (r"넷플릭스|NETFLIX|유튜브|YOUTUBE|스포티파이|SPOTIFY|멜론|디즈니|DISNEY|티빙|TVING|웨이브|쿠팡와우|와우멤버십|APPLE\.COM|애플|구글플레이|GOOGLE|ChatGPT|OPENAI|ANTHROPIC|CLAUDE|네이버플러스", "구독·서비스"),
    (r"보험|생명|화재|손해|손보|메리츠|삼성생명|한화생명|교보|DB손해|현대해상|AIA|라이나", "보험"),
    (r"국민연금|건강보험|국민건강", "국민연금·건강보험"),
    (r"대출이자|이자상환|원리금|대출상환|주택담보|전세자금", "대출이자·상환"),
    # tax
    (r"재산세|종부세|종합부동산", "재산세·종부세"),
    (r"종합소득세|종소세", "종소세"),
    (r"자동차세", "자동차세"),
    (r"국세|지방세|위택스|홈택스|ETAX|세무서", "세금 기타비용"),
    # everyday spending
    (r"스타벅스|STARBUCKS|커피|카페|투썸|이디야|메가커피|컴포즈|빽다방|폴바셋|블루보틀|배스킨|던킨|베이커리|파리바게뜨|뚜레쥬르", "식비·카페"),
    (r"배달의민족|배민|요기요|쿠팡이츠|맥도날드|버거킹|롯데리아|KFC|식당|김밥|치킨|피자|분식|한식|일식|중식|레스토랑", "식비·카페"),
    (r"이마트|홈플러스|롯데마트|코스트코|COSTCO|트레이더스|마켓컬리|컬리|오아시스|SSG|GS25|CU\b|씨유|세븐일레븐|이마트24|다이소|올리브영|하나로마트|농협|슈퍼|마트", "장보기·생활"),
    (r"쿠팡|COUPANG|11번가|G마켓|지마켓|옥션|무신사|29CM|W컨셉|네이버페이|NAVERPAY|카카오페이|무신사|ZARA|유니클로|자라", "쇼핑"),
    (r"택시|카카오T|티머니|교통|지하철|버스|코레일|KTX|SRT|주유|GS칼텍스|SK에너지|S-OIL|에쓰오일|현대오일|주차|하이패스|도로공사", "교통"),
    (r"CGV|메가박스|롯데시네마|영화|서점|교보문고|예스24|YES24|알라딘|공연|티켓|인터파크", "문화"),
    (r"병원|의원|약국|치과|한의원|안과|피부과|소아과|내과|정형외과|검진|메디", "의료"),
    (r"호텔|HOTEL|에어비앤비|AIRBNB|야놀자|여기어때|대한항공|아시아나|제주항공|진에어|티웨이|항공|AGODA|아고다|BOOKING|여행", "여행·숙박·여가"),
    (r"헬스|피트니스|필라테스|요가|골프|미용실|헤어|네일|PT", "운동·미용"),
    (r"학원|교습|과외|학습지|어학|영어|수학", "교육기타"),
    (r"학교|급식|스쿨|SCHOOL", "학교지원"),
    (r"축의|부의|조의|결혼|장례", "축의/부의"),
    (r"선물", "선물"),
    (r"후원|기부|모금|교회|성당|헌금", "후원·모임"),
    (r"수수료", "수수료"),
]
INCOME_RULES = [
    (r"급여|월급|SALARY|PAYROLL", "급여"),
    (r"상여|보너스|성과급", "상여금"),
    (r"월세|임대료|임대", "임대수입"),
    (r"이자|배당|결산", "배당·이자수익"),
]

KST = datetime.timezone(datetime.timedelta(hours=9))
MASK = re.compile(r"\d{10,}")  # account / card numbers → ****1234


def load(path):
    if path == "-":
        return {}
    d = json.load(open(path, encoding="utf-8"))
    return d.get("data", d) if isinstance(d, dict) else {}


def norm_date(s):
    s = str(s).strip().replace(".", "-").replace("/", "-")
    m = re.match(r"(\d{4})-(\d{1,2})-(\d{1,2})(?:[ T](\d{1,2}):(\d{2}))?", s)
    if not m:
        raise ValueError(f"bad date: {s!r}")
    y, mo, d, h, mi = m.groups()
    return f"{y}-{int(mo):02d}-{int(d):02d} {int(h or 0):02d}:{mi or '00'}"


def categorize(memo, typ, amt, user_rules):
    hit = lambda pat: any(re.search(pat, t, re.I) for t in (memo, typ) if t)
    for pat, cat in user_rules:
        try:
            if hit(pat):
                return cat
        except re.error:
            continue
    for pat, cat in (DEFAULT_RULES if amt < 0 else INCOME_RULES + DEFAULT_RULES[:3]):
        if hit(pat):
            return cat
    return "기타 지출" if amt < 0 else "기타 입금"


def recat(doc):
    rules = doc.get("rules") or []
    for x in doc.get("tx", []):
        if x[2] == "X" and len(x) > 6 and x[6]:
            continue  # manual rows keep the category they were entered with
        x[6] = categorize(x[4], x[3], x[5], rules)
    return doc


def validate(new):
    rows = new.get("rows") or []
    if not rows:
        sys.exit("no rows")
    accts = set(new.get("accounts") or {})
    out = []
    for i, r in enumerate(rows):
        try:
            a = str(r["acct"]).strip()
            if not re.fullmatch(r"[A-Z]{1,2}", a):
                raise ValueError(f"acct must be 1–2 capital letters, got {a!r}")
            amt = r["amount"]
            amt = int(round(float(str(amt).replace(",", ""))))
            if amt == 0:
                continue
            out.append((i, norm_date(r["date"]), a, str(r.get("type") or "").strip()[:20],
                        MASK.sub(lambda m: "****" + m.group()[-4:], str(r.get("memo") or "").strip())[:80], amt))
        except Exception as e:
            sys.exit(f"row {i}: {e} → {r}")
    missing = {a for _, _, a, *_ in out} - accts
    return out, missing


def merge(cur, new):
    rows, missing = validate(new)
    doc = dict(cur)
    doc.setdefault("tx", []); doc.setdefault("over", {}); doc.setdefault("notes", {}); doc.setdefault("rules", [])
    doc["accounts"] = {**(doc.get("accounts") or {}), **(new.get("accounts") or {})}
    for a in missing:
        doc["accounts"].setdefault(a, a)
    # replace the covered date range per account
    span = {}
    for _, dt, a, *_ in rows:
        lo, hi = span.get(a, (dt[:10], dt[:10]))
        span[a] = (min(lo, dt[:10]), max(hi, dt[:10]))
    keep = [x for x in doc["tx"] if not (x[2] in span and span[x[2]][0] <= x[1][:10] <= span[x[2]][1])]
    dropped = len(doc["tx"]) - len(keep)
    seen, add = {}, []
    forced = {int(k): v for k, v in (new.get("category") or {}).items()}
    for i, dt, a, typ, memo, amt in rows:
        key = f"{a}|{dt}|{memo}|{amt}"
        n = seen.get(key, 0); seen[key] = n + 1
        tid = hashlib.sha1(f"{key}|{n}".encode()).hexdigest()[:10]
        add.append([tid, dt, a, typ, memo, amt, ""])
        if i in forced:
            doc["over"].setdefault(tid, forced[i])
    doc["tx"] = sorted(keep + add, key=lambda x: (x[1], x[0]))
    recat(doc)
    ids = {x[0] for x in doc["tx"]}
    doc["over"] = {k: v for k, v in doc["over"].items() if k in ids}
    doc["notes"] = {k: v for k, v in doc["notes"].items() if k in ids}
    doc["asOf"] = doc["tx"][-1][1][:10] if doc["tx"] else ""
    doc["builtAt"] = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    doc.pop("savedAt", None)
    return doc, {"added": len(add), "replaced": dropped, "total": len(doc["tx"]), "accounts": sorted(span),
                 "range": {a: f"{lo} ~ {hi}" for a, (lo, hi) in span.items()}, "new_accounts_without_label": sorted(missing)}


def summary(doc):
    other = [x for x in doc["tx"] if (doc["over"].get(x[0]) or x[6]) in ("기타 지출", "기타 입금")]
    big = sorted(other, key=lambda x: abs(x[5]), reverse=True)[:15]
    return {"uncategorized": len(other), "top_uncategorized": [[x[1][:10], x[2], x[4], x[5]] for x in big]}


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "merge" and len(sys.argv) == 5:
        doc, info = merge(load(sys.argv[2]), json.load(open(sys.argv[3], encoding="utf-8")))
        json.dump(doc, open(sys.argv[4], "w", encoding="utf-8"), ensure_ascii=False)
        print(json.dumps({**info, **summary(doc)}, ensure_ascii=False, indent=1))
    elif cmd == "recat" and len(sys.argv) == 4:
        doc = recat(load(sys.argv[2])); doc.setdefault("over", {}); doc.pop("savedAt", None)
        json.dump(doc, open(sys.argv[3], "w", encoding="utf-8"), ensure_ascii=False)
        print(json.dumps(summary(doc), ensure_ascii=False, indent=1))
    elif cmd == "check" and len(sys.argv) == 3:
        rows, missing = validate(json.load(open(sys.argv[2], encoding="utf-8")))
        print(json.dumps({"rows": len(rows), "from": min(r[1] for r in rows), "to": max(r[1] for r in rows),
                          "out": sum(r[5] for r in rows if r[5] < 0), "in": sum(r[5] for r in rows if r[5] > 0),
                          "accounts_without_label": sorted(missing)}, ensure_ascii=False))
    else:
        sys.exit(__doc__)
