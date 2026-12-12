"""纸鱼 PDF · single-user loopback server."""
import json
import os
import sys
import time
import threading
import webbrowser
import urllib.request
from pathlib import Path
from contextlib import asynccontextmanager
import asyncio

if sys.stdout is None:
    sys.stdout = sys.stderr = open(os.devnull, 'w')

from fastapi import FastAPI, UploadFile, Form, Request
from fastapi.responses import Response, JSONResponse
from fastapi.staticfiles import StaticFiles
import uvicorn
from engine import convert, preview, InputError, read_pdf, pages

HOST = '127.0.0.1'
PORT = int(os.environ.get('PAPERFISH_PORT', 18744))
base = f'http://{HOST}:{PORT}'
lock = threading.Lock()
last_seen = time.monotonic()
server = None


@asynccontextmanager
async def lifespan(app):
    async def idle():
        while True:
            await asyncio.sleep(30)
            if server and not lock.locked() and time.monotonic() - last_seen > 1200:
                server.should_exit = True

    timer = asyncio.create_task(idle())
    if '--no-browser' not in sys.argv:
        threading.Timer(0.45, webbrowser.open, args=[base]).start()
    yield
    timer.cancel()


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)


@app.middleware('http')
async def local(request: Request, call_next):
    global last_seen
    h = request.headers
    if h.get('host') != base[7:] or h.get('origin', base) != base:
        return Response(status_code=403)
    if request.method == 'POST' and h.get('x-paperfish') != 'local':
        return Response(status_code=403)
    last_seen = time.monotonic()
    res = await call_next(request)
    res.headers.update({'Cache-Control':'no-store', 'X-Content-Type-Options':'nosniff',
                        'Content-Security-Policy':"default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"})
    last_seen = time.monotonic()
    return res


@app.get('/ping')
def ping():
    return Response('PaperFish-local-1',headers={'X-PaperFish-Version':'7'})


@app.post('/run/{tool}')
def run(tool: str, files: list[UploadFile], settings: str = Form('{}'), editor_data: UploadFile | None = None):
    try:
        with lock:  # MuPDF does not support concurrent document access across threads
            opts = json.loads(settings)
            # Keep large pictures out of Starlette's size-limited text fields.
            if tool == 'edit' and editor_data is not None:
                try:
                    opts['editor'] = json.load(editor_data.file)
                except (ValueError, UnicodeError):
                    raise InputError('无法读取编辑内容，请重新保存。')
            data = [item.file.read() for item in files]
            if not data or any(not b for b in data):
                raise InputError('请选择内容非空的文件。')
            if tool == 'preview':
                return JSONResponse(preview(data[0], opts))
            if tool == 'review':
                from mathocr import analyze
                import base64
                doc=read_pdf(data[0])
                results=[]
                for i in pages(opts.get('pages'),len(doc)):
                    _,formulas=analyze(doc[i],opts)
                    results.extend(dict(key=f['key'],page=f['page'],code=f['code'],number=f.get('number'),
                                        image=base64.b64encode(f['image']).decode()) for f in formulas)
                return JSONResponse(results)
            out, ext = convert(tool, data, opts)
            return Response(out, media_type='application/octet-stream', headers={'X-Extension':ext})
    except InputError as exc:
        return JSONResponse({'error':str(exc)}, status_code=400)
    except Exception as exc:
        if '--debug' in sys.argv:
            import traceback
            traceback.print_exc()
        return JSONResponse({'error':'处理失败。请检查文件是否完整、格式正确，或换一个文件重试。'}, status_code=400)


app.mount('/', StaticFiles(directory=Path(__file__).parent/'web', html=True))

if __name__ == '__main__':
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(base+'/ping',timeout=.6) as reply:
            if reply.read(64) == b'PaperFish-local-1':
                if '--no-browser' not in sys.argv:
                    webbrowser.open(base)
                sys.exit(0)
    except OSError:
        pass
    server = uvicorn.Server(uvicorn.Config(app, host=HOST, port=PORT, log_level='warning', access_log=False, proxy_headers=False))
    server.run()
