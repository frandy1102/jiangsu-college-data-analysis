# -*- coding: utf-8 -*-
"""
阳光高考院校库 + 专业介绍 全量采集器 v3
阶段A: 院校列表分页(start=0,20,...) -> 院校主表(含 schId 顺序推断)
阶段B: 每校 detail 页 -> categoryId
阶段C: 每校 listzyjs 页 -> 学科门类 + 专业条目
特性: 断点续传、失败重试、低频限流、原始 HTML(gzip)留存、运行日志

用法:
  python crawl_v3.py list          # 仅阶段A
  python crawl_v3.py majors 1 300  # 阶段B+C 指定 schId 区间
  python crawl_v3.py all           # A 后 B+C 全量
"""
import os
import sys, os, re, json, csv, gzip, time, datetime, traceback
sys.stdout.reconfigure(encoding="utf-8")
from playwright.sync_api import sync_playwright

BASE = "https://gaokao.chsi.com.cn"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = ROOT
DATA = os.path.join(ROOT, "data", "interim")
RAW = os.path.join(DATA, "raw")
os.makedirs(RAW, exist_ok=True)
STATE = os.path.join(OUT, "browser_state.json")
LOG = os.path.join(DATA, "crawl_v3.log")
SCHOOLS_JSON = os.path.join(DATA, "schools.json")
MAJORS_CSV = os.path.join(DATA, "majors.csv")
SCHOOLS_CSV = os.path.join(DATA, "schools.csv")

DELAY = 0.8
MAX_RETRY = 2


def log(msg):
    line = f"[{datetime.datetime.now().isoformat(timespec='seconds')}] {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def save_raw(name, text):
    with gzip.open(os.path.join(RAW, name + ".html.gz"), "wt", encoding="utf-8") as f:
        f.write(text)


def get(ctx, url, tries=MAX_RETRY):
    for k in range(tries + 1):
        try:
            r = ctx.request.get(url, timeout=40000)
            if r.status == 200:
                return r.status, r.text()
            if k == tries:
                return r.status, r.text()
            time.sleep(1.5 * (k + 1))
        except Exception as e:
            if k == tries:
                return None, f"ERR:{type(e).__name__}"
            time.sleep(1.5 * (k + 1))
    return None, None


# ---------------- 阶段 A：院校列表 ----------------
def parse_list(html):
    """解析一页院校列表 -> [{校名, 所在地, 主管部门, 层次, 特性标签, 院校代码, 满意度}]"""
    items = []
    # 按 sch-item 切块（API 版带 @click 属性，含 schId）
    chunks = re.split(r'<div class="sch-item"', html)[1:]
    for ch in chunks:
        name = re.search(r'class="name js-yxk-yxmc"[^>]*>\s*([^<]+?)\s*<', ch)
        if not name:
            continue
        sid = re.search(r'schoolInfo--schId-(\d+)', ch)
        code = re.search(r'/common/xh/(\d+)\.jpg', ch)
        dep = re.search(r'</i>\s*([^\s<]{1,12})\s*<span class="col-line"', ch)
        bm = re.search(r'主管部门：</span>\s*([^<\n]+?)\s*<', ch)
        tags = [t.strip() for t in re.findall(r'class="sch-level-tag"[^>]*>([^<]+)<', ch)]
        LEVELS = ("本科", "高职(专科)", "高职（专科）", "专科")
        level = next((t for t in tags if t in LEVELS), None)
        if level and level.startswith("高职（"):
            level = "高职(专科)"
        sat = re.search(r'class="num text-decoration-none"[^>]*>([\d.]+)<', ch)
        items.append({
            "校名": name.group(1).strip(),
            "院校代码": code.group(1) if code else None,
            "所在地": dep.group(1).strip() if dep else None,
            "主管部门": bm.group(1).strip() if bm else None,
            "层次": level,
            "院校特性": "|".join(t for t in tags if t not in LEVELS) or None,
            "满意度": sat.group(1) if sat else None,
            "_schId_page": sid.group(1) if sid else None,
        })
    return items


def stage_list(ctx):
    allrows, start, page = [], 0, 1
    while start <= 3200:
        url = f"{BASE}/sch/search--ss-on,option-qg,searchType-1,start-{start}.dhtml"
        st, html = get(ctx, url)
        if st != 200 or not html:
            log(f"[列表] start={start} 失败 status={st}")
            start += 20; page += 1; continue
        items = parse_list(html)
        if not items:
            log(f"[列表] start={start} 无数据，结束。共 {len(allrows)} 所")
            break
        for i, it in enumerate(items):
            # 优先用页面内 @click 里的 schId，否则按顺序推断
            it["schId"] = int(it.pop("_schId_page") or (start + i + 1))
            it["列表页"] = page
        allrows.extend(items)
        save_raw(f"list_{start}", html)
        if start % 200 == 0:
            log(f"[列表] start={start} 累计 {len(allrows)} 所")
        start += 20; page += 1
        time.sleep(DELAY)

    with open(SCHOOLS_JSON, "w", encoding="utf-8") as f:
        json.dump(allrows, f, ensure_ascii=False, indent=1)
    if allrows:
        with open(SCHOOLS_CSV, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(allrows[0].keys()))
            w.writeheader(); w.writerows(allrows)
    log(f"[列表] 完成：{len(allrows)} 所 -> {SCHOOLS_CSV}")
    return allrows


# ---------------- 阶段 B+C：每校专业 ----------------
JS_DUMP = """() => {
  const out = [];
  const blocks = document.querySelectorAll('div.yxk-zyjs-tab');
  if (blocks.length) {
    blocks.forEach(blk => {
      const cat = blk.querySelector('.ch-tab .tab-item a');
      const items = [...blk.querySelectorAll('.tab-content li a')].map(a => ({
        name: a.textContent.trim(), href: a.getAttribute('href') || ''}));
      if (cat) out.push({menlei: cat.textContent.trim(), items});
    });
    return out;
  }
  const old = document.querySelector('.tab-container.zyk-zyfb-tab');
  if (old) {
    const cats = [...old.querySelectorAll('.ch-tab .tab-item a')].map(a => a.textContent.trim());
    [...old.querySelectorAll('.tab-content .item-content')].forEach((c, i) => {
      const items = [...c.querySelectorAll('ul li a')].map(a => ({
        name: a.textContent.trim(), href: a.getAttribute('href') || ''}));
      out.push({menlei: cats[i] || null, items});
    });
  }
  return out;
}"""


def parse_zyjs_static(html):
    """纯静态解析专业页：不依赖浏览器渲染"""
    res = []
    # 新版：每个门类一个 tab-container，含一个 .ch-tab 标题 + 一个 item-content
    for blk in re.findall(r'<div class="tab-container zyk-zyfb-tab yxk-zyjs-tab">(.*?)(?=<div class="tab-container zyk-zyfb-tab yxk-zyjs-tab">|$)', html, re.S):
        cat = re.search(r'class="tab-item[^"]*"><a[^>]*>([^<]+)</a>', blk)
        items = [(n.strip(), h) for h, n in
                 re.findall(r'<a href="([^"]*zyk/view\.do[^"]*)"[^>]*>([^<]+)</a>', blk)]
        if cat:
            res.append({"menlei": cat.group(1).strip(), "items": items})
    if res:
        return res
    # 旧版：一个容器多 tab
    m = re.search(r'<div class="tab-container zyk-zyfb-tab">(.*?)</div>\s*</div>\s*</div>', html, re.S)
    if m:
        blk = m.group(1)
        cats = re.findall(r'class="tab-item[^"]*"><a[^>]*>([^<]+)</a>', blk)
        cons = re.findall(r'class="item-content[^"]*">(.*?)</div>', blk, re.S)
        for i, c in enumerate(cons):
            items = [(n.strip(), h) for h, n in
                     re.findall(r'<a href="([^"]*zyk/view\.do[^"]*)"[^>]*>([^<]+)</a>', c)]
            res.append({"menlei": cats[i] if i < len(cats) else None, "items": items})
    return res


def stage_majors(ctx, schools, lo, hi):
    """按 schools 中真实 schId 列表采集，lo/hi 为索引切片（非 schId 数值）"""
    sid_list = [int(s["schId"]) for s in schools][lo - 1: hi]
    smap = {int(s["schId"]): s for s in schools}
    rows, stat = [], {"有数据": 0, "暂无专业": 0, "无入口": 0, "失败": 0}
    ckpt = os.path.join(DATA, f"ckpt_majors_{lo}_{hi}.json")
    done = set(json.load(open(ckpt, encoding="utf-8"))["done"]) if os.path.exists(ckpt) else set()

    for k, sid in enumerate(sid_list, 1):
        if sid in done:
            continue
        s = smap.get(sid, {})
        det_url = f"{BASE}/sch/schoolInfoMain--schId-{sid}.dhtml"
        st, det = get(ctx, det_url)
        if st != 200 or not det:
            stat["失败"] += 1
            log(f"[专业] sid={sid} 详情页失败 {st}")
            time.sleep(DELAY); continue
        save_raw(f"d_{sid}", det)
        m = re.search(r'/sch/listzyjs--schId-(\d+),categoryId-(\d+),mindex-\d+\.dhtml', det)
        if not m:
            stat["无入口"] += 1
            log(f"[专业] sid={sid} {s.get('校名')} 无专业介绍入口")
            done.add(sid); time.sleep(DELAY); continue
        cid = m.group(2)
        zy_url = f"{BASE}/sch/listzyjs--schId-{sid},categoryId-{cid},mindex-3.dhtml"
        st2, zy = get(ctx, zy_url)
        if st2 != 200 or not zy:
            stat["失败"] += 1
            log(f"[专业] sid={sid} 专业页失败 {st2}")
            time.sleep(DELAY); continue
        save_raw(f"z_{sid}", zy)
        blocks = parse_zyjs_static(zy)
        n = sum(len(b["items"]) for b in blocks)
        status = "有数据" if n else ("暂无专业" if "暂无专业" in zy else "无入口")
        stat[status] = stat.get(status, 0) + 1
        now = datetime.datetime.now().isoformat(timespec="seconds")
        for b in blocks:
            for name, href in b["items"]:
                rows.append({
                    "院校代码": s.get("院校代码"), "高校名称": s.get("校名"),
                    "所在地": s.get("所在地"), "主管部门": s.get("主管部门"),
                    "层次": s.get("层次"), "院校特性": s.get("院校特性"),
                    "学科门类": b["menlei"], "专业名称": name,
                    "是否专业类": "是" if name.endswith("类") else "否",
                    "专业详情链接": BASE + href if href.startswith("/") else href,
                    "schId": sid, "categoryId": cid,
                    "来源链接": zy_url, "采集时间": now,
                })
        done.add(sid)
        json.dump({"done": sorted(done)}, open(ckpt, "w", encoding="utf-8"))
        if k % 20 == 0:
            log(f"[专业] {k}/{len(sid_list)} sid={sid} {s.get('校名')} 条目{n} | 累计{len(rows)} | {stat}")
        time.sleep(DELAY)

    # 追加写入 CSV
    if rows:
        new = not os.path.exists(MAJORS_CSV)
        with open(MAJORS_CSV, "a", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            if new:
                w.writeheader()
            w.writerows(rows)
    log(f"[专业] 区间 {lo}-{hi} 完成：新增 {len(rows)} 条 | {stat}")
    return rows, stat


def main():
    # 无参数时默认只采院校列表（安全默认，避免误触全量采集耗时数小时）
    # 用法:
    #   python crawl_v3.py list              仅采全国院校列表
    #   python crawl_v3.py majors 1 300      采指定索引区间的院校专业
    #   python crawl_v3.py all               列表 + 全量专业（耗时约 1 小时）
    mode = sys.argv[1] if len(sys.argv) > 1 else "list"
    log(f"运行模式: {mode}")
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge", headless=False,
                              args=["--disable-blink-features=AutomationControlled"])
        ctx = (b.new_context(storage_state=STATE, locale="zh-CN") if os.path.exists(STATE)
               else b.new_context(locale="zh-CN"))
        pg = ctx.new_page()
        pg.goto(BASE + "/sch/", wait_until="domcontentloaded", timeout=90000)
        pg.wait_for_timeout(6000)
        log(f"会话就绪: {pg.title()}")

        if mode == "list":
            stage_list(ctx)
        elif mode == "majors":
            lo = int(sys.argv[2]) if len(sys.argv) > 2 else 1
            hi = int(sys.argv[3]) if len(sys.argv) > 3 else 100
            schools = json.load(open(SCHOOLS_JSON, encoding="utf-8"))
            stage_majors(ctx, schools, lo, hi)
        else:
            schools = stage_list(ctx)
            stage_majors(ctx, schools, 1, len(schools))

        ctx.storage_state(path=STATE)
        ctx.close(); b.close()


if __name__ == "__main__":
    main()
