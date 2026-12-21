#!/usr/bin/env python3
"""Add CAW $10B market-cap scenario estimates to the Fragment report.

Model (scenario arithmetic, not a forecast):
- Primary $10B CAW price uses total supply 666,666,666,666,666 CAW:
  $10B / supply = $0.000015 per CAW.
- Anchor A is the dollar replacement/mint cost at that price. It is not a
  resale-price floor.
- Anchor B is each name's latest Fragment sale in sale-date USD. Estimated
  CAWname sale prices are 1% (conservative), 10% (middle), and 50%
  (bullish) of Anchor B. The factors are arbitrary scenario settings.
- 888 has no Fragment comparable, so it is modelled separately from
  888.nft ($25,862), 000.eth ($321,885), and replacement-cost parity
  ($900,000 at the primary $10B price).
- Current-cost multiples use spot qCAW and ETH-side CAW prices observed on
  2026-12-21. Gas, bridge fees, slippage, taxes, and sale probability are
  excluded.
"""
import csv
import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MARGIN_CSV = ROOT / "margin-ranking.csv"
SCENARIO_CSV = ROOT / "caw-10b-scenario.csv"
INDEX = ROOT / "index.html"

TOTAL_SUPPLY = 666_666_666_666_666
EX_BURN_SUPPLY = 573_539_649_918_082
PRICE_10B_TOTAL = 10_000_000_000 / TOTAL_SUPPLY
PRICE_10B_EX_BURN = 10_000_000_000 / EX_BURN_SUPPLY
PRICE_MANIFESTO = 0.000018
PRICE_QCAW_NOW = 0.000000007552660227
PRICE_ETH_CAW_NOW = 0.000000010475
FACTORS = {"conservative": 0.01, "middle": 0.10, "bullish": 0.50}

MINT_COSTS = {
    3: 60_000_000_000,
    4: 6_000_000_000,
    5: 200_000_000,
    6: 20_000_000,
    7: 10_000_000,
    8: 1_000_000,
}

EXTRA_FIELDS = [
    "anchor_a_10b_replacement_usd",
    "estimated_sale_conservative_usd",
    "estimated_sale_middle_usd",
    "estimated_sale_bullish_usd",
    "premium_multiple_conservative_vs_anchor_a",
    "premium_multiple_middle_vs_anchor_a",
    "premium_multiple_bullish_vs_anchor_a",
    "current_mint_cost_qcaw_spot_usd",
    "current_mint_cost_eth_caw_spot_usd",
    "multiple_middle_vs_current_qcaw_spot",
    "multiple_middle_vs_current_eth_caw_spot",
    "multiple_range_vs_current_qcaw_spot",
    "multiple_range_vs_current_eth_caw_spot",
    "scenario_basis",
]


def enrich(row):
    mint = int(row["cawname_mint_cost_caw"])
    anchor = mint * PRICE_10B_TOTAL
    if row["name"] == "888":
        sales = {
            "conservative": 25_862.0,
            "middle": 321_885.0,
            "bullish": anchor,
        }
        basis = "888専用: 888.nft実績／000.eth実績／10B再取得コスト同額"
    else:
        fragment = float(row["fragment_latest_usd_at_sale"])
        sales = {k: fragment * v for k, v in FACTORS.items()}
        basis = "Fragment最新売却×1%／10%／50%"
    current_q = mint * PRICE_QCAW_NOW
    current_eth = mint * PRICE_ETH_CAW_NOW
    row.update(
        {
            "anchor_a_10b_replacement_usd": f"{anchor:.2f}",
            "estimated_sale_conservative_usd": f"{sales['conservative']:.2f}",
            "estimated_sale_middle_usd": f"{sales['middle']:.2f}",
            "estimated_sale_bullish_usd": f"{sales['bullish']:.2f}",
            "premium_multiple_conservative_vs_anchor_a": f"{sales['conservative'] / anchor:.6f}",
            "premium_multiple_middle_vs_anchor_a": f"{sales['middle'] / anchor:.6f}",
            "premium_multiple_bullish_vs_anchor_a": f"{sales['bullish'] / anchor:.6f}",
            "current_mint_cost_qcaw_spot_usd": f"{current_q:.8f}",
            "current_mint_cost_eth_caw_spot_usd": f"{current_eth:.8f}",
            "multiple_middle_vs_current_qcaw_spot": f"{sales['middle'] / current_q:.2f}",
            "multiple_middle_vs_current_eth_caw_spot": f"{sales['middle'] / current_eth:.2f}",
            "multiple_range_vs_current_qcaw_spot": (
                f"{sales['conservative'] / current_q:.2f}-"
                f"{sales['bullish'] / current_q:.2f}"
            ),
            "multiple_range_vs_current_eth_caw_spot": (
                f"{sales['conservative'] / current_eth:.2f}-"
                f"{sales['bullish'] / current_eth:.2f}"
            ),
            "scenario_basis": basis,
        }
    )
    return row


def fmt_usd(v, digits=0):
    return f"${float(v):,.{digits}f}"


def fmt_mult(v):
    v = float(v)
    if v >= 1000:
        return f"{v:,.0f}倍"
    if v >= 10:
        return f"{v:,.1f}倍"
    return f"{v:,.2f}倍"


def fmt_caw(v):
    v = int(v)
    if v >= 1_000_000_000:
        return f"{v / 1_000_000_000:g}B CAW"
    return f"{v / 1_000_000:g}M CAW"


def esc(v):
    return html.escape(str(v))


def row_html(row, rank=None):
    cells = []
    if rank is not None:
        cells.append(f"<td>{rank}</td>")
    cells.extend(
        [
            f"<td><strong>{esc(row['name'])}</strong></td>",
            f"<td>{esc(row['kind'])}</td>",
            f"<td>{row['length']}文字</td>",
            f"<td>{esc(row['cawname_status'])}</td>",
            f"<td>{fmt_usd(row['fragment_latest_usd_at_sale']) if row['fragment_latest_usd_at_sale'] else '—'}</td>",
            f"<td>{fmt_caw(row['cawname_mint_cost_caw'])}</td>",
            f"<td>{fmt_usd(row['anchor_a_10b_replacement_usd'])}</td>",
            f"<td>{fmt_usd(row['estimated_sale_conservative_usd'])}〜"
            f"<strong>{fmt_usd(row['estimated_sale_middle_usd'])}</strong>〜"
            f"{fmt_usd(row['estimated_sale_bullish_usd'])}</td>",
            f"<td>{fmt_mult(row['premium_multiple_conservative_vs_anchor_a'])}〜"
            f"<strong>{fmt_mult(row['premium_multiple_middle_vs_anchor_a'])}</strong>〜"
            f"{fmt_mult(row['premium_multiple_bullish_vs_anchor_a'])}</td>",
            f"<td>{fmt_mult(row['multiple_middle_vs_current_qcaw_spot'])}</td>",
            f"<td>{fmt_mult(row['multiple_middle_vs_current_eth_caw_spot'])}</td>",
        ]
    )
    return "<tr>" + "".join(cells) + "</tr>"


def table_html(rows, ranked=False):
    head = (
        "<div class=\"tablewrap\"><table class=\"data\"><tr>"
        + ("<th>順位</th>" if ranked else "")
        + "<th>名前</th><th>種別</th><th>文字数</th><th>CAWname状態</th>"
        "<th>Fragment最新売却</th><th>ミントコスト</th><th>アンカーA<br>10B再取得コスト</th>"
        "<th>想定販売価格<br>保守〜<strong>中間</strong>〜強気</th>"
        "<th>プレミアム倍率<br>保守〜<strong>中間</strong>〜強気</th>"
        "<th>現在コスト倍率<br>中間・qCAW</th><th>現在コスト倍率<br>中間・ETH CAW</th>"
        "</tr>"
    )
    body = "".join(row_html(r, i if ranked else None) for i, r in enumerate(rows, 1))
    return head + body + "</table></div>"


def totals(rows):
    mint = sum(int(r["cawname_mint_cost_caw"]) for r in rows)
    anchor = mint * PRICE_10B_TOTAL
    sales = {
        k: sum(float(r[f"estimated_sale_{k}_usd"]) for r in rows)
        for k in FACTORS
    }
    current_q = mint * PRICE_QCAW_NOW
    current_eth = mint * PRICE_ETH_CAW_NOW
    return mint, anchor, sales, current_q, current_eth


def main():
    with MARGIN_CSV.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        base_fields = [c for c in reader.fieldnames if c not in EXTRA_FIELDS]
        rows = [{k: r.get(k, "") for k in base_fields} for r in reader]

    # 888 is not in the Fragment margin ranking. Add it only to the scenario
    # CSV and the representative/user-total calculations.
    special_888 = {
        "name": "888",
        "kind": "数字ゾロ目（専用モデル）",
        "length": "3",
        "reason": "3文字・数字ゾロ目",
        "fragment_latest_date": "",
        "fragment_latest_ton": "",
        "fragment_latest_usd_at_sale": "",
        "sale_count": "",
        "cawname_mint_cost_caw": str(MINT_COSTS[3]),
        "usd_per_1m_caw": "",
        "cawname_status": "ユーザー保有",
        "owner": "0x90359c6913915b9824b9ce8abf4b85b30a5cf8cc",
        "repdigit_confirmation_rate": "",
    }

    enriched = [enrich(dict(r)) for r in rows]
    enriched_888 = enrich(dict(special_888))
    scenario_rows = enriched + [enriched_888]

    with MARGIN_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=base_fields + EXTRA_FIELDS)
        writer.writeheader()
        writer.writerows(enriched)

    with SCENARIO_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=base_fields + EXTRA_FIELDS)
        writer.writeheader()
        writer.writerows(scenario_rows)

    by_name = {r["name"]: r for r in scenario_rows}
    representatives = [
        by_name[n]
        for n in ["888", "ccccc", "zzzzz", "yyyyy", "danbao", "checkout", "hacker"]
    ]

    user_rows = [r for r in enriched if r["cawname_status"] == "ユーザー保有"]
    user_with_888 = user_rows + [enriched_888]
    user_mint, user_anchor, user_sales, user_q, user_eth = totals(user_rows)
    all_mint, all_anchor, all_sales, all_q, all_eth = totals(user_with_888)

    h = []
    h.append("<!-- CAW-10B-SCENARIO-START -->")
    h.append("<h2>7. CAW Socialが10B規模になった場合の想定販売価格と倍率</h2>")
    h.append(
        "<div class=\"card warn\"><p><strong>これはシナリオ計算であり、予測ではない。</strong>"
        "CAW時価総額$10Bへの到達確率、名前が実際に売れる確率、売却までの期間は含まない。"
        "想定販売価格は、買い手が付いた場合の価格レンジとして読むこと。全量をその価格で売り切れる前提でもない。</p></div>"
    )
    h.append("<h3>前提の定義</h3>")
    h.append(
        "<ul>"
        f"<li><strong>主シナリオ:</strong> CAW総供給{TOTAL_SUPPLY:,}枚を使い、"
        f"時価総額$10B ÷ 総供給 ＝ <strong>${PRICE_10B_TOTAL:.6f}/CAW</strong>とする。</li>"
        f"<li><strong>マニフェスト価格との違い:</strong> $0.000018は主シナリオ価格の1.2倍で、"
        f"総供給基準では時価総額約$12Bに相当する。既存会話の7文字$180、5文字$3,600、888 $108万は"
        "マニフェスト価格換算であり、本節の主シナリオでは7文字$150、5文字$3,000、888 $90万になる。</li>"
        f"<li><strong>供給量の感度:</strong> バーン済み約93.127兆枚を除く供給{EX_BURN_SUPPLY:,}枚で"
        f"$10Bを割ると${PRICE_10B_EX_BURN:.8f}/CAWとなり、マニフェスト価格$0.000018に近づく。"
        "本節の表は総供給基準で統一し、供給定義の違いを混同しない。</li>"
        "<li><strong>アンカーA:</strong> $10B時点の再取得コスト（ミントコストのドル換算）。"
        "ただし、これは売却価格の下限ではない。買い手がいなければ、それ以下でも売れない。</li>"
        "<li><strong>アンカーB:</strong> Fragment最新売却価格（成立当時ドル）。"
        "CAW SocialがTelegram／Fragment級の基盤に届くとは限らないため、"
        "保守1%・中間10%・強気50%を掛けたレンジで示す。</li>"
        "<li><strong>割引率の根拠と任意性:</strong> ENSの000.eth約$321,885、"
        "Unstoppable Domainsのbusiness.crypto $120,684は、Fragment上位ワード約$171万に対して約7〜19%。"
        "一方、LensやDiscordでは中央値が数ドル〜数十ドルまで落ちた。"
        "中間10%は大規模な命名市場が成立した場合の置き方、保守1%は基盤・流動性が弱い場合、"
        "強気50%はTelegramに近い需要が出た場合を想定した任意のシナリオであり、実測値ではない。</li>"
        f"<li><strong>現在コスト:</strong> qCAWスポット${PRICE_QCAW_NOW:.12f}（GeckoTerminal、2026-12-21確認。"
        "24時間出来高約$200、流動性は薄い）と、ETH側CAWスポット約$0.000000010475"
        "（CoinGecko系表示、2026-12-21）の2経路で換算する。"
        "ガス代、ブリッジ手数料、スリッページ、税金は含まない。大きな枚数ではスポット価格で買えるとは限らない。</li>"
        "<li><strong>対象外:</strong> 準ゾロ目・回文はFragment実績が弱いため、同じモデルを機械的に当てはめず対象外とする。</li>"
        "</ul>"
    )

    h.append("<h3>文字数ごとのミントコスト換算</h3>")
    h.append(
        "<div class=\"tablewrap\"><table class=\"data\"><tr><th>文字数</th><th>ミントコスト</th>"
        "<th>10B主シナリオ<br>$0.000015/CAW</th><th>マニフェスト価格<br>$0.000018/CAW</th>"
        "<th>現在コスト<br>qCAWスポット</th><th>現在コスト<br>ETH CAWスポット</th></tr>"
    )
    for length, mint in MINT_COSTS.items():
        label = "8文字以上" if length == 8 else f"{length}文字"
        h.append(
            f"<tr><td>{label}</td><td>{mint:,} CAW</td>"
            f"<td>{fmt_usd(mint * PRICE_10B_TOTAL)}</td>"
            f"<td>{fmt_usd(mint * PRICE_MANIFESTO)}</td>"
            f"<td>${mint * PRICE_QCAW_NOW:,.4f}</td>"
            f"<td>${mint * PRICE_ETH_CAW_NOW:,.4f}</td></tr>"
        )
    h.append("</table></div>")

    h.append("<h3>代表例</h3>")
    h.append(
        "<p class=\"small\">888はFragment比較がないため専用モデル。"
        "保守は888.nft実績$25,862、中間は000.eth実績$321,885、"
        "強気は10B再取得コスト同額$900,000を置いた。"
        "zzzzzのFragmentドル額は成立日基準で約$115,000〜$213,365と変わるため、"
        "表では既存CSVの$213,365を使い、過大評価の可能性を残す。</p>"
    )
    h.append(table_html(representatives))

    h.append("<h3>ユーザー保有分の合計</h3>")
    h.append(
        "<div class=\"tablewrap\"><table class=\"data\"><tr><th>対象</th><th>名前数</th>"
        "<th>ミントコスト合計</th><th>アンカーA合計</th><th>想定販売価格 保守〜中間〜強気</th>"
        "<th>プレミアム倍率 中間</th><th>現在コスト qCAW／ETH CAW</th>"
        "<th>現在コスト倍率 中間 qCAW／ETH CAW</th></tr>"
    )
    for label, data in [
        ("利幅ランキング内のユーザー保有", (len(user_rows), user_mint, user_anchor, user_sales, user_q, user_eth)),
        ("888を含むユーザー保有", (len(user_with_888), all_mint, all_anchor, all_sales, all_q, all_eth)),
    ]:
        count, mint, anchor, sales, current_q, current_eth = data
        h.append(
            f"<tr><td>{label}</td><td>{count}</td><td>{mint:,} CAW</td>"
            f"<td>{fmt_usd(anchor)}</td>"
            f"<td>{fmt_usd(sales['conservative'])}〜<strong>{fmt_usd(sales['middle'])}</strong>〜"
            f"{fmt_usd(sales['bullish'])}</td>"
            f"<td>{fmt_mult(sales['middle'] / anchor)}</td>"
            f"<td>{fmt_usd(current_q, 2)}／{fmt_usd(current_eth, 2)}</td>"
            f"<td>{fmt_mult(sales['middle'] / current_q)}／"
            f"{fmt_mult(sales['middle'] / current_eth)}</td></tr>"
        )
    h.append("</table></div>")
    h.append(
        "<p class=\"small\">現在コストは、保有名前のミントコスト合計を現在のスポット価格で換算した理論値であり、"
        "実際の歴史的取得額ではない。合計想定販売価格は各名前が個別に売れた場合の単純合計で、"
        "市場へ一度に出せば価格は崩れる。全量売却を前提にしないこと。</p>"
    )

    for status in ["空き", "ユーザー保有", "他人保有"]:
        status_rows = [r for r in enriched if r["cawname_status"] == status]
        status_rows.sort(
            key=lambda r: float(r["estimated_sale_middle_usd"]), reverse=True
        )
        h.append(f"<h3>{status} 全{len(status_rows)}名前（中間想定価格順）</h3>")
        h.append(
            f"<details><summary>{status}の全件表を開く</summary>"
            + table_html(status_rows, ranked=True)
            + "</details>"
        )

    h.append(
        "<p class=\"small\">生データ：<a href=\"caw-10b-scenario.csv\">caw-10b-scenario.csv</a>"
        "（888を含む282名前）。<a href=\"margin-ranking.csv\">margin-ranking.csv</a>にも同じ想定列を追加した。"
        "現在価格の参照：GeckoTerminal qCAWプール、CoinGecko系CAW表示。"
        "価格は変動するため、倍率は2026-12-21時点のスポット前提である。</p>"
    )
    h.append("<!-- CAW-10B-SCENARIO-END -->")
    section = "\n".join(h)

    index = INDEX.read_text(encoding="utf-8")
    index = re.sub(
        r"<!-- CAW-10B-SCENARIO-START -->.*?<!-- CAW-10B-SCENARIO-END -->\n?",
        "",
        index,
        flags=re.S,
    )
    # Renumber the old background section once, whether this is a first run or
    # a regeneration after the scenario section already existed.
    index = index.replace("<h2>8. 背景と限界</h2>", "<h2>7. 背景と限界</h2>")
    marker = "<h2>7. 背景と限界</h2>"
    if marker not in index:
        raise RuntimeError("background section marker not found")
    index = index.replace(marker, section + "\n\n<h2>8. 背景と限界</h2>", 1)

    conclusion = (
        "<li>CAW時価総額$10Bシナリオ（総供給基準$0.000015/CAW）では、"
        "Fragment価格の1%・10%・50%を想定販売価格レンジとした。"
        "ユーザー保有84名前の中間合計は約$119万、888を含む85名前では約$152万。"
        "ただし到達確率・売却確率は含まない。詳細は「7. CAW Socialが10B規模になった場合」。</li>\n"
    )
    index = re.sub(
        r"<li>CAW時価総額\$10Bシナリオ.*?</li>\n", "", index, flags=re.S
    )
    anchor = "<li>利幅（Fragment最新売却ドル÷CAWnameミントコスト）"
    pos = index.find(anchor)
    if pos >= 0:
        end = index.find("</li>", pos) + len("</li>") + 1
        index = index[:end] + conclusion + index[end:]

    INDEX.write_text(index, encoding="utf-8")
    print(f"wrote {SCENARIO_CSV} ({len(scenario_rows)} rows)")
    print(f"updated {MARGIN_CSV} ({len(enriched)} rows)")
    print(
        "user84 middle",
        round(user_sales["middle"], 2),
        "user+888 middle",
        round(all_sales["middle"], 2),
    )


if __name__ == "__main__":
    main()
