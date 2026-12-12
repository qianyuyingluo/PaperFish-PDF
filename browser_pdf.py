"""Print a self-contained HTML upload using an isolated, offline browser.

The entry point intentionally accepts bytes, not a path or URL. The document is
served once by Playwright's interception layer on a synthetic HTTPS origin so
secure-context APIs such as WebGPU work without exposing the local filesystem.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import re
import subprocess
import sys
import time


_LAYOUTS = {"auto", "screen", "a4", "landscape"}
_SOURCE = "https://paperfish.invalid/document.html"
_CSP = "; ".join([
    "sandbox allow-scripts allow-same-origin",
    "default-src 'none'",
    "script-src 'unsafe-inline' 'unsafe-eval' blob: data:",
    "style-src 'unsafe-inline' blob: data:",
    "img-src blob: data:",
    "font-src blob: data:",
    "media-src blob: data:",
    "worker-src blob: data:",
    "connect-src blob: data:",
    "form-action 'none'",
    "base-uri 'none'",
    "frame-ancestors 'none'",
])
_HEADERS = {
    "Content-Security-Policy": _CSP,
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
    "X-DNS-Prefetch-Control": "off",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), usb=(), payment=()",
}
# Polling the rendered state avoids changing the page's timer, worker or canvas APIs.
# A bounded wait is necessary for pages with a clock or a continuous animation.
_STATE = r"""() => {
  const root = document.documentElement, body = document.body;
  const visible = el => el.getClientRects().length && getComputedStyle(el).visibility !== "hidden";
  const statuses = [...document.querySelectorAll('[role="status"],[aria-live],output,.loading')]
      .filter(visible).map(el => el.textContent.trim()).join(' ').slice(0, 2000);
  const pending = /(?:\b(?:loading|calculating|computing|rendering|initiali[sz]ing|processing)\b|正在(?:加载|计算|生成|初始化|处理|渲染)|(?:加载|计算|生成|初始化|处理|渲染)中)/i;
  const dynamic = !!document.scripts.length;
  const busy = dynamic && (pending.test(statuses) ||
      [...document.querySelectorAll('[aria-busy="true"],progress:not([value])')].some(visible));
  const canvases = [...document.querySelectorAll('canvas')].filter(visible);
  // A worker may paint into the canvas without updating the DOM or any status.
  // Sample a small copy only. Calling getContext on a source canvas could
  // prevent it from acquiring a different context type during initialization.
  const pixels = canvases.slice(0, 6).map(el => {
    if (!el.width || !el.height) return 0;
    try {
      const copy = document.createElement('canvas');
      copy.width = copy.height = 12;
      const context = copy.getContext('2d', {willReadFrequently:true});
      context.drawImage(el,0,0,12,12);
      return context.getImageData(0,0,12,12).data.reduce((s,v) => (s*31 + v) | 0, 0);
    } catch { return null; }
  });
  const images = [...document.images];
  const text = (body?.innerText || '').trim();
  const waiting = images.some(img => !img.complete && img.loading !== 'lazy') ||
      document.fonts.status === 'loading' || document.readyState !== 'complete';
  const height = Math.ceil(Math.max(root.getBoundingClientRect().height,
      body?.getBoundingClientRect().bottom || 0, root.scrollHeight > innerHeight ? root.scrollHeight : 0));
  const width = Math.max(innerWidth, root.scrollWidth, body?.scrollWidth || 0);
  return {width, height, busy, waiting, dynamic, blankCanvas: pixels.includes(0),
          canvas: canvases.length,
          empty: !text && !canvases.length && !document.querySelector('svg,img,video,canvas') &&
                 !body?.children.length,
          signature: [width,height,text.length,text.slice(-256),statuses,
                      pixels,images.map(el=>el.naturalWidth)]};
}"""
_PRINT_CSS = """
* { -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important; }
input::-webkit-inner-spin-button, input::-webkit-outer-spin-button { display: none !important; }
tr, img, canvas, svg { break-inside: avoid; }
h1, h2, h3, h4 { break-after: avoid; }
"""


class RenderError(Exception):
    """A short, user-facing render error safe to send back to the local UI."""


def html_to_pdf(raw: bytes, options: dict) -> bytes:
    """Convert bytes to PDF, with a hard process timeout for unresponsive JS."""
    from engine import InputError

    layout = options.get("html_layout", "auto")
    try:
        wait = float(options.get("html_wait") or 0)
        if not math.isfinite(wait) or not 0 <= wait <= 30 or layout not in _LAYOUTS:
            raise ValueError
    except (ValueError, TypeError):
        raise InputError("请选择有效的页面布局，额外等待时间为 0 至 30 秒。") from None

    # pythonw.exe can have no console streams. Use the venv's console interpreter
    # with explicit pipes and no visible console window for this worker.
    python = Path(sys.executable)
    if python.name.lower() == "pythonw.exe":
        python = python.with_name("python.exe")
    try:
        proc = subprocess.run(
            [str(python), "-X", "utf8", str(Path(__file__).resolve()), layout, str(wait)],
            input=raw, capture_output=True, timeout=135 + wait,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired:
        raise InputError("网页渲染超时。请检查脚本是否能完成运行，或减小文档大小。") from None
    if proc.returncode or not proc.stdout.startswith(b"%PDF-"):
        message = proc.stderr.decode("utf-8", "replace")
        marker = re.search(r"^PAPERFISH_ERROR:([^\r\n]{1,250})", message, flags=re.M)
        raise InputError(marker[1] if marker else "浏览器未能导出网页，请检查文件或本机 Edge 安装。")
    return proc.stdout


def _settled(page, extra_wait: float) -> dict:
    # Materialize embedded images even if their native loading policy is lazy.
    page.evaluate("() => {for (const img of document.images) img.loading='eager'}")
    if extra_wait:
        page.wait_for_timeout(1000 * extra_wait)
    start = stable_since = time.monotonic()
    old = None
    while True:
        state = page.evaluate(_STATE)
        now = time.monotonic()
        age = now - start
        if state["signature"] != old:
            stable_since = now
            old = state["signature"]
        minimum = 1.8 if state["canvas"] else (1.2 if state["dynamic"] else 0.25)
        if state["dynamic"] and state["blankCanvas"]:
            minimum = 6
        if not state["waiting"] and not state["busy"] and age >= minimum:
            if now - stable_since >= 0.4 or age > 8:
                if state["empty"]:
                    raise RenderError("网页未渲染出内容。请使用包含所需脚本和资源的完整 HTML 文件。")
                return state
        if age > 90:
            raise RenderError("网页仍在加载或计算，请检查其离线运行情况后重试。")
        page.wait_for_timeout(150)


def _render(raw: bytes, layout: str, wait: float) -> bytes:
    from playwright.sync_api import sync_playwright, Error, TimeoutError as BrowserTimeout

    # Let Chromium honor a byte order mark or an explicit HTML encoding.
    # Otherwise prefer UTF-8, including Chinese pages without a meta tag.
    encoding = "" if re.search(br"<meta\b[^>]*charset\s*=", raw[:1024], re.I) else "; charset=utf-8"
    with sync_playwright() as api:
        browser = None
        for channel in ("msedge", "chrome", None):
            try:
                browser = api.chromium.launch(
                    channel=channel, headless=True, chromium_sandbox=True, timeout=12000,
                    args=["--disable-background-networking", "--disable-quic",
                          "--host-resolver-rules=MAP * ~NOTFOUND",
                          "--force-webrtc-ip-handling-policy=disable_non_proxied_udp"],
                )
                break
            except Error:
                continue
        if not browser:
            raise RenderError("无法启动浏览器。请安装或修复 Microsoft Edge 或 Google Chrome。")
        try:
            context = browser.new_context(
                offline=True, service_workers="block", accept_downloads=False,
                permissions=[], locale="zh-CN", timezone_id="Asia/Shanghai",
                viewport={"width": 1376, "height": 1000},
                device_scale_factor=1.5, reduced_motion="reduce",
            )
            served = False

            def route_request(route):
                nonlocal served
                req = route.request
                if not served and req.url == _SOURCE and req.is_navigation_request():
                    served = True
                    route.fulfill(status=200, body=raw, headers=_HEADERS,
                                  content_type="text/html" + encoding)
                else:
                    route.abort("blockedbyclient")

            context.route("**/*", route_request)
            context.route_web_socket("**/*", lambda ws: ws.close())
            page = context.new_page()
            page.set_default_timeout(20000)
            page.on("dialog", lambda dialog: dialog.dismiss())
            page.on("popup", lambda popup: popup.close())
            page.goto(_SOURCE, wait_until="load")
            page.emulate_media(media="screen" if layout in {"auto", "screen"} else "print")
            state = _settled(page, wait)
            single = layout == "screen" or (layout == "auto" and state["height"] <= 1550)
            if single and max(state["height"], state["width"]) > 18000:
                raise RenderError("页面太长或太宽，无法导出单页 PDF。请选择 A4 分页。")

            if not single and layout == "auto":
                page.emulate_media(media="print")
            page.add_style_tag(content=_PRINT_CSS + ("@page { margin: 0; }" if single else ""))
            page.evaluate("() => document.fonts.ready.then(() => true)")
            config = dict(print_background=True, tagged=True, display_header_footer=False)
            if single:
                config.update(width=f"{state['width']}px", height=f"{max(32, state['height'] + 3)}px")
            else:
                config.update(format="A4", landscape=layout == "landscape",
                              margin=dict.fromkeys(["top", "bottom", "left", "right"], "10mm"))
            return page.pdf(**config)
        except BrowserTimeout:
            raise RenderError("浏览器加载超时。请检查网页能否在离线环境打开。") from None
        except Error:
            raise RenderError("浏览器渲染失败。请使用可独立运行且不跳转的 HTML 文件。") from None
        finally:
            browser.close()


if __name__ == "__main__":
    try:
        result = _render(sys.stdin.buffer.read(), sys.argv[1], float(sys.argv[2]))
    except (ImportError, ModuleNotFoundError):
        print("PAPERFISH_ERROR:缺少网页渲染组件，请在项目环境安装 Playwright。", file=sys.stderr)
        sys.exit(1)
    except RenderError as error:
        print("PAPERFISH_ERROR:" + str(error), file=sys.stderr)
        sys.exit(1)
    sys.stdout.buffer.write(result)
