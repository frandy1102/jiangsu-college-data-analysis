# -*- coding: utf-8 -*-
"""
采集教育部《全国普通高等学校名单》全量 148 页。
来源: https://hudong.moe.gov.cn/qggxmd/
接口: getDataIndex.jsp?listid=10000101&page=N
输出: data/moe_school_list.csv / .json，原始页 data/raw_moe/page_N.html
"""
import os
import sys, os, re, csv, json, time, ssl, urllib.request, datetime, hashlib
sys.stdout.reconfigure(encoding="utf-8")

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0"}
BASE = "https://hudong.moe.gov.cn/school/wcmdata/getDataIndex.jsp?listid=10000101"

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "interim")
RAWM = os.path.join(DATA, "raw_moe")
os.makedirs(RAWM, exist_ok=True)
LOG = os.path.join(DATA, "moe_list.log")


def log(m):
    line = f"[{datetime.datetime.now().isoformat(timespec='seconds')}] {m}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def fetch(page):
    req = urllib.request.Request(BASE + f"&page={page}", headers=UA)
    with urllib.request.urlopen(req, timeout=60, context=CTX) as r:
        return r.status, r.read().decode("utf-8", "ignore")


def rows_of(html):
    out = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S):
        tds = [re.sub(r"<[^>]+>", "", x).strip() for x in
               re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        if len(tds) >= 6 and tds[1]:
            out.append(tds)
    return out


def main():
    allrows = []
    page = 1
    while page <= 200:
        try:
            st, h = fetch(page)
        except Exception as e:
            log(f"page={page} 失败 {type(e).__name__}: {e}")
            page += 1
            continue
        open(os.path.join(RAWM, f"page_{page}.html"), "w", encoding="utf-8").write(h)
        rs = rows_of(h)
        if not rs:
            log(f"page={page} 无数据，结束")
            break
        for t in rs:
            allrows.append({
                "序号": t[0], "学校名称": t[1], "学校标识码": t[2],
                "主管部门": t[3], "所在地": t[4], "办学层次": t[5],
                "备注": t[6] if len(t) > 6 else "",
                "来源页": page,
            })
        if page % 20 == 0:
            log(f"page={page} 累计 {len(allrows)}")
        page += 1
        time.sleep(0.25)

    # 去重（同一标识码只留一条）
    seen, uniq = set(), []
    for r in allrows:
        k = r["学校标识码"]
        if k in seen:
            continue
        seen.add(k); uniq.append(r)

    p = os.path.join(DATA, "moe_school_list.csv")
    with open(p, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(uniq[0].keys()))
        w.writeheader(); w.writerows(uniq)
    json.dump(uniq, open(os.path.join(DATA, "moe_school_list.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    js = [r for r in uniq if "江苏" in r["所在地"]]
    bk = [r for r in js if r["办学层次"] == "本科"]
    log(f"完成：全量 {len(allrows)} 行 / 去重 {len(uniq)} 所 | 江苏 {len(js)} 所（本科 {len(bk)}）")
    print("\n江苏本科前 10:")
    for r in bk[:10]:
        print("  ", r["学校标识码"], r["学校名称"], "|", r["主管部门"], "|", r["所在地"], "|", r["备注"])


if __name__ == "__main__":
    main()
