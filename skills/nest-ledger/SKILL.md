---
name: nest-ledger
description: Update the Nest 가계부 (Ledger + Spending tabs) from bank or card files the user gives — 은행 거래내역 엑셀/CSV (하나·국민·신한·우리·농협·카카오뱅크·토스 등), 카드 이용내역/명세서, screenshots — and manage category rules. Use when the user says "Nest 가계부 업데이트해줘", sends a transaction export, asks to re-categorize ("○○는 식비로"), add a manual entry, or fix the ledger.
---

# Nest 가계부 업데이트

The ledger lives in the private db doc `data/users/me/ledger` of the user's Nest artifact (find its URL with
`Artifact` `action: "list"`, title "Nest"; if there is none, run the **nest-setup** skill first).
**Which Nest:** use the URL set up in this conversation or saved in memory. If you only find artifacts by title, or more
than one contains "Nest", ask the user which one before reading or writing — a hand-made Nest may share the name and
have its own build process; writing this plugin's data into it would overwrite that. Read/write it with the
**ArtifactData** tool (docs are addressed as `collection: "data/users/me"` + `doc_id` such as `"plan"`; the artifact must declare `db` and `user` for `me` to resolve). `scripts/nest_ledger.py` does the merging, de-duplication, masking and categorizing; your job is
to turn whatever file the user gives into normalized rows.

## Steps

1. **Read the file(s)** the user gave. Korean bank exports are usually `.xls`/`.xlsx` with a few title rows before the
   header; some are password-protected (often 생년월일 6자리 — ask; decrypt with `msoffcrypto-tool` if installed).
   Use pandas/openpyxl/xlrd, or read a PDF/screenshot directly. Put downloads in their own empty folder and keep
   your parsing script elsewhere (`python3 -I` hides user-installed packages like openpyxl — drop `-I` for your own
   parsing script if needed; the plugin's scripts need only the standard library).
2. **Normalize** to `rows.json`:
   ```json
   {"accounts": {"H": "하나은행 (입출금)", "C": "현대카드"},
    "rows": [{"date": "2026-11-03 14:22", "acct": "H", "type": "체크카드", "memo": "스타벅스", "amount": -5600}],
    "category": {"12": "학교지원"}}
   ```
   - `acct`: a 1–2 capital-letter code per account/card. **Reuse the codes already in the ledger** (`accounts` in the
     current doc) for the same account; pick a new letter only for a new account. `X` = 수기 (manual).
   - `amount`: 원, **negative = 출금/결제**, positive = 입금. Bank exports usually have separate 출금/입금 columns.
     Card statements: purchases negative, 취소/환불 positive.
   - `memo`: 가맹점·받는 사람·적요 (the most descriptive text). `type`: 거래구분 (체크카드, 이체, 자동이체, 일시불, 할부…).
   - Foreign-currency rows: convert to 원 at the statement's rate and keep the original in memo, e.g. `"AMAZON (USD 25.00)"`.
   - `category` (optional): row index → category, only when you are sure and no rule would get it right.
3. **Check**: `python3 -I scripts/nest_ledger.py check rows.json` — row count, date range, totals. Compare totals
   with the file (and the statement total for cards) before writing.
4. **Merge**: `ArtifactData get data/users/me/ledger` with an `out_dir` (if it does not exist, use `-` as current),
   then `python3 -I scripts/nest_ledger.py merge <current.json> rows.json out.json`. For each account in the file,
   existing rows **in the file's date range** are replaced (a newer export wins), older rows stay. Page edits
   (`over` categories, `notes`) survive on unchanged rows.
5. **Write**: `ArtifactData set data/users/me/ledger` with `file_path: out.json` (pass the version you read as
   `if_version` when available so a page edit in between is not lost; on conflict, re-read and merge again).
6. **Report** briefly: rows added, period, and the largest `top_uncategorized` items from the script output —
   ask the user what they were, then add rules (below) and run `recat`.

## Card payments: avoid double counting

When both a bank account and the card's own statement are in the ledger, the bank's lump 카드대금 payment and the
card's itemized rows count the same money twice. Once a card's statement rows are in, add a rule that turns that
card's bank payment into 제외, e.g. `["^현대카드", "제외:카드대금 (명세서로 대체)"]`. Without card statements, leave
the lump as `카드대금` (it then counts as 생활비).

## Category rules

User rules live in the doc's `rules`: `[[regex, category], ...]`, checked against memo and type before the built-in
rules in the script. To add one: get the doc, append the rule, run
`python3 -I scripts/nest_ledger.py recat current.json out.json`, set the doc. Edits the user makes on the page
(`over`) always win over rules.

Categories must be one of the page's names (otherwise they show under 기타):
- 생활비: 장보기·생활, 식비·카페, 쇼핑, 문화, 교통, 후원·모임, 수수료, 카드대금, 기타 지출
- 월고정비: 관리비·공과금, 통신·인터넷, 구독·서비스, 보험, 국민연금·건강보험
- 의료: 의료 · 여가: 여행·숙박·여가, 운동·미용, 패션, 간식
- 교육비: 학교지원, 영어, 수학, 논술, 미술, 음악, 운동, 특별활동, 교육기타
- 용돈: 용돈 (or `용돈-<이름>`, 부모님·가족에게 드리는 돈) · 경조사비: 축의/부의, 선물 · 대출: 대출이자·상환
- 세금: 재산세·종부세, 종소세, 자동차세, 세금 기타비용, 세무 대리비, 일회성:세금
- 기타: 일회성:부동산 거래비용, 일회성:기타 지출
- 수입: 급여, 상여금, 임대수입, 기타 입금, 조의금, 배당·이자수익
- 제외 (not spending or income — transfers between own accounts, investments, card lumps): any `제외:<설명>`
- `일회성:` prefix = big one-off spending, hidden from monthly averages when "일회성 빼기" is on.

## Manual entries

Cash or unknown-method payments: a rows file with `acct: "X"` (label "수기") and the category in `category`.

## Privacy

The script masks any 10+ digit number in memos to `****1234`. Never put full account/card numbers, IDs or
passwords into the doc or the page. Do not keep decrypted files after the merge unless the user asks.
