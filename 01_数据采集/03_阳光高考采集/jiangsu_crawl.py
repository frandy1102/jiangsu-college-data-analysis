# -*- coding: utf-8 -*-
"""
江苏省本科院校专业采集：按 jiangsu_schools.json 中的真实 schId 顺序采集。
复用 crawl_v3 的会话与解析逻辑。
"""
import sys, os, json, re, time, csv, gzip, datetime
sys.stdout.reconfigure(encoding="utf-8")
from playwright.sync_api import sync_playwright
import crawl_v3 as V

OUT = V.OUT
DATA = V.DATA
STATE = V.STATE
DELAY = 0.7

def main():
    js = json.load(open(os.path.join(DATA, "jiangsu_schools.json"), encoding="utf-8"))
    bk = [s for s in js if s["层次"] == "本科"]
    print(f"江苏本科院校 {len(bk)} 所")

    rows = []
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge", headless=False,
                              args=["--disable-blink-features=AutomationControlled"])
        ctx = (b.new_context(storage_state=STATE, locale="zh-CN") if os.path.exists(STATE)
               else b.new_context(locale="zh-CN"))
        pg = ctx.new_page()
        pg.goto(V.BASE + "/sch/", wait_until="domcontentloaded", timeout=90000)
        pg.wait_for_timeout(6000)
        V.log(f"江苏采集会话就绪: {pg.title()}")

        for k, s in enumerate(bk, 1):
            sid = int(s["schId"])
            det_url = f"{V.BASE}/sch/schoolInfoMain--schId-{sid}.dhtml"
            st, det = V.get(ctx, det_url)
            if st != 200 or not det:
                V.log(f"[江苏] {sid} {s['校名']} 详情失败 {st}"); time.sleep(DELAY); continue
            V.save_raw(f"d_{sid}", det)
            m = re.search(r'/sch/listzyjs--schId-(\d+),categoryId-(\d+),mindex-\d+\.dhtml', det)
            # 详细地址（用于 city）
            addr = re.search(r'class="[^"]*\btxdz\b[^"]*"[^>]*>([^<]*)<', det)
            if not m:
                V.log(f"[江苏] {sid} {s['校名']} 无专业入口"); time.sleep(DELAY); continue
            cid = m.group(2)
            zy_url = f"{V.BASE}/sch/listzyjs--schId-{sid},categoryId-{cid},mindex-3.dhtml"
            st2, zy = V.get(ctx, zy_url)
            if st2 != 200 or not zy:
                V.log(f"[江苏] {sid} {s['校名']} 专业页失败 {st2}"); time.sleep(DELAY); continue
            V.save_raw(f"z_{sid}", zy)
            blocks = V.parse_zyjs_static(zy)
            n = sum(len(x["items"]) for x in blocks)
            now = datetime.datetime.now().isoformat(timespec="seconds")
            for blk in blocks:
                for name, href in blk["items"]:
                    rows.append({
                        "moe_school_id": s["院校代码"], "school_name": s["校名"],
                        "province": s["所在地"], "address": (addr.group(1).strip() if addr else None),
                        "discipline": blk["menlei"], "major_name": name,
                        "is_major_category": "yes" if name.endswith("类") else "no",
                        "spec_url": V.BASE + href if href.startswith("/") else href,
                        "schId": sid, "categoryId": cid,
                        "source_url": zy_url, "collected_at": now,
                    })
            V.log(f"[江苏] {k}/{len(bk)} {s['校名']} 门类{len(blocks)} 条目{n}")
            time.sleep(DELAY)

        ctx.storage_state(path=STATE)
        ctx.close(); b.close()

    cp = os.path.join(DATA, "jiangsu_majors_raw.csv")
    with open(cp, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    V.log(f"江苏专业明细: {len(rows)} 条 -> {cp}")

if __name__ == "__main__":
    main()
