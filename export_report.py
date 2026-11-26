"""Ekspor laporan Markdown ke PDF A4. Dependensi: requirements-dev.txt."""
from pathlib import Path
import markdown
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
source = ROOT / 'docs' / 'LAPORAN_UTS.md'
output = source.with_suffix('.pdf')
body = markdown.markdown(source.read_text(encoding='utf-8-sig'), extensions=['tables', 'fenced_code'])
style = '''
@page { size: A4; margin: 20mm 16mm; }
body { font-family: Arial, sans-serif; font-size: 10pt; line-height: 1.65; color: #243b31; }
h1 { font-size: 23pt; line-height: 1.3; color: #15574c; margin-bottom: 20px; }
h2 { font-size: 15pt; color: #15574c; border-bottom: 1px solid #dae7de; padding-bottom: 8px; margin-top: 30px; }
h3 { font-size: 11pt; margin-top: 22px; }
h1,h2,h3 { break-after: avoid; }
table { border-collapse: collapse; width: 100%; font-size: 8pt; margin: 16px 0; }
td,th { padding: 7px 9px; border: 1px solid #dae6dd; text-align: left; }
th { background: #edf4ee; }
tr,pre { break-inside: avoid; }
pre { background: #f4f7f3; padding: 15px; font-size: 8pt; white-space: pre-wrap; }
code { font-family: Consolas, monospace; font-size: 8pt; }
p,li { orphans: 3; widows: 3; }
'''
html = f'<!doctype html><html lang="id"><head><meta charset="utf-8"><title>Laporan UTS NusaBahasa</title><style>{style}</style></head><body>{body}</body></html>'
with sync_playwright() as p:
    browser = p.chromium.launch(channel='chrome', headless=True)
    page = browser.new_page()
    page.set_content(html)
    page.pdf(path=str(output), format='A4', print_background=True, display_header_footer=True,
             header_template='<div></div>', footer_template='<div style="font-size:8px;color:#879785;width:100%;text-align:center">NusaBahasa · Laporan UTS NLP &nbsp;|&nbsp; <span class="pageNumber"></span> / <span class="totalPages"></span></div>')
    browser.close()
print(output)
