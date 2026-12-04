"""限速直连上游：把 OpenAI Chat 请求串行化后转发到 opencode Go，用于免费池模型的 LiveBench 评测。

为什么需要它：`gen_api_answer.py` 没有请求间隔参数，`--parallel 1` 只是类内串行，
免费池的突发速率 429 仍可能连击并把 sextant 熔断打开（8 连败 → 503 circuit-open，冷却 90s）。
本代理在客户端侧做「并发 1 + 最小间隔 + 429 指数退避」，评测路径绕开 sextant 熔断，
归因也更干净（不经过 failover 候选链）。

用法（从 livebench/ 目录）:
    OPENCODE_GO_API_KEY=$(grep '^OPENCODE_GO_API_KEY=' ~/.config/sextant/secrets.env | cut -d= -f2-) \
    THROTTLE_INTERVAL=3 setsid nohup ../.venv/bin/python scripts/throttle_proxy.py \
      > /tmp/throttle.log 2>&1 < /dev/null &
    ./scripts/run_eval_free.sh <模型> 8192 2 http://127.0.0.1:24090/v1

环境变量: THROTTLE_PORT(24090) / THROTTLE_INTERVAL(3.0 秒) /
          THROTTLE_CONCURRENCY(1) / THROTTLE_ATTEMPTS(8) / THROTTLE_UPSTREAM
"""

import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx

UPSTREAM = os.environ.get("THROTTLE_UPSTREAM", "https://opencode.ai/inference/go/openai/v1")
KEY = os.environ["OPENCODE_GO_API_KEY"]
PORT = int(os.environ.get("THROTTLE_PORT", "24090"))
MIN_INTERVAL = float(os.environ.get("THROTTLE_INTERVAL", "3.0"))
MAX_CONCURRENCY = int(os.environ.get("THROTTLE_CONCURRENCY", "1"))
MAX_ATTEMPTS = int(os.environ.get("THROTTLE_ATTEMPTS", "8"))

_sem = threading.Semaphore(MAX_CONCURRENCY)
_lock = threading.Lock()
_next_at = [0.0]
SESSION = "ses_livebench_" + os.urandom(6).hex()


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def pace() -> None:
    """全局限速：任意两次上游请求之间至少间隔 MIN_INTERVAL 秒。"""
    with _lock:
        now = time.monotonic()
        wait = max(0.0, _next_at[0] - now)
        _next_at[0] = max(now, _next_at[0]) + MIN_INTERVAL
    if wait:
        time.sleep(wait)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format, *args):  # noqa: A002 - 覆盖基类签名
        pass

    def do_GET(self):
        if self.path.endswith("/models"):
            self._send(200, {"object": "list", "data": []})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length)
        if not self.path.endswith("/chat/completions"):
            self._send(404, {"error": "not found"})
            return
        payload = json.loads(body)
        payload.pop("stream", None)  # LiveBench 默认非流式；流式会绕过这里的超时控制
        data = json.dumps(payload).encode()
        model = payload.get("model")

        with _sem:
            for attempt in range(MAX_ATTEMPTS):
                pace()
                t0 = time.monotonic()
                try:
                    r = httpx.post(
                        UPSTREAM + "/chat/completions",
                        content=data,
                        headers={
                            "Authorization": f"Bearer {KEY}",
                            "Content-Type": "application/json",
                            # 上游 Cloudflare 拦非客户端 UA（error code 1010）
                            "User-Agent": "openai-sdk/livebench/1.0",
                            "x-opencode-session": SESSION,
                        },
                        timeout=httpx.Timeout(900.0, connect=20.0),
                    )
                except Exception as e:
                    log(f"{model} attempt={attempt + 1} exc={e}")
                    if attempt == MAX_ATTEMPTS - 1:
                        self._send(502, {"error": {"message": f"upstream error: {e}"}})
                        return
                    time.sleep(5 * (attempt + 1))
                    continue

                log(f"{model} attempt={attempt + 1} status={r.status_code} {len(data)}B {time.monotonic() - t0:.1f}s")
                if r.status_code == 429 or r.status_code >= 500:
                    if attempt == MAX_ATTEMPTS - 1:
                        log(f"  giving up, body: {r.text[:200]}")
                        self._send(r.status_code, r.json() if r.content else {"error": "upstream"})
                        return
                    backoff = min(60, 10 * (attempt + 1))
                    log(f"  retry in {backoff}s, body: {r.text[:150]}")
                    time.sleep(backoff)
                    continue
                if r.status_code >= 400:
                    log(f"  client error body: {r.text[:200]}")
                    self._send(r.status_code, r.json() if r.content else {"error": "upstream"})
                    return
                self._send(200, r.json())
                return

    def _send(self, code: int, obj) -> None:
        raw = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


if __name__ == "__main__":
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    srv.daemon_threads = True
    log(f"throttle proxy on 127.0.0.1:{PORT} -> {UPSTREAM} (conc={MAX_CONCURRENCY}, interval={MIN_INTERVAL}s)")
    srv.serve_forever()
