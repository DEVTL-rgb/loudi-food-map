"""Local UI for full-model inference. Run with python app.py on Windows x64."""
import webbrowser, json, re, argparse, threading
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from src.engine import load, BASE, recommend, LLM_TAGS
from src.local_llm import parse_preferences, is_available
from src.vision import recognize
from functools import lru_cache

ROWS=load('example.json')['rows']
HTML=BASE/'demo.html'
LOCK=threading.Lock()

@lru_cache(maxsize=32)
def infer(q,cap):
    return parse_preferences(q+'，人均不超过'+str(cap)+'元',LLM_TAGS)

def run(q,cap,area):
    if not 0<cap<=9999 or len(q)>100 or not isinstance(area,str):
        raise ValueError()
    q=q.strip()
    has_model=bool(q and is_available())
    if has_model:
        parsed=infer(q,cap)
        tags=parsed['tags']
        label='本机 Qwen + BGE'
    else:
        tags=[t for t in LLM_TAGS if t in q]
        label='本机 BGE' if q else '按示例人均从低到高'
    if re.search('不吃辣|不要辣|无辣|不能吃辣|不辣|忌辣',q):
        tags=['清淡']
        label+=' · 仍须向门店询问辣度'
    # Only explicit form controls determine budget and region.
    items=recommend(ROWS,q,cap,area,method='balanced',tags=tags)
    return dict(items=items,tags=tags,message=label)

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def respond(self,data,status=200):
        html=isinstance(data,bytes)
        body=data if html else json.dumps(data,ensure_ascii=False).encode('utf8')
        self.send_response(status)
        self.send_header('Content-Type',('text/html' if html else 'application/json')+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        if self.path=='/': self.respond(HTML.read_bytes())
        else: self.respond({},404)
    def do_POST(self):
        own=f'127.0.0.1:{self.server.server_port}'
        if self.headers.get('Host')!=own or self.headers.get('Origin','http://'+own)!='http://'+own:
            return self.respond({},403)
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=(6000000 if self.path=='/photo' else 4096):
                return self.respond({},413)
            data=self.rfile.read(n)
            with LOCK:
                if self.path=='/query':
                    params=json.loads(data)
                    obj=run(params['q'],int(params['cap']),params['area'])
                elif self.path=='/photo':
                    obj=recognize(data)
                else:return self.respond({},404)
        except Exception as e:
            print('请求失败',type(e).__name__)
            return self.respond({'error':'请检查模型或输入格式'},400)
        self.respond(obj)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--no-browser',action='store_true')
    parser.add_argument('--port',type=int,default=0)
    args=parser.parse_args()
    server=ThreadingHTTPServer(('127.0.0.1',args.port),Handler)
    url=f'http://127.0.0.1:{server.server_port}/'
    print('娄底寻味',url,'按 Ctrl+C 结束',flush=True)
    if not args.no_browser:webbrowser.open(url)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()

