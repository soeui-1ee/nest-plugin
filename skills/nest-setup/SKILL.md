---
name: nest-setup
description: Create the user's own Nest page — a private Korean household finance dashboard (지출·가계부·정기결제·주식·부동산·평생 재무 시뮬레이션·세금 일정) published as a claude.ai Artifact — and fill in their family profile and plan numbers. Use when the user asks to set up / make / start Nest (네스트 만들어줘, 가계부 대시보드 만들어줘, 재무 시뮬레이터 만들어줘), or wants to change family facts, Lifetime plan inputs, property plan, bills or the tax calendar of an existing Nest.
---

# Nest 만들기·설정

Nest is one HTML page (`assets/nest.html`) published as a private claude.ai Artifact with the `db` and `user`
capabilities. Every number lives in the viewer's **private** db folder `data/users/me/<doc>` — never in the page —
so the page can be shared without exposing anything. Claude reads and writes those docs with the **ArtifactData**
tool (load it with ToolSearch if it is deferred) — address them as `collection: "data/users/me"` + `doc_id` (`"plan"`, `"ledger"`, `"stocks"`, `"tax"`); the page saves the user's own edits there too.

Talk to the user in Korean. All plan amounts are in **만원**; ledger and stock amounts are in **원**.

## 1. Publish the page (once)

1. Check whether the user already has a Nest: `Artifact` `action: "list"` and look for titles containing "Nest".
   If one or more exist, **ask the user** whether to use one of them (name it by title and URL) or make a new one —
   never pick one yourself, never write data into it and never republish over it without that answer: the user may
   have a hand-made Nest with its own data and automations. For a test copy, give the new page a different title
   (edit `<title>` in your copy, e.g. "Nest 테스트").
2. Copy `assets/nest.html` (next to this file) to the working directory (or scratchpad) as `nest.html`, then publish:
   `Artifact` with `file_path` = that copy, `icon: "chart"`, `description: "우리집 지출·자산·평생 재무 계획"`,
   `capabilities: {"db": {}, "user": {}}`. Remember the returned URL (tell the user it is private until they share it,
   and that sharing the link never shares their numbers).
3. Keep a note of the URL for the other Nest skills (memory, if the session has one).

When a newer plugin version ships a new `nest.html`, republish to the **same URL** (pass `url`, omit `capabilities`
to keep them) — only for a Nest this plugin created and only after the user agrees. Data stays because it lives in
the db, not the page.

## 2. Interview (short)

Ask only what you need, in one or two messages. Defaults are fine for anything the user skips.

- 출생연도: 본인, 배우자(없으면 생략), 자녀 모두 (또는 지금 학년)
- 월 세후 근로소득, 예상 퇴직 나이, 국민연금 예상액(/월, 오늘 가치), 퇴직연금 적립금
- 월 생활비, 부모님 용돈(/월, 끝나는 해), 자녀 학비·사교육(/연), 대학 학비(/연)
- 부동산: 사는 집(아파트), 투자용 오피스텔·상가, 토지 — 시세와 월세, 임대보증금
- 금융자산: 예금, 주식(Stock 탭에서 자동), 대출(종류·금액·상환 예정 월)
- 큰 지출 계획(연도·내용·금액), 세금 상황(종소세 대상? 임대사업? 차?)

The page has 3 fixed property slots: `apt`(아파트·주택), `off`(오피스텔), `shop`(상가), plus `reLand`(토지 시세).
Map the user's assets onto them; leave unused ones at 0.

## 3. Write the plan doc

`ArtifactData` `get` `data/users/me/plan` first (it may not exist yet). Merge your fields into what is there
(never drop fields you did not touch), set `example: false`, then `set`. Field reference — note **h = 배우자, w = 본인**:

| field | meaning (만원 unless noted) |
|---|---|
| `wB`, `hB` | 본인·배우자 출생연도 |
| `kids` | 자녀 `[{n: "첫째", b: 2016}, …]` (b = 출생연도, 학년은 b+7년 3월 초1로 계산; 지금 초1이면 올해−7). 없으면 `[]` + `jB: 0`. Keep `jB` = 첫째 출생연도 (Property 탭 증여는 첫째 기준) |
| `wIncM`, `hIncM` | 월 세후 근로소득 |
| `wRet`, `hRet` | 퇴직 나이 |
| `wPen`, `hPen` | 국민연금 /월 (오늘 가치, 65세부터) |
| `wSev`, `hSev`, `wSevStart`, `hSevStart`, `wSevYears`, `hSevYears` | 퇴직연금 적립금, 수령 시작 나이(55+), 수령 기간(년) |
| `liv` | 월 생활비 (식비·관리비·보험·용돈) |
| `retRatio` | 둘 다 은퇴한 뒤 생활비 비율 % (기본 80) |
| `supM`, `supEnd` | 용돈 (부모님 등) /월, 끝나는 해 |
| `intl` | 자녀 학비·사교육 /연, 한 명당 (초1~고3) |
| `uniUs` | 대학 학비 /연, 한 명당 (4년) |
| `taxY` | 보유세 등 세금 /연 |
| `reApt`, `reOff`, `reShop`, `reLand` | 부동산 시세 |
| `rentAptM` + `rentAptEnd` ("YYYY-MM") | 아파트 월세와 마지막 달 (빈칸 = 계속) |
| `rentShopM` | 상가(오피스텔 포함) 월세 |
| `finDep` | 예금·현금 |
| `finStockW`, `finStockH` | 본인·배우자 주식 — Stock 탭 시세 업데이트 때 자동으로 덮어써짐 |
| `finVat` | 곧 들어올 돈 (환급 등) |
| `debtDep` + `depStart`/`depYM` | 아파트 임대보증금 (받은 달 / 돌려줄 달, "YYYY-MM") |
| `debtOffDep` + `offDepIn`/`offDepOut` | 오피스텔 임대보증금 |
| `debtOff` + `offStart`/`offYM` | 중도금·잔금 대출 |
| `debtLoan` + `loanStart`/`loanYM` | 신용대출 등 |
| `stkParts` | 주식담보대출 `[{n, a, start, ym}]` (a 만원) |
| `events` | 큰 지출 `[{y, t, a}]` (오늘 가치) |
| `ret`, `infl`, `tInfl`, `incG` | 수익률·물가·학비 상승률·소득 상승률 %/년 (기본 4 / 2.5 / 4 / 2) |
| `rs` | Property 탭 상태 — 보통 사용자가 화면에서 고름. 취득가 등을 알려주면 `rs.props.{apt,off,shop}.{cost, buyY, h, w (지분 %), oneHouse, liveY}`; 이전 자녀 증여 `rs.priorGift: {y, amt}` |
| `bills` | 정기 결제 목록 — see **nest-bills** section below |

## 4. Seed the other docs

- **tax**: run `python3 -I scripts/tax_seed.py <out.json> --cols 본인,배우자 [--income] [--rental] [--vat] [--property] [--car]`
  with the flags that fit, adjust rows/deadlines if the user told you specifics, then `ArtifactData set data/users/me/tax`
  with the file (`file_path`). The page ticks deadlines itself (`done`), so always `get` before editing an existing tax doc.
- **ledger** / **stocks**: leave empty until the user gives files — use the `nest-ledger` and `nest-stocks` skills.

## 5. Bills (정기 결제, `plan.bills`)

Each item: `{id, name, grp, day, acct, amt | est:"last", m: {a, re, amt?}, use?, note?}`
- `grp`: 카드 · 보험 · 대출 · 공과금·구독 · 교육 · 용돈 · 가사
- `day`: 1–31, `"end"` (말일) or `"irregular"` (수시)
- `acct`: account label shown on the page (e.g. "하나은행")
- `amt`: fixed amount in 원, or `est: "last"` = use the last matching payment
- `m`: how to find it in the ledger — `a` ledger account code(s) like `"H"` or `"H|K"`, `re` memo regex, optional exact `amt` (negative 원)
- card bills may add `use: {a: "<card code>", s: [-1, 1], e: [-1, 31]}` = sum of that card's rows from (month offset, day) to (month offset, day)

**Lessons (레슨 회차 card):** a bill with `day: "irregular"` and `lesson: {n, wd, who, price}` — `n` sessions per
payment, `wd` usual weekday (0=일 … 6=토), `who` teacher/학원, `price` text like "8회 35만원". The Bills tab then shows a
card: last payment found in the ledger, sessions counted weekly on that weekday from the payment, sessions done, and the
expected next payment. Example: `{"id": "math1", "name": "첫째 수학", "grp": "교육", "day": "irregular", "acct": "하나은행",
"est": "last", "m": {"a": "H", "re": "OO학원"}, "lesson": {"n": 8, "wd": 6, "who": "OO학원", "price": "35만원"}}`.
A lesson paid in cash needs a manual ledger row (`acct: "X"`, see nest-ledger) so the card finds the payment.

Match regexes against real memos in the ledger (`ArtifactData get data/users/me/ledger`) so the ✓ marks work.

## 6. Finish

Tell the user in a few lines: the link, what to ask next ("가계부 파일 주시면 Spending·Ledger가 채워져요",
"증권사 잔고 캡처 주시면 Stock 탭"), and that Nest is a planning aid, not financial advice.
