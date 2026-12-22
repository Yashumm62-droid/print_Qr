"""QR Print: phone se file bhejo, computer par print karo (same Wi-Fi)."""
import hashlib, hmac, io, json, os, re, secrets, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

import qrcode, qrcode.image.svg

PORT = int(os.environ.get("PORT", 8000))
MAX_MB = 25
ROOT = Path(__file__).parent
STORE = ROOT / "prints"
STORE.mkdir(exist_ok=True)
TOKEN = os.environ.get("QR_TOKEN", "")
PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
if len(TOKEN) < 8 or len(PASSWORD) < 6:
    raise SystemExit("QR_TOKEN (8+ akshar) aur ADMIN_PASSWORD (6+ akshar) set karo")
SESSION = hmac.new(PASSWORD.encode(), b"own:" + TOKEN.encode(), hashlib.sha256).hexdigest()


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return socket.gethostbyname(socket.gethostname())
    finally:
        s.close()


CSS = """<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
*{box-sizing:border-box}
body{margin:0;background:#eef1f4;color:#14213d;font:16px/1.5 "Trebuchet MS",system-ui,sans-serif}
header{background:#14213d;color:#fff;padding:14px 20px;font-size:22px;font-weight:bold;
 border-bottom:6px solid;border-image:linear-gradient(90deg,#00a6d6 33%,#d6196f 33% 66%,#ffd100 66%) 1}
main{max-width:1000px;margin:auto;padding:16px}
.box{background:#fff;border:1px solid #cdd5df;border-radius:6px;padding:14px;margin-bottom:12px}
button,select,input,.btn{font:inherit;padding:9px 14px;border-radius:5px;border:1px solid #8d99ae;background:#fff;color:inherit}
button,.btn{cursor:pointer;text-decoration:none;display:inline-block}
.go{background:#d6196f;border-color:#d6196f;color:#fff;font-weight:bold}
.row{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:8px 0}
label{display:flex;gap:8px;align-items:center}
[hidden]{display:none!important}
</style>"""

PHONE = CSS + """<header>Print ke liye bhejo</header><main>
<div class="box"><input id="who" placeholder="Aapka naam" maxlength="40">
<p><input type="file" id="pick" accept="image/*,application/pdf" multiple></p>
<div id="msg" role="status">Photo ya PDF chuno.</div></div>
<div id="work" hidden>
<div class="box" id="editor">
<canvas id="cv" style="max-width:100%;touch-action:none;display:block;margin:auto"></canvas>
<p>Crop ke liye photo par ungli kheencho.</p>
<div class="row"><button id="crop">Crop karo</button><button id="rot">Ghumao</button>
<button id="flip">Ulta (mirror)</button><button id="reset">Reset</button></div>
<label>Roshni <input type="range" id="bri" min="-80" max="80" value="0"></label>
<label>Contrast <input type="range" id="con" min="-80" max="80" value="0"></label>
<label><input type="checkbox" id="bw"> Black &amp; white</label></div>
<div class="box"><div class="row">
<label>Copies <input type="number" id="copies" value="1" min="1" max="50" style="width:80px"></label>
<select id="color"><option value="color">Color</option><option value="bw">Black &amp; white</option></select>
<select id="size"><option>A4</option><option>A5</option><option value="4x6">4x6 photo</option></select>
<select id="fit"><option value="contain">Poori photo dikhe</option><option value="cover">Page bhar do (kinare kat sakte hain)</option></select>
</div><button class="go" id="send">Computer par bhejo</button></div></div></main>
<script>
const $=i=>document.getElementById(i),T=new URLSearchParams(location.search).get('t');
let files=[],file,orig,base,sel,start;
const make=(w,h)=>Object.assign(document.createElement('canvas'),{width:Math.round(w),height:Math.round(h)});
$('pick').onchange=e=>{files=[...e.target.files];next()};
async function next(){
 file=files.shift();sel=null;$('work').hidden=!file;if(!file)return;
 $('msg').textContent='Ab: '+file.name;
 const pdf=file.type==='application/pdf';$('editor').hidden=pdf;$('fit').hidden=pdf;
 if(pdf)return;
 const img=new Image();img.src=URL.createObjectURL(file);
 try{await img.decode()}catch(e){$('msg').textContent='Ye photo nahi khuli. JPG ya PNG chuno.';$('work').hidden=true;return}
 const k=Math.min(1,2500/Math.max(img.width,img.height));
 orig=make(img.width*k,img.height*k);
 const x=orig.getContext('2d');x.fillStyle='#fff';x.fillRect(0,0,orig.width,orig.height);
 x.drawImage(img,0,0,orig.width,orig.height);reset();
}
function reset(){base=orig;sel=null;$('bri').value=$('con').value=0;$('bw').checked=false;draw()}
function render(max){
 const k=Math.min(1,max/Math.max(base.width,base.height)),c=make(base.width*k,base.height*k),x=c.getContext('2d');
 x.drawImage(base,0,0,c.width,c.height);
 const d=x.getImageData(0,0,c.width,c.height),p=d.data,b=+$('bri').value,n=+$('con').value*2,
 f=259*(n+255)/(255*(259-n)),g=$('bw').checked;
 for(let i=0;i<p.length;i+=4){
  const l=.3*p[i]+.59*p[i+1]+.11*p[i+2];
  for(let j=0;j<3;j++)p[i+j]=f*((g?l:p[i+j])-128)+128+b;
 }
 x.putImageData(d,0,0);return c;
}
function draw(){
 const c=render(900),v=$('cv'),x=v.getContext('2d');v.width=c.width;v.height=c.height;x.drawImage(c,0,0);
 if(sel){x.strokeStyle='#d6196f';x.lineWidth=4;x.strokeRect(sel.x*v.width,sel.y*v.height,sel.w*v.width,sel.h*v.height)}
}
const pos=e=>{const r=$('cv').getBoundingClientRect(),f=n=>Math.max(0,Math.min(1,n));
 return[f((e.clientX-r.left)/r.width),f((e.clientY-r.top)/r.height)]};
$('cv').onpointerdown=e=>{start=pos(e);$('cv').setPointerCapture(e.pointerId)};
$('cv').onpointermove=e=>{if(!start)return;const[a,b]=pos(e);
 sel={x:Math.min(a,start[0]),y:Math.min(b,start[1]),w:Math.abs(a-start[0]),h:Math.abs(b-start[1])};draw()};
$('cv').onpointerup=$('cv').onpointercancel=()=>start=null;
$('crop').onclick=()=>{if(!sel||sel.w<.05||sel.h<.05)return;
 const c=make(base.width*sel.w,base.height*sel.h);
 c.getContext('2d').drawImage(base,sel.x*base.width,sel.y*base.height,c.width,c.height,0,0,c.width,c.height);
 base=c;sel=null;draw()};
$('rot').onclick=()=>{const c=make(base.height,base.width),x=c.getContext('2d');
 x.translate(c.width,0);x.rotate(Math.PI/2);x.drawImage(base,0,0);base=c;sel=null;draw()};
$('flip').onclick=()=>{const c=make(base.width,base.height),x=c.getContext('2d');
 x.translate(c.width,0);x.scale(-1,1);x.drawImage(base,0,0);base=c;sel=null;draw()};
$('reset').onclick=reset;$('bri').oninput=$('con').oninput=$('bw').onchange=draw;
$('send').onclick=async()=>{
 $('send').disabled=true;$('msg').textContent='Bhej rahe hain...';
 try{
  const body=$('editor').hidden?file:await new Promise(r=>render(2500).toBlob(r,'image/jpeg',.92));
  const q=new URLSearchParams({t:T,name:file.name,who:$('who').value});
  for(const k of['copies','color','size','fit'])q.set(k,$(k).value);
  const res=await fetch('/upload?'+q,{method:'POST',body});
  if(!res.ok)throw Error(await res.text());
  if(files.length)await next();else{$('work').hidden=true;$('pick').value='';$('msg').textContent='Pahunch gaya. Counter par print le lo.'}
 }catch(e){$('msg').textContent='Nahi gaya: '+e.message}
 $('send').disabled=false;
};
</script>"""

DASH = CSS + """<header>Print counter</header><main style="display:flex;flex-wrap:wrap;gap:16px;align-items:start">
<div class="box" style="width:280px;text-align:center"><img src="/qr.svg" alt="Upload QR" style="width:100%">
<b>Scan karke file bhejo</b><p>Phone usi Wi-Fi par hona chahiye.</p><small>__URL__</small></div>
<div style="flex:1;min-width:300px" id="list"></div></main>
<script>
const el=(t,p,text)=>{const e=document.createElement(t);if(text)e.textContent=text;p.append(e);return e};
let last;
async function load(){
 try{
  const jobs=await(await fetch('/jobs')).json(),s=JSON.stringify(jobs);if(s===last)return;last=s;
  const L=document.getElementById('list');L.textContent='';
  if(!jobs.length)el('div',L,'Abhi koi file nahi. Customer se QR scan karwao.').className='box';
  for(const j of jobs){
   const b=el('div',L);b.className='box';b.style.display='flex';b.style.gap='12px';
   if(!j.pdf){const i=el('img',b);i.src='/file/'+j.id;i.style.cssText='width:90px;height:90px;object-fit:contain'}
   const d=el('div',b);el('b',d,(j.who||'Customer')+': '+j.name);
   el('div',d,[j.copies+' copy',j.color==='bw'?'Black & white':'Color',j.size,j.pdf?'PDF':''].filter(Boolean).join(', ')+(j.printed?' (print ho chuka)':''));
   const r=el('div',d);r.className='row';
   el('button',r,'Print karo').className='go';r.lastChild.onclick=()=>print_(j);
   const a=el('a',r,'Kholo');a.className='btn';a.href='/file/'+j.id;a.target='_blank';
   el('button',r,'Hatao').onclick=()=>act('delete',j.id);
  }
 }catch(e){last='';document.getElementById('list').textContent='Server band hai. START.bat dobara chalao.'}
}
async function act(a,id){await fetch('/'+a+'/'+id,{method:'POST',headers:{'X-App':'1'}});load()}
function print_(j){
 document.querySelectorAll('iframe').forEach(f=>f.remove());
 const f=document.createElement('iframe');f.style.cssText='position:fixed;left:-9999px;width:800px;height:1000px';
 f.onload=()=>{const go=()=>{f.contentWindow.focus();f.contentWindow.print();act('done',j.id)};
  if(j.pdf){setTimeout(go,700);return}
  const d=f.contentDocument,i=d.images[0],wide=i.naturalWidth>i.naturalHeight;
  let size=j.size==='4x6'?(wide?'6in 4in':'4in 6in'):j.size+(wide?' landscape':' portrait');
  const s=d.createElement('style');s.textContent='@page{size:'+size+';margin:0}';d.head.append(s);go()};
 if(j.pdf)f.src='/file/'+j.id;
 else f.srcdoc='<style>body{margin:0}img{display:block;width:100vw;height:99.5vh;break-inside:avoid;object-fit:'+j.fit+
  ';padding:'+(j.fit==='cover'?0:'6mm')+';box-sizing:border-box;filter:grayscale('+(j.color==='bw'?1:0)+')}</style>'+
  ('<img src="/file/'+j.id+'">').repeat(j.copies);
 document.body.append(f);
}
load();setInterval(load,2000);
</script>"""


LOGIN = CSS + """<header>Print counter</header><main><form class="box" method="post" action="/login">
<p><b>Owner login</b></p><p><input type="password" name="p" placeholder="Password" autofocus></p>
<!--e--><button class="go">Login karo</button></form></main>"""


class App(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, body, kind="text/html; charset=utf-8", code=200):
        if isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def is_owner(self):
        m = re.search(r"own=([0-9a-f]{64})", self.headers.get("Cookie", ""))
        return bool(m) and secrets.compare_digest(m[1], SESSION)

    def token_ok(self, q):
        return secrets.compare_digest(q.get("t", [""])[0].encode(), TOKEN.encode())

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        url = f"{self.headers.get('X-Forwarded-Proto', 'http')}://{self.headers.get('Host')}/u?t={TOKEN}"
        if u.path == "/u" and self.token_ok(q):
            return self.send(PHONE)
        if not self.is_owner():
            return self.send(LOGIN) if u.path == "/" else self.send("QR dobara scan karo.", code=403)
        if u.path == "/":
            return self.send(DASH.replace("__URL__", url))
        if u.path == "/qr.svg":
            buf = io.BytesIO()
            qrcode.make(url, image_factory=qrcode.image.svg.SvgPathFillImage).save(buf)
            return self.send(buf.getvalue(), "image/svg+xml")
        if u.path == "/jobs":
            for old in STORE.glob("*.json"):  # 24 ghante baad file apne aap hat jati hai
                if time.time() - old.stat().st_mtime > 86400:
                    old.unlink()
                    (STORE / old.stem).unlink(missing_ok=True)
            jobs = [json.loads(p.read_text()) for p in sorted(STORE.glob("*.json"))]
            return self.send(json.dumps(jobs), "application/json")
        m = re.fullmatch(r"/file/([0-9a-f-]+)", u.path)
        if m and (STORE / m[1]).exists():
            data = (STORE / m[1]).read_bytes()
            return self.send(data, "application/pdf" if data[:4] == b"%PDF" else "image/jpeg")
        self.send("Nahi mila", code=404)

    def do_POST(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        get = lambda k, d="": q.get(k, [d])[0]
        if u.path == "/login":
            n = min(int(self.headers.get("Content-Length") or 0), 500)
            pw = parse_qs(self.rfile.read(n).decode()).get("p", [""])[0]
            if secrets.compare_digest(pw.encode(), PASSWORD.encode()):
                secure = "; Secure" if self.headers.get("X-Forwarded-Proto") == "https" else ""
                self.send_response(303)
                self.send_header("Set-Cookie", f"own={SESSION}; HttpOnly; SameSite=Strict; Path=/; Max-Age=2592000{secure}")
                self.send_header("Location", "/")
                self.send_header("Content-Length", "0")
                return self.end_headers()
            time.sleep(1.5)
            return self.send(LOGIN.replace("<!--e-->", "<p>Password galat hai.</p>"), code=401)
        if u.path == "/upload" and self.token_ok(q):
            n = int(self.headers.get("Content-Length") or 0)
            if not 0 < n <= MAX_MB * 1024 * 1024:
                return self.send(f"File {MAX_MB} MB se chhoti honi chahiye", code=413)
            data = self.rfile.read(n)
            pdf = data[:4] == b"%PDF"
            if not (pdf or data[:3] == b"\xff\xd8\xff"):
                return self.send("Sirf photo ya PDF", code=415)
            jid = f"{int(time.time() * 1000)}-{secrets.token_hex(3)}"
            copies = get("copies", "1")
            job = dict(id=jid, pdf=pdf, name=get("name")[:80], who=get("who")[:40],
                       copies=max(1, min(50, int(copies) if copies.isdigit() else 1)),
                       color="bw" if get("color") == "bw" else "color",
                       size=get("size") if get("size") in ("A4", "A5", "4x6") else "A4",
                       fit="cover" if get("fit") == "cover" else "contain", printed=False)
            (STORE / jid).write_bytes(data)
            (STORE / f"{jid}.json").write_text(json.dumps(job))
            return self.send("ok")
        m = re.fullmatch(r"/(delete|done)/([0-9a-f-]+)", u.path)
        if m and self.is_owner() and self.headers.get("X-App"):
            meta = STORE / f"{m[2]}.json"
            if meta.exists():
                if m[1] == "delete":
                    meta.unlink()
                    (STORE / m[2]).unlink(missing_ok=True)
                else:
                    meta.write_text(json.dumps({**json.loads(meta.read_text()), "printed": True}))
            return self.send("ok")
        self.send("Allowed nahi", code=403)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", PORT), App)
    print(f"Chal raha hai, port {PORT}")
    server.serve_forever()
