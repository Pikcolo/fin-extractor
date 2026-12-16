"""หน้าเว็บดูผลหาช่องกรอบเลขตัวเลข (จำนวนช่อง/การจัดกลุ่มใดก็ได้) ด้วย contour — ต้นแบบของ sections/regions/comb_contour.py

    .venv/Scripts/python -X utf8 scripts/demo/comb_view_app.py [--port 8767]

เปิด http://127.0.0.1:8767 (ผูก 127.0.0.1 เท่านั้น CPU อย่างเดียว ไม่เรียก OCR) เลือกหน้าจาก dropdown ของภาพ final ทั้ง 18 หน้า
ภาพซ้อน: กรอบสีตามกลุ่ม · ตัวเลข = ลำดับช่อง · ช่องมีตัวเลข = เส้นทึบ / ช่องว่าง = เส้นประ · ช่องที่เติมเอง (contour หาไม่เจอ) = สีเทา
ไม่เจอกรอบเลข → วาดสี่เหลี่ยมที่ contour เจอทั้งหมดเป็นสีเทา ให้เห็นว่า contour ได้อะไรมา
ไม่มีตัวปรับ: ตัวหาคิดเกณฑ์จากภาพเอง (comb_contour.py หัวไฟล์)
"""

from __future__ import annotations

import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402

from fin_extractor.config import load_config  # noqa: E402
from fin_extractor.io import read_image  # noqa: E402
from fin_extractor.sections.build import page_images  # noqa: E402
from fin_extractor.sections.regions import comb_measure as cm  # noqa: E402
from fin_extractor.sections.regions.run import RegionConfig  # noqa: E402
from fin_extractor.stages import read_meta  # noqa: E402

import comb_draw as D  # noqa: E402  (scripts/demo/comb_draw.py)

FINAL = ROOT / "data" / "02_preprocess" / "finance_doc_scan" / "default" / "final"
PAGES = page_images(FINAL)
RC, CFG = RegionConfig(), load_config()
_norm: dict[str, np.ndarray] = {}


def page(stem: str) -> np.ndarray:
    if stem not in _norm:
        path = PAGES[stem]
        src_dpi = CFG["loader"]["pdf_dpi"] * float(read_meta(path).get("scale", 1.0))
        _norm[stem] = cm.normalize(read_image(path), src_dpi, RC.cfg)
    return _norm[stem]


def analyse(stem: str, q: dict) -> dict:
    return {"stem": stem, **D.analyse(page(stem))}


def overlay(stem: str, q: dict) -> np.ndarray:
    return D.overlay(page(stem), D.analyse(page(stem)), "full" in q)


def crop(stem: str, i: int, q: dict) -> np.ndarray:
    return D.crop(page(stem), D.analyse(page(stem)), i)


png = D.png


HTML = """<!doctype html><meta charset=utf-8><title>comb view</title>
<style>body{font:14px sans-serif;margin:12px}img{border:1px solid #888;max-width:100%}table{border-collapse:collapse}td,th{border:1px solid #bbb;padding:2px 6px}
.cell{display:inline-block;text-align:center;margin:2px;font-size:12px}.cell img{height:90px}label{margin-right:12px}</style>
<h3>หาช่องกรอบเลขตัวเลข (กี่ช่องก็ได้) ด้วย contour</h3>
<select id=pg></select> <label><input type=checkbox id=full>ภาพเต็มหน้า</label>
<pre id=info></pre><div style="display:flex;gap:16px;flex-wrap:wrap"><div><img id=ov></div><div id=tb></div></div><div id=cr></div>
<script>
const pg=document.getElementById('pg');
function qs(){let q='stem='+pg.value; if(document.getElementById('full').checked)q+='&full=1';return q}
async function load(){const q=qs();const a=await (await fetch('/api/analyse?'+q)).json();
 document.getElementById('ov').src='/overlay?'+q+'&t='+Date.now();
 document.getElementById('info').textContent=a.found?('เจอกรอบเลข '+JSON.stringify(a.comb)+'\\n'+'ช่องที่เติมเอง: '+a.cells.filter(c=>c.filled).map(c=>c.i).join(',')):('ไม่เจอกรอบเลข (สี่เหลี่ยมที่ contour เจอ '+a.rects.length+' อัน วาดสีเทา)');
 let h='<table><tr><th>#<th>กลุ่ม<th>กล่อง x0,y0,x1,y1<th>ตัวเลข<th>เติม</tr>';
 for(const c of a.cells)h+='<tr><td>'+c.i+'<td>'+c.group+'<td>'+c.box.join(',')+'<td>'+(c.digit?'มี ('+c.components+')':'ว่าง')+'<td>'+(c.filled?'ใช่':'')+'</tr>';
 document.getElementById('tb').innerHTML=h+'</table>';
 document.getElementById('cr').innerHTML=a.cells.map(c=>'<div class=cell><img src="/crop?'+q+'&i='+c.i+'"><br>#'+c.i+' g'+c.group+(c.digit?'':' ว่าง')+'</div>').join('')}
fetch('/api/pages').then(r=>r.json()).then(l=>{pg.innerHTML=l.map(s=>'<option>'+s+'</option>').join('');
 pg.value=l.find(s=>s.endsWith('1307'))||l[0];pg.onchange=load;document.getElementById('full').onchange=load;load()});
</script>"""


class Handler(BaseHTTPRequestHandler):
    def _send(self, body: bytes, ctype: str, code: int = 200) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        u = urlparse(self.path)
        q = parse_qs(u.query)
        try:
            if u.path == "/":
                self._send(HTML.encode("utf-8"), "text/html; charset=utf-8")
            elif u.path == "/api/pages":
                self._send(json.dumps(sorted(PAGES)).encode(), "application/json")
            elif u.path == "/api/analyse":
                self._send(json.dumps(analyse(q["stem"][0], q)).encode(), "application/json")
            elif u.path == "/overlay":
                self._send(png(overlay(q["stem"][0], q)), "image/png")
            elif u.path == "/crop":
                self._send(png(crop(q["stem"][0], int(q["i"][0]), q)), "image/png")
            else:
                self._send(b"not found", "text/plain", 404)
        except (KeyError, IndexError, ValueError) as e:
            self._send(f"bad request: {e!r}".encode(), "text/plain", 400)

    def log_message(self, *a) -> None:  # เงียบ
        pass


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8767)
    args = ap.parse_args()
    print(f"http://127.0.0.1:{args.port}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
