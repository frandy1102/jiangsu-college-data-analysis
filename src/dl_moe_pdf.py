# -*- coding: utf-8 -*-
"""下载教育部 2025 本科专业目录 PDF，并尝试提取表格。"""
import os
import sys, os, urllib.request
sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "interim")
os.makedirs(DATA, exist_ok=True)
URL = "http://www.moe.gov.cn/srcsite/A08/moe_1034/s4930/202504/W020250422312780837078.pdf"
DST = os.path.join(DATA, "moe_benke_mulu_2025.pdf")

req = urllib.request.Request(URL, headers={
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0",
    "Referer": "http://www.moe.gov.cn/srcsite/A08/moe_1034/s4930/202504/t20250422_1188239.html",
})
with urllib.request.urlopen(req, timeout=120) as r:
    data = r.read()
    print("HTTP", r.status, r.headers.get("content-type"), len(data), "bytes")
open(DST, "wb").write(data)

import hashlib
print("SHA256:", hashlib.sha256(data).hexdigest())
print("保存:", DST)

# 试提取
for lib in ("pdfplumber", "fitz", "PyPDF2"):
    try:
        __import__(lib)
        print("可用库:", lib)
    except ImportError:
        print("缺失:", lib)
