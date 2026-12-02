---
name: nest-stocks
description: Fill and refresh the Nest Stock tab — add holdings from a brokerage screenshot or list (종목·수량·평균단가, 국내·미국), and update prices from Naver Finance (네이버 금융). Use when the user says "Nest 주식 시세 업데이트해줘", "보유 주식 넣어줘/바꿔줘", sends a 증권사 잔고 캡처, or asks about stock-backed loans in Nest.
---

# Nest 보유 주식

Holdings live in the private db doc `data/users/me/stocks` of the user's Nest artifact (find the URL with
`Artifact` `action: "list"`, title "Nest"; none → run **nest-setup** first).
**Which Nest:** use the URL set up in this conversation or saved in memory. If you only find artifacts by title, or more
than one contains "Nest", ask the user which one before reading or writing — a hand-made Nest may share the name and
have its own build process; writing this plugin's data into it would overwrite that. Use the **ArtifactData** tool (docs are addressed as `collection: "data/users/me"` + `doc_id` such as `"plan"`; the artifact must declare `db` and `user` for `me` to resolve).

Doc shape:
```json
{"asOf": "2026-12-02 18:30", "fx": 1380.5, "source": "…",
 "holdings": [{"name": "삼성전자", "code": "005930", "market": "KR", "qty": 10, "avg": 61000,
               "broker": "키움", "owner": "본인", "sector": "반도체", "kind": "개별주",
               "price": "…", "value": 0, "cost": 0, "pnl": 0}],
 "history": [], "loans": []}
```
- `code`: 6-digit KRX code for KR, ticker for US (`AAPL`, `QQQ`). `avg`: 평균단가 **in 원** (US: 원화 환산 평단).
- `owner`: `"본인"` (default) or `"배우자"` — the owner dropdown and the Lifetime tab's 본인/배우자 주식 use it.
- `sector` (반도체, 2차전지, 금융, 인터넷, 지수 ETF, 채권 …) and `kind` (개별주 / ETF) feed the "어디에 몰려 있나" charts.
- `value/cost/pnl/price` are filled by the script.

## Add or change holdings

1. Read the screenshot/list. Find the KRX code for each Korean name (search if unsure — never guess a code).
2. `ArtifactData get data/users/me/stocks` (may not exist → start from `{"holdings": [], "history": []}`).
3. Edit `holdings` (same stock in two accounts = two rows with different `broker`/`owner`).
4. Run the price update below — it fills values — then `set`.

## Update prices

1. `ArtifactData get data/users/me/stocks` with an `out_dir`.
2. `python3 -I scripts/stock_prices.py <in.json> <out.json>` — prices from Naver Finance (KR 종가/현재가, US last
   price × USD/KRW), adds one history point per day.
3. `ArtifactData set data/users/me/stocks` with `file_path: out.json`.
4. Report total value, 평가손익 and any `errors` (usually a wrong code).

The Lifetime tab picks up the new totals automatically. If the user wants this daily, offer a scheduled task
(e.g. weekdays after 16:00 KST) that runs these steps.

## Stock-backed loans

Lifetime → 대출 → 주식담보대출 (`plan.stkParts`, 만원) is what the Stock tab subtracts for 순자산.
