from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
import json,threading,webbrowser
from update import ROOT,update
lock=threading.Lock()
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kw): super().__init__(*args,directory=str(ROOT/'site'),**kw)
    def do_POST(self):
        if self.path!='/api/update': self.send_error(404);return
        if self.headers.get('Origin') not in (None,'http://127.0.0.1:8765','http://localhost:8765'): self.send_error(403);return
        with lock: data=update()
        raw=json.dumps(data,ensure_ascii=False).encode();self.send_response(200);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
    def end_headers(self): self.send_header('Cache-Control','no-store');super().end_headers()
if __name__=='__main__':
    s=ThreadingHTTPServer(('127.0.0.1',8765),Handler);webbrowser.open('http://127.0.0.1:8765');print('http://127.0.0.1:8765');s.serve_forever()
