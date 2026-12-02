#!/usr/bin/env python3
"""Make a starting Nest "tax" doc (Korean household tax calendar) for the next 12 months.

Usage: python3 -I tax_seed.py <out.json> [--cols 본인,배우자] [--rental] [--vat] [--property] [--car] [--income]
  --cols      who files (table columns), comma separated, e.g. "본인,배우자,○○상가"
  --income    종합소득세 (사업·임대·금융소득 2천만 초과·프리랜서 등) — 근로소득만 있으면 빼세요
  --rental    주택 임대 (사업장현황신고 2/10)
  --vat       부가세 대상 사업 (상가·오피스텔 임대, 개인사업자)
  --property  집·땅 보유 (재산세 7월·9월, 종부세 12월)
  --car       자동차 보유 (자동차세 6월·12월, 1월 연납 할인)
Claude then edits rows/deadlines to fit the family (the page shows whatever the doc holds).
"""
import json, sys, datetime

args = sys.argv[1:]
if not args or args[0].startswith("-"):
    sys.exit(__doc__)
out = args[0]
flag = lambda f: f in args
cols = (args[args.index("--cols") + 1] if "--cols" in args else "본인,배우자").split(",")
today = datetime.date.today()

def nxt(m, d):
    """next occurrence (today or later) of month/day"""
    y = today.year if (m, d) >= (today.month, today.day) else today.year + 1
    return datetime.date(y, m, d).isoformat()

rows, dl = [], []
def row(t, when, applies, d):
    rows.append({"t": t, "when": when, "c": [[1 if applies else 0, d if applies else "해당 없음", when if applies else "", ""] for _ in cols]})

def dead(i, m, d, t, x, kind):
    dl.append({"id": f"d{i}", "date": nxt(m, d), "t": t, "who": cols[:1], "x": x, "done": False, "cells": [f"{kind}|{c}" for c in cols]})

row("연말정산", "1월 · 회사", True, "근로소득자는 회사가 해요. 1/15부터 홈택스 간소화 자료를 확인하세요.")
dead(1, 1, 15, "연말정산 간소화 자료 확인", "홈택스 · 부양가족·의료비·교육비 공제 자료", "연말정산")
if flag("--income"):
    row("종합소득세 신고", "5/31", True, "근로소득 외 소득(사업·임대·2천만 초과 금융소득 등)이 있으면 5월에 신고·납부해요.")
    dead(2, 5, 31, "종합소득세 신고·납부", "홈택스 · 성실신고 대상이면 6/30", "종합소득세 신고")
    dead(3, 11, 30, "종합소득세 중간예납", "고지서 확인 후 납부", "종합소득세 신고")
if flag("--rental"):
    row("사업장현황신고", "2/10", True, "주택 임대 같은 면세 사업자는 2/10까지 지난해 수입을 신고해요.")
    dead(4, 2, 10, "사업장현황신고 (주택 임대)", "홈택스", "사업장현황신고")
if flag("--vat"):
    row("부가세 신고", "1/25 · 7/25", True, "일반과세자는 1월·7월 확정신고(법인은 분기), 간이과세자는 1월 연 1회.")
    dead(5, 1, 25, "부가세 2기 확정신고", "7~12월분", "부가세 신고")
    dead(6, 7, 25, "부가세 1기 확정신고", "1~6월분 (간이과세자는 해당 없음)", "부가세 신고")
if flag("--property"):
    row("보유세 (재산세·종부세)", "7/31 · 9/30 · 12/15", True, "재산세는 7월(건물·주택 1/2)과 9월(토지·주택 1/2), 종부세는 공시가격 합계가 기준을 넘으면 12월.")
    dead(7, 7, 31, "재산세 납부 (7월분)", "위택스 · 고지서 금액 확인", "보유세 (재산세·종부세)")
    dead(8, 9, 30, "재산세 납부 (9월분)", "위택스 · 고지서 금액 확인", "보유세 (재산세·종부세)")
    dead(9, 12, 15, "종합부동산세 납부", "대상이면 11월 말 고지서가 와요", "보유세 (재산세·종부세)")
if flag("--car"):
    row("자동차세", "1월 연납 · 6/30 · 12/31", True, "1월에 1년치를 미리 내면 할인돼요.")
    dead(10, 1, 31, "자동차세 연납 (할인)", "위택스 · 1월에 내면 할인", "자동차세")
    dead(11, 6, 30, "자동차세 1기", "연납했으면 건너뛰기", "자동차세")
    dead(12, 12, 31, "자동차세 2기", "연납했으면 건너뛰기", "자동차세")

doc = {"updated": today.isoformat(), "cols": cols, "colSub": ["" for _ in cols], "biz": [], "rows": rows,
       "deadlines": sorted(dl, key=lambda d: d["date"]), "notes": ["처음 만든 일반 일정이에요. Claude에게 우리 집 상황을 알려 주면 맞게 고쳐요."]}
json.dump(doc, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"{len(rows)} rows, {len(dl)} deadlines → {out}")
