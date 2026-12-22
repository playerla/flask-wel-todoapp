from flask_socketio_lit_html.webcomponent_base import FlaskWelApp, db
from flask import render_template
from os import environ


class Todo(db.Model):
    """Todo webcomponent model"""
    todo = db.Column(db.String(80))
    done = db.Column(db.Boolean, default=False)


class TodoApp(FlaskWelApp):
    def __init__(self):
        super(TodoApp, self).__init__(__name__)
        # Register <todo-item> webcomponent to use /todo/ endpoint blueprint and custom render from todo.html jinja template
        self.register_blueprint(Todo.configure_blueprint())
        # TodoApp main page
        self.add_url_rule('/', "TodoApp", lambda : render_template('app.html'))

app = TodoApp()

# Seed demo data so the app is not empty on a fresh start
# (e.g. free-tier hosts with an ephemeral filesystem / in-memory DB)
with app.app_context():
    if Todo.query.count() == 0:
        db.session.add_all([
            Todo(todo="Try flask-socketio-lit-html"),
            Todo(todo="Add a todo, watch it update live"),
            Todo(todo="Open this page in a second browser"),
        ])
        db.session.commit()

if __name__ == "__main__":
    app.runApp(port=int(environ.get('PORT') or 5000))
