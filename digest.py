#!/usr/bin/env python3
"""饮力情报局 · 每日简报推送

从 coffee.html 读取最新资讯，生成简报并推送到飞书群机器人。
用法:
    python3 digest.py            # 推送到 FEISHU_WEBHOOK
    python3 digest.py --dry-run  # 只打印，不发送
    python3 digest.py --days 3   # 汇总最近 3 天
"""
import json
import os
import re
import sys
import urllib.request
from datetime import date

ROOT = os.path.dirname(os.path.abspath(__file__))
SITE = "https://morphyshirley.github.io/brew-insight/"
DAYS = 1
if "--days" in sys.argv:
    try:
        DAYS = max(1, int(sys.argv[sys.argv.index("--days") + 1]))
    except Exception:
        pass
DRY = "--dry-run" in sys.argv


def load_cards():
    path = os.path.join(ROOT, "coffee.html")
    if not os.path.exists(path):
        print("❌ 未找到 coffee.html（请先 node src_crypt.mjs open）")
        sys.exit(1)
    txt = open(path, encoding="utf-8").read()
    m = re.search(r"const CARDS = \[(.*?)\n\];", txt, re.S)
    if not m:
        print("❌ 未解析到 CARDS")
        sys.exit(1)
    cards = []
    for mm in re.finditer(
        r"\{ id:(\d+), brand:'([^']*)', time:'([^']*)', score:(\d+),"
        r"\s*title:'([^']*)',\s*desc:'[^']*',\s*tags:\[[^\]]*\], src:'([^']*)', url:'([^']*)' \}",
        m.group(1),
    ):
        cards.append(
            dict(
                id=int(mm.group(1)),
                brand=mm.group(2),
                time=mm.group(3),
                score=int(mm.group(4)),
                title=mm.group(5),
                src=mm.group(6),
                url=mm.group(7),
            )
        )
    return cards


def clean_title(s):
    s = re.sub(r"[_|｜].*$", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s[:42] + ("…" if len(s) > 42 else "")


def build_text(cards):
    def key(c):
        mm, dd = map(int, c["time"].split("/"))
        return (mm, dd)

    cards.sort(key=lambda c: (key(c), c["score"], c["id"]), reverse=True)
    days = []
    for c in cards:
        if c["time"] not in days:
            days.append(c["time"])
        if len(days) >= DAYS:
            break
    recent = [c for c in cards if c["time"] in days]
    top = sorted(recent, key=lambda c: -c["score"])[:8]
    top.sort(key=lambda c: (key(c), c["score"]), reverse=True)
    brands = sorted({c["brand"] for c in recent})

    lines = [
        f"📰 饮力情报局 · {date.today().strftime('%m月%d日')} 简报",
        f"近 {len(days)} 日新增 {len(recent)} 条 · 覆盖 {len(brands)} 个品牌",
        "",
    ]
    for i, c in enumerate(top, 1):
        lines.append(f"{i}. [{c['time']}] 【{c['brand']}】{clean_title(c['title'])}")
        lines.append(c["url"])
    lines += ["", f"🔗 完整情报站：{SITE}"]
    return "\n".join(lines)


def send(webhook, text):
    payload = json.dumps({"msg_type": "text", "content": {"text": text}}).encode()
    req = urllib.request.Request(
        webhook, data=payload, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        body = r.read().decode("utf-8", "ignore")
    try:
        data = json.loads(body)
    except Exception:
        data = {}
    code = data.get("StatusCode", data.get("code", 0))
    if code not in (0, None):
        raise RuntimeError(f"飞书返回错误: {body[:200]}")
    print("✅ 已推送到飞书")


def main():
    text = build_text(load_cards())
    print(text)
    print("-" * 40)
    if DRY:
        print("（dry-run，未发送）")
        return
    webhook = (os.environ.get("FEISHU_WEBHOOK") or "").strip()
    if not webhook:
        print("⚠️  未配置 FEISHU_WEBHOOK，跳过推送（在仓库 Secrets 中添加即可）")
        return
    send(webhook, text)


if __name__ == "__main__":
    main()
