# Refresh prices in a Nest "stocks" doc.
# Usage: python3 -I stock_prices.py <current stocks.json> <out stocks.json>
# Reads holdings (code, market KR|US, qty, avg in KRW), fetches current prices from Naver Finance
# (KR: m.stock.naver.com, US: api.stock.naver.com, USD/KRW: Naver market index), recomputes value/pnl,
# and appends one entry to `history` (one per day; a same-day refresh replaces that day's entry;
# finished months keep only their last entry).
import json, sys, urllib.request, datetime

UA = {"User-Agent": "nest-plugin/1.0"}
def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=15) as r:
        return json.load(r)
num = lambda s: float(str(s).replace(",", ""))

def kr_price(code):
    d = get(f"https://m.stock.naver.com/api/stock/{code}/basic")
    return num(d["closePrice"])

def us_price(sym):
    for suf in (".O", ".N", ".A", ".K", ""):
        try:
            d = get(f"https://api.stock.naver.com/stock/{sym}{suf}/basic")
            if d.get("closePrice"): return num(d["closePrice"])
        except Exception:
            pass
    raise RuntimeError("no US price for " + sym)

def fx():
    d = get("https://m.stock.naver.com/front-api/marketIndex/productDetail?category=exchange&reutersCode=FX_USDKRW")
    return num(d["result"]["closePrice"])

src = json.load(open(sys.argv[1], encoding="utf-8"))
doc = src.get("data", src)
doc.setdefault("holdings", [])
rate = fx() if any(h.get("market") == "US" for h in doc["holdings"]) else (doc.get("fx") or fx())
errors = []
for h in doc["holdings"]:
    try:
        if h.get("market") == "US":
            p = us_price(h["code"]); h["price"] = f"${p:,.2f}"; h["value"] = round(h["qty"] * p * rate)
        else:
            p = kr_price(h["code"]); h["price"] = f"{p:,.0f}원"; h["value"] = round(h["qty"] * p)
        h["cost"] = round(h["qty"] * h["avg"]); h["pnl"] = h["value"] - h["cost"]
        h.setdefault("sector", "기타"); h.setdefault("kind", "ETF" if "ETF" in h["name"].upper() or h["name"].startswith(("KODEX", "TIGER", "ACE", "SOL", "RISE", "PLUS")) else "개별주")
        h.setdefault("broker", "")
    except Exception as e:
        errors.append(f"{h.get('name')}: {e}")
        h.setdefault("value", 0); h.setdefault("pnl", 0); h.setdefault("price", "–")
now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))  # KST
H = doc["holdings"]
own = lambda h: h.get("owner") or "본인"  # owner: "본인" (default) or "배우자"
hkey = lambda h: h["code"] if own(h) == "본인" else h["code"] + "@" + own(h)
owners = sorted({own(h) for h in H})
total = sum(h["value"] for h in H); pnl = sum(h["pnl"] for h in H)
doc["asOf"] = now.strftime("%Y-%m-%d %H:%M"); doc["fx"] = rate
doc["source"] = "네이버 금융 시세 (국내 종가/현재가, 미국 최근가 × 원/달러)"
day = now.strftime("%Y-%m-%d")
hist = [e for e in doc.get("history", []) if e["d"] != day]
if H:
    hist.append({"d": day, "at": doc["asOf"], "total": total, "pnl": pnl, "fx": rate, "v": {hkey(h): h["value"] for h in H},
                 "pt": {o: sum(h["value"] for h in H if own(h) == o) for o in owners},
                 "po": {o: sum(h["pnl"] for h in H if own(h) == o) for o in owners}})
hist.sort(key=lambda e: e["d"])
cur = day[:7]
doc["history"] = [e for i, e in enumerate(hist) if e["d"][:7] == cur or i == len(hist) - 1 or hist[i + 1]["d"][:7] != e["d"][:7]]
doc.pop("savedAt", None)
json.dump(doc, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False)
print(json.dumps({"asOf": doc["asOf"], "fx": rate, "total": total, "pnl": pnl, "holdings": len(H), "errors": errors}, ensure_ascii=False))
