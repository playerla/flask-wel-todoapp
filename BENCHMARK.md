# Datastar vs flask-socketio-lit-html (Socket.IO / SSE) — todo workload

Experiment only. `datastar_app.py` is a standalone variant next to the demo;
`app.py`, templates and the Render deploy are untouched.

Datastar v1.0.5 (MIT), vendored at `static/datastar.js` (docs recommend
self-hosting). Run it with:

```sh
pip install -r requirements-datastar.txt
gunicorn --worker-class gevent --workers 1 datastar_app:app
```

## Method

Same todo semantics (text + done, add/toggle/delete, live update in a
second browser), localhost, gunicorn 1 worker. Framework variants ran a
minimal harness app with the same model/template shape: Socket.IO =
`flask-socketio-lit-html==0.2.2` from PyPI, SSE = framework branch
`feat/sse-transport` (PR #66). Headless Chrome for load/DOM latency,
synthetic stream clients for concurrency. Comparative numbers, not
production predictions (no TLS/proxy/network latency).

## Results (gevent worker unless noted)

| Metric | Socket.IO 0.2.2 | Framework SSE | Datastar 1.0.5 |
|---|---|---|---|
| JS assets raw / gzip | 89,420 / 22,882 (+~6.4 KB component) | 25,147 / 7,671 (+~7.5 KB) | 35,673 / 14,119 |
| Load, 10 todos | 622 ms, 20 req, 97 KB | 215 ms, 16 req, 34 KB | 239 ms, 4 req, 41 KB |
| Load, 100 todos (median of 3) | 417 ms, 110 req, 101 KB | 356 ms, 106 req, 38 KB | 222 ms, 4 req, 68 KB |
| Add → other page DOM, median | 31–38 ms | 25–39 ms | 30–50 ms |
| 30 stream clients, fan-out last | 25 ms | 8 ms | 20 ms |
| REST p95 under 30 streams | 5.8 ms | 2.7 ms | 2.4 ms |
| Server RSS idle / 30 clients | 97 / 99 MB | 88 / 89 MB | 68 / 68 MB |
| gthread 1×8 ceiling | starves at 8 streams | starves at 8 | starves at 8 |
| Disconnect cleanup (gthread) | ~15 s (prior measure) | heartbeat-bound, 69–115 s | heartbeat-bound, >55 s window |
| Developer code for this app | app.py 26 + templates | same | 114 + 57 lines |

Load bytes are uncompressed transfer (gunicorn sends no gzip here).
Load timing is single-machine and noisy; request counts are exact.

## Reading

- **Datastar wins first load**: server-rendered list in the HTML, 4
  requests at any list size. Framework variants pay N+1 item GETs
  (110 requests at 100 todos) — the known `/dump`-seeding gap.
- **Framework SSE wins update payload and fan-out**: event is an index,
  one item refetched. Datastar variant re-sends the whole list fragment
  per change (could patch single rows instead, at more code): payload
  grows with list size × clients.
- **Concurrency is the server model, not the framework**: gevent makes
  30 clients trivial for all three; gthread starves at thread count for
  all three; SSE cleanup is heartbeat-bound for both SSE variants.
- **Ergonomics differ in kind**: framework maps a SQLAlchemy model to a
  component + generated endpoints (26-line app); Datastar is plain HTML
  + `data-*` attributes but routes, fragments and the subscriber
  registry are hand-written (171 lines here), and it works with any
  backend. Datastar expressions need `unsafe-eval` in CSP; some
  convenience plugins are paid Pro (core is MIT).
- Verified in browser for Datastar variant: add/toggle/delete, second
  page live update, reload persistence of state.
