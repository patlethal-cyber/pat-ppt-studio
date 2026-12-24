"""Build a local, self-contained proof sheet from already rendered PNG/JPEGs."""
import argparse
import base64
from pathlib import Path

HEADER = """<!doctype html>
<html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>演示文稿审阅</title>
<style>
*{box-sizing:border-box}
body{font:16px/1.55 system-ui,sans-serif;color:#26282d;margin:0;background:#f4f3ee}
header{padding:18px 4vw;background:#fff;border-bottom:1px solid #ccc}
h1{font:600 25px/1.4 system-ui,sans-serif;margin:0 0 6px}
p{margin:0 0 10px}nav{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
button{font:inherit;background:white;border:1px solid #aeb2b7;color:#24272c;padding:6px 13px;border-radius:4px;cursor:pointer}
button[aria-pressed=true]{background:#183e57;color:white}
main{display:grid;padding:22px 4vw;gap:18px;grid-template-columns:repeat(2,minmax(0,1fr))}
main.wide{grid-template-columns:1fr}
figure{margin:0}img{display:block;width:100%;height:auto}
.frame{overflow:hidden;width:100%;padding:0;border:0;box-shadow:0 1px 6px #1b253217}
.blurred main img,.blurred dialog img{filter:grayscale(1) blur(6px)}
figcaption{margin:5px 0;font:14px/1.5 ui-monospace,monospace;color:#515a61}
dialog{width:96vw;max-width:96vw;border:0;padding:12px;border-radius:5px}
dialog::backdrop{background:#16181de6}dialog img{max-height:80vh;object-fit:contain}
dialog nav{justify-content:center;margin-top:8px}
@media(max-width:680px){main{grid-template-columns:1fr}h1{font-size:21px}}
</style>
<header><h1>第一眼看见了什么？</h1>
<p>先复述主旨，描述画风，再核对原要求。点击图片放大，方向键切页，Esc 退出。</p>
<nav><button id="blur" aria-pressed="false">模糊看主次</button>
<button id="wide" aria-pressed="false">单栏细看</button>
<span>观察视觉重点、证据关系和跨页节奏</span></nav></header>
<main>"""
FOOTER = """</main><dialog aria-label="大图审阅">
<img alt="放大原页"><nav><button id="prev">上一页</button>
<span id="count" aria-live="polite"></span><button id="next">下一页</button>
<button id="close">关闭</button></nav></dialog>
<script>
const el=id=>document.getElementById(id), d=document.querySelector('dialog');
const pages=Array.from(document.querySelectorAll('main img'));
let current=0;
function show(i) {
 current=Math.max(0,Math.min(pages.length-1,i));
 d.querySelector('img').src=pages[current].src;
 el('count').textContent=(current+1)+' / '+pages.length;
 el('prev').disabled=current===0;el('next').disabled=current===pages.length-1;
 if(!d.open)d.showModal();
}
for(const [id,target,cls] of [['blur',document.body,'blurred'],['wide',document.querySelector('main'),'wide']]){
 el(id).onclick=()=>el(id).setAttribute('aria-pressed',String(target.classList.toggle(cls)));
}
pages.forEach((img,i)=>img.parentElement.onclick=()=>show(i));
el('prev').onclick=()=>show(current-1);el('next').onclick=()=>show(current+1);
el('close').onclick=()=>d.close();
d.onkeydown=e=>{
 if(e.key==='ArrowRight'||e.key==='ArrowLeft'){
  e.preventDefault();show(current+(e.key==='ArrowRight'?1:-1));
 }
};
</script></html>"""


def media_type(path):
    with path.open("rb") as src:
        magic = src.read(8)
    if magic == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if magic.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    raise ValueError(f"Expected a PNG or JPEG: {path.name}")


def build(images, output):
    if output.suffix.lower() != '.html' or not images:
        raise ValueError("Use an .html destination and at least one slide image")
    # Keep presentation order explicit. No source filenames, prompts or intent labels.
    sources = [(path, media_type(path)) for path in images]
    with output.open("x", encoding="utf-8") as stream:
        stream.write(HEADER)
        for n, (path, mime) in enumerate(sources, 1):
            data = base64.b64encode(path.read_bytes()).decode("ascii")
            stream.write(f'<figure><button class="frame"><img alt="第 {n} 幅" '
                         f'src="data:{mime};base64,{data}"></button>'
                         f'<figcaption>{n:02d} / {len(images):02d}</figcaption></figure>')
        stream.write(FOOTER)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("images", type=Path, nargs="+", help="PNG or JPEG paths in display order")
    args = parser.parse_args()
    try:
        build(args.images, args.output)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
