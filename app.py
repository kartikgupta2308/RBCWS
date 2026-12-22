import os
import secrets
from functools import wraps

from dotenv import load_dotenv
from flask import Flask, jsonify, redirect, render_template, request, session, url_for


load_dotenv()


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.getenv("FLASK_SECRET_KEY") or secrets.token_hex(32),
        DEMO_USERNAME=os.getenv("DEMO_USERNAME", "demo"),
        DEMO_PASSWORD=os.getenv("DEMO_PASSWORD", "demo123"),
    )
    if test_config:
        app.config.update(test_config)

    def login_required(view):
        @wraps(view)
        def wrapped_view(**kwargs):
            if not session.get("username"):
                return redirect(url_for("login"))
            return view(**kwargs)

        return wrapped_view

    @app.get("/login")
    def login():
        return render_template("login.html", error=None)

    @app.get("/v1/getAllProducts")
    def get_all_products():
        return jsonify(
            status="200 ok",
            products=[
                {"id": 1, "name": "Practice product 1"},
                {"id": 2, "name": "Practice product 2"},
            ],
        )

    @app.post("/login")
    def login_post():
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        if (
            secrets.compare_digest(username, app.config["DEMO_USERNAME"])
            and secrets.compare_digest(password, app.config["DEMO_PASSWORD"])
        ):
            session.clear()
            session["username"] = username
            session["tasks"] = []
            return redirect(url_for("dashboard"))
        return render_template("login.html", error="Invalid username or password."), 401

    @app.post("/logout")
    @login_required
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.get("/")
    @login_required
    def dashboard():
        return render_template(
            "dashboard.html",
            username=session["username"],
            tasks=session.get("tasks", []),
            error=None,
        )

    @app.post("/tasks")
    @login_required
    def add_task():
        title = request.form.get("title", "").strip()
        if not title:
            return (
                render_template(
                    "dashboard.html",
                    username=session["username"],
                    tasks=session.get("tasks", []),
                    error="Enter a task title.",
                ),
                400,
            )
        tasks = session.get("tasks", [])
        tasks.append({"id": secrets.token_hex(4), "title": title})
        session["tasks"] = tasks
        return redirect(url_for("dashboard"))

    @app.post("/tasks/<task_id>/delete")
    @login_required
    def delete_task(task_id):
        session["tasks"] = [
            task for task in session.get("tasks", []) if task["id"] != task_id
        ]
        return redirect(url_for("dashboard"))

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "8000")), debug=False)
