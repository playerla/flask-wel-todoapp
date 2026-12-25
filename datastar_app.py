"""Datastar variant of the todo demo (experiment, see PR description).

Same semantics as app.py: todo text + done checkbox, add/delete, live
update in every open browser. Difference: no web components and no
generated JS -- the server renders HTML fragments and streams them to
the browser over SSE, Datastar patches them into the DOM.

Run (one worker: subscribers live in process memory):
    gunicorn --worker-class gevent --workers 1 datastar_app:app
"""
import os
import queue
import sqlite3
import threading

from flask import Flask, Response, render_template, request

app = Flask(__name__)

# One shared in-memory connection; the lock serializes access.
db = sqlite3.connect(":memory:", check_same_thread=False)
db.row_factory = sqlite3.Row
lock = threading.Lock()
with lock:
    db.execute("CREATE TABLE todo (id INTEGER PRIMARY KEY, todo TEXT, done BOOLEAN)")
    seed = int(os.environ.get("SEED_N", "3"))
    db.executemany(
        "INSERT INTO todo (todo, done) VALUES (?, 0)",
        [(f"Todo {i + 1}",) for i in range(seed)],
    )
    db.commit()

subscribers = set()


def todos_html():
    with lock:
        rows = db.execute("SELECT * FROM todo ORDER BY id").fetchall()
    return render_template("_todos.html", todos=rows)


def patch_event(html):
    lines = "".join(f"data: elements {line}\n" for line in html.splitlines())
    return f"event: datastar-patch-elements\n{lines}\n"


def publish():
    """Send the current list to every connected browser."""
    event = patch_event(todos_html())
    for subscriber in list(subscribers):
        subscriber.put(event)
    return event


def sse_response(*events):
    return Response("".join(events), mimetype="text/event-stream")


@app.route("/")
def index():
    return render_template("datastar.html", todos_html=todos_html())


@app.route("/stream")
def stream():
    subscriber = queue.Queue()
    subscribers.add(subscriber)

    def events():
        try:
            yield ": connected\n\n"
            while True:
                try:
                    yield subscriber.get(timeout=30)
                except queue.Empty:
                    yield ": heartbeat\n\n"  # keep proxies from closing
        finally:
            subscribers.discard(subscriber)

    return Response(events(), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache",
                             "X-Accel-Buffering": "no"})


@app.post("/todos")
def add():
    signals = request.get_json(silent=True) or {}
    text = signals.get("newTodo", "")
    if text.strip():
        with lock:
            db.execute("INSERT INTO todo (todo, done) VALUES (?, 0)", (text.strip()[:80],))
            db.commit()
    clear = 'event: datastar-patch-signals\ndata: signals {"newTodo": ""}\n\n'
    return sse_response(publish(), clear)


@app.post("/todos/<int:todo_id>/toggle")
def toggle(todo_id):
    with lock:
        db.execute("UPDATE todo SET done = NOT done WHERE id = ?", (todo_id,))
        db.commit()
    return sse_response(publish())


@app.delete("/todos/<int:todo_id>")
def delete(todo_id):
    with lock:
        db.execute("DELETE FROM todo WHERE id = ?", (todo_id,))
        db.commit()
    return sse_response(publish())


if __name__ == "__main__":
    app.run(port=int(os.environ.get("PORT", "5000")))
