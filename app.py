# ShiguangBlog - 课程实验作品
# 完成人：钟木林森（学号 2024214358）
"""A small Flask blog used for the software process and project management lab."""

from __future__ import annotations

import hmac
import os
import re
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from functools import wraps
from pathlib import Path

from flask import (
    Flask,
    abort,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = Path(__file__).resolve().parent
SCHEMA_PATH = BASE_DIR / "schema.sql"
DEFAULT_CATEGORIES = ("生活随笔", "技术笔记", "读书笔记")
ARTICLE_STATUS_LABELS = {
    "draft": "草稿",
    "published": "已发布",
    "archived": "已归档",
    "deleted": "已删除",
}
COMMENT_STATUS_LABELS = {
    "pending": "待审核",
    "approved": "已通过",
    "rejected": "已拒绝",
}


CN_TZ = timezone(timedelta(hours=8))


def now_iso() -> str:
    return datetime.now(CN_TZ).strftime("%Y-%m-%d %H:%M:%S")


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE_PATH"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_exception=None) -> None:
    db = g.pop("db", None)
    if db is not None:
        db.close()


def parse_tags(raw: str) -> list[str]:
    names: list[str] = []
    for part in re.split(r"[,，]", raw or ""):
        name = part.strip()
        if name and name not in names:
            names.append(name)
    return names


def replace_article_tags(db: sqlite3.Connection, article_id: int, names: list[str]) -> None:
    db.execute("DELETE FROM article_tags WHERE article_id = ?", (article_id,))
    for name in names:
        db.execute("INSERT OR IGNORE INTO tags(name) VALUES (?)", (name,))
        tag = db.execute("SELECT id FROM tags WHERE name = ?", (name,)).fetchone()
        db.execute(
            "INSERT OR IGNORE INTO article_tags(article_id, tag_id) VALUES (?, ?)",
            (article_id, tag["id"]),
        )


def tags_for_article(db: sqlite3.Connection, article_id: int) -> list[str]:
    rows = db.execute(
        """
        SELECT t.name
        FROM tags t
        JOIN article_tags at ON at.tag_id = t.id
        WHERE at.article_id = ?
        ORDER BY t.name
        """,
        (article_id,),
    ).fetchall()
    return [row["name"] for row in rows]


def tags_for_articles(db: sqlite3.Connection, article_ids: list[int]) -> dict[int, list[str]]:
    result: dict[int, list[str]] = {article_id: [] for article_id in article_ids}
    if not article_ids:
        return result
    placeholders = ",".join("?" for _ in article_ids)
    rows = db.execute(
        f"""
        SELECT at.article_id, t.name
        FROM article_tags at
        JOIN tags t ON t.id = at.tag_id
        WHERE at.article_id IN ({placeholders})
        ORDER BY t.name
        """,
        article_ids,
    ).fetchall()
    for row in rows:
        result.setdefault(row["article_id"], []).append(row["name"])
    return result


def seed_database(app: Flask, db: sqlite3.Connection) -> None:
    now = now_iso()
    users = (
        ("author", app.config["AUTHOR_PASSWORD"], "author", "钟木林森"),
        ("admin", app.config["ADMIN_PASSWORD"], "admin", "拾光管理员"),
    )
    for username, password, role, display_name in users:
        exists = db.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
        if not exists:
            db.execute(
                """
                INSERT INTO users(username, password_hash, role, display_name, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (username, generate_password_hash(password), role, display_name, now),
            )

    for category in DEFAULT_CATEGORIES:
        db.execute("INSERT OR IGNORE INTO categories(name) VALUES (?)", (category,))

    if db.execute("SELECT COUNT(*) FROM articles").fetchone()[0] == 0:
        author = db.execute("SELECT id FROM users WHERE username = 'author'").fetchone()
        categories = {
            row["name"]: row["id"]
            for row in db.execute("SELECT id, name FROM categories").fetchall()
        }
        articles = (
            (
                "欢迎来到拾光博客",
                "一个用于记录学习与生活的个人博客。",
                "这是我在软件过程与项目管理课程中完成的个人博客系统。\n\n"
                "在这里，我会记录课程实验、阅读笔记和日常思考。访客可以浏览和搜索文章；"
                "博主登录后可以发布、编辑、归档文章；提交的评论会先进入待审核状态，"
                "由管理员审核通过后才会公开展示。",
                "published",
                categories["生活随笔"],
                "2026-12-10 09:00:00",
                "2026-12-10 09:00:00",
                "2026-12-10 09:00:00",
                ("开篇", "随笔"),
            ),
            (
                "Flask + SQLite 开发笔记",
                "记录这次博客系统实现中的技术选择与数据建模。",
                "本项目使用 Flask、Jinja2 和 SQLite 实现。选择它们的原因是依赖少、"
                "启动快，也方便在免费平台上部署。\n\n"
                "数据模型包含用户、文章、分类、标签和评论。文章与标签之间是多对多关系，"
                "通过 article_tags 表关联；一篇文章可以有多条评论，一个分类可以包含多篇文章。\n\n"
                "文章状态包括草稿、已发布、已归档和已删除。公开页面只查询已发布的文章，"
                "评论只展示已通过审核的记录。开发过程中用 unittest 编写了覆盖主要流程的测试。",
                "published",
                categories["技术笔记"],
                "2026-12-12 14:30:00",
                "2026-12-12 14:30:00",
                "2026-12-12 14:30:00",
                ("Flask", "SQLite", "课程实验"),
            ),
            (
                "我的读书计划",
                "下一阶段想读完的几本书。",
                "这是我在博客后台保存的一份草稿，用来记录下一阶段的阅读计划。\n\n"
                "1. 完成一本软件工程实践类书籍的阅读；\n"
                "2. 整理读书笔记，并发布到“读书笔记”分类；\n"
                "3. 每月回顾一次阅读进度。",
                "draft",
                categories["读书笔记"],
                None,
                now,
                now,
                ("读书", "计划"),
            ),
        )
        for (
            title,
            summary,
            content,
            status,
            category_id,
            published_at,
            created_at,
            updated_at,
            tag_names,
        ) in articles:
            cursor = db.execute(
                """
                INSERT INTO articles(
                    title, summary, content, status, author_id, category_id,
                    published_at, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    title,
                    summary,
                    content,
                    status,
                    author["id"],
                    category_id,
                    published_at,
                    created_at,
                    updated_at,
                ),
            )
            replace_article_tags(db, cursor.lastrowid, list(tag_names))

        welcome = db.execute(
            "SELECT id FROM articles WHERE title = ?", ("欢迎来到拾光博客",)
        ).fetchone()
        notes = db.execute(
            "SELECT id FROM articles WHERE title = ?", ("Flask + SQLite 开发笔记",)
        ).fetchone()
        comments = (
            (
                welcome["id"],
                "小林",
                "读起来很舒服，期待后续的更新！",
                "approved",
                "2026-12-10 10:15:00",
            ),
            (
                notes["id"],
                "阿远",
                "请问列表页的搜索会匹配正文内容吗？",
                "pending",
                "2026-12-12 16:20:00",
            ),
        )
        for article_id, author_name, content, status, created_at in comments:
            db.execute(
                """
                INSERT INTO comments(article_id, author_name, content, status, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (article_id, author_name, content, status, created_at),
            )


def init_db(app: Flask) -> None:
    db = get_db()
    with open(SCHEMA_PATH, encoding="utf-8") as schema_file:
        db.executescript(schema_file.read())
    seed_database(app, db)
    db.commit()


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("BLOG_SECRET_KEY", "dev-only-change-me"),
        DATABASE_PATH=os.environ.get(
            "BLOG_DB_PATH", str(Path(app.instance_path) / "blog.db")
        ),
        AUTHOR_PASSWORD=os.environ.get("BLOG_AUTHOR_PASSWORD", "Author@2026"),
        ADMIN_PASSWORD=os.environ.get("BLOG_ADMIN_PASSWORD", "Admin@2026"),
        CSRF_ENABLED=True,
    )
    if test_config:
        app.config.update(test_config)

    db_path = Path(app.config["DATABASE_PATH"])
    db_path.parent.mkdir(parents=True, exist_ok=True)
    app.config["DATABASE_PATH"] = str(db_path)
    os.makedirs(app.instance_path, exist_ok=True)

    app.teardown_appcontext(close_db)

    def csrf_token() -> str:
        token = session.get("_csrf_token")
        if not token:
            token = secrets.token_urlsafe(32)
            session["_csrf_token"] = token
        return token

    app.jinja_env.globals["csrf_token"] = csrf_token
    app.jinja_env.globals["ARTICLE_STATUS_LABELS"] = ARTICLE_STATUS_LABELS
    app.jinja_env.globals["COMMENT_STATUS_LABELS"] = COMMENT_STATUS_LABELS

    @app.before_request
    def load_logged_in_user() -> None:
        user_id = session.get("user_id")
        g.user = None
        if user_id is not None:
            g.user = get_db().execute(
                "SELECT id, username, display_name, role FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()

    @app.before_request
    def protect_csrf() -> None:
        if not app.config.get("CSRF_ENABLED", True):
            return
        if request.method != "POST":
            return
        expected = session.get("_csrf_token")
        supplied = request.form.get("_csrf", "")
        if not expected or not hmac.compare_digest(expected, supplied):
            abort(400, description="表单已失效，请刷新页面后重试。")

    @app.context_processor
    def inject_current_user():
        return {"current_user": getattr(g, "user", None)}

    def role_required(role: str):
        def decorator(view):
            @wraps(view)
            def wrapped(*args, **kwargs):
                if not getattr(g, "user", None):
                    flash("请先登录。", "error")
                    return redirect(url_for("login"))
                if g.user["role"] != role:
                    abort(403)
                return view(*args, **kwargs)

            return wrapped

        return decorator

    def dashboard_for(user) -> str:
        return "admin_comments" if user["role"] == "admin" else "author_articles"

    def validate_article_form(form):
        title = (form.get("title") or "").strip()
        summary = (form.get("summary") or "").strip()
        content = (form.get("content") or "").strip()
        tags_raw = (form.get("tags") or "").strip()
        category_raw = (form.get("category_id") or "").strip()
        errors: list[str] = []
        if not title:
            errors.append("标题不能为空。")
        elif len(title) > 100:
            errors.append("标题不能超过 100 个字符。")
        if len(summary) > 200:
            errors.append("摘要不能超过 200 个字符。")
        if not content:
            errors.append("正文不能为空。")
        elif len(content) > 10000:
            errors.append("正文不能超过 10000 个字符。")
        tags = parse_tags(tags_raw)
        if len(tags) > 5:
            errors.append("每篇文章最多填写 5 个标签。")
        if any(len(tag) > 20 for tag in tags):
            errors.append("每个标签不能超过 20 个字符。")

        category_id = None
        if category_raw:
            try:
                category_id = int(category_raw)
            except ValueError:
                errors.append("分类无效。")
            else:
                db = get_db()
                if not db.execute(
                    "SELECT id FROM categories WHERE id = ?", (category_id,)
                ).fetchone():
                    errors.append("所选分类不存在。")

        return {
            "title": title,
            "summary": summary,
            "content": content,
            "category_id": category_id,
            "tags": tags,
        }, errors

    def render_article_form(article_id: int | None, form, status: str | None):
        db = get_db()
        categories = db.execute("SELECT id, name FROM categories ORDER BY id").fetchall()
        return render_template(
            "article_form.html",
            article_id=article_id,
            form=form,
            status=status,
            categories=categories,
        )

    @app.get("/")
    def index():
        db = get_db()
        q = (request.args.get("q") or "").strip()
        category_id = request.args.get("category", type=int)
        tag_name = (request.args.get("tag") or "").strip()

        sql = """
            SELECT a.*, c.name AS category_name, u.display_name AS author_name,
                   (SELECT COUNT(*) FROM comments cm
                    WHERE cm.article_id = a.id AND cm.status = 'approved') AS comment_count
            FROM articles a
            LEFT JOIN categories c ON c.id = a.category_id
            JOIN users u ON u.id = a.author_id
            WHERE a.status = 'published'
        """
        params: list[str | int] = []
        if q:
            sql += " AND (a.title LIKE ? OR a.content LIKE ? OR a.summary LIKE ?)"
            like = f"%{q}%"
            params.extend([like, like, like])
        if category_id is not None:
            sql += " AND a.category_id = ?"
            params.append(category_id)
        if tag_name:
            sql += """
                AND EXISTS (
                    SELECT 1 FROM article_tags at
                    JOIN tags t ON t.id = at.tag_id
                    WHERE at.article_id = a.id AND t.name = ?
                )
            """
            params.append(tag_name)
        sql += " ORDER BY a.published_at DESC, a.id DESC"
        rows = db.execute(sql, params).fetchall()
        tag_map = tags_for_articles(db, [row["id"] for row in rows])
        cards = [dict(row, tags=tag_map.get(row["id"], [])) for row in rows]

        categories = db.execute(
            """
            SELECT c.id, c.name, COUNT(a.id) AS published_count
            FROM categories c
            LEFT JOIN articles a ON a.category_id = c.id AND a.status = 'published'
            GROUP BY c.id
            ORDER BY c.id
            """
        ).fetchall()
        sidebar_tags = db.execute(
            """
            SELECT t.name, COUNT(*) AS published_count
            FROM tags t
            JOIN article_tags at ON at.tag_id = t.id
            JOIN articles a ON a.id = at.article_id
            WHERE a.status = 'published'
            GROUP BY t.id
            ORDER BY t.name
            """
        ).fetchall()

        return render_template(
            "index.html",
            articles=cards,
            categories=categories,
            sidebar_tags=sidebar_tags,
            q=q,
            category_id=category_id,
            tag_name=tag_name,
        )

    @app.get("/article/<int:article_id>")
    def article_detail(article_id: int):
        db = get_db()
        article = db.execute(
            """
            SELECT a.*, c.name AS category_name, u.display_name AS author_name
            FROM articles a
            LEFT JOIN categories c ON c.id = a.category_id
            JOIN users u ON u.id = a.author_id
            WHERE a.id = ? AND a.status = 'published'
            """,
            (article_id,),
        ).fetchone()
        if article is None:
            abort(404)
        comments = db.execute(
            """
            SELECT * FROM comments
            WHERE article_id = ? AND status = 'approved'
            ORDER BY created_at ASC, id ASC
            """,
            (article_id,),
        ).fetchall()
        return render_template(
            "article.html",
            article=article,
            comments=comments,
            tags=tags_for_article(db, article_id),
        )

    @app.post("/article/<int:article_id>/comment")
    def add_comment(article_id: int):
        db = get_db()
        article = db.execute(
            "SELECT id FROM articles WHERE id = ? AND status = 'published'",
            (article_id,),
        ).fetchone()
        if article is None:
            abort(404)
        author_name = (request.form.get("author_name") or "").strip()
        content = (request.form.get("content") or "").strip()
        if not author_name:
            flash("请填写昵称。", "error")
        elif len(author_name) > 30:
            flash("昵称不能超过 30 个字符。", "error")
        elif len(content) < 2:
            flash("评论内容至少需要 2 个字符。", "error")
        elif len(content) > 1000:
            flash("评论内容不能超过 1000 个字符。", "error")
        else:
            db.execute(
                """
                INSERT INTO comments(article_id, author_name, content, status, created_at)
                VALUES (?, ?, ?, 'pending', ?)
                """,
                (article_id, author_name, content, now_iso()),
            )
            db.commit()
            flash("评论已提交，管理员审核通过后会显示。", "success")
        return redirect(url_for("article_detail", article_id=article_id) + "#comments")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if getattr(g, "user", None) is not None:
            return redirect(url_for(dashboard_for(g.user)))
        username = ""
        if request.method == "POST":
            username = (request.form.get("username") or "").strip()
            password = request.form.get("password") or ""
            user = get_db().execute(
                "SELECT * FROM users WHERE username = ?", (username,)
            ).fetchone()
            if user is None or not check_password_hash(user["password_hash"], password):
                flash("用户名或密码不正确。", "error")
            else:
                session.clear()
                session["user_id"] = user["id"]
                flash("登录成功，欢迎回来。", "success")
                return redirect(url_for(dashboard_for(user)))
        return render_template("login.html", username=username)

    @app.post("/logout")
    def logout():
        session.clear()
        flash("你已退出登录。", "success")
        return redirect(url_for("index"))

    @app.get("/author/articles")
    @role_required("author")
    def author_articles():
        db = get_db()
        articles = db.execute(
            """
            SELECT a.*, c.name AS category_name,
                   (SELECT COUNT(*) FROM comments cm
                    WHERE cm.article_id = a.id AND cm.status = 'approved') AS comment_count
            FROM articles a
            LEFT JOIN categories c ON c.id = a.category_id
            WHERE a.author_id = ?
            ORDER BY a.updated_at DESC, a.id DESC
            """,
            (g.user["id"],),
        ).fetchall()
        return render_template("author_articles.html", articles=articles)

    @app.route("/author/articles/new", methods=["GET", "POST"])
    @role_required("author")
    def author_article_new():
        if request.method == "POST":
            data, errors = validate_article_form(request.form)
            if errors:
                for error in errors:
                    flash(error, "error")
                return render_article_form(None, request.form, "draft")
            now = now_iso()
            db = get_db()
            cursor = db.execute(
                """
                INSERT INTO articles(
                    title, summary, content, status, author_id, category_id,
                    published_at, created_at, updated_at
                )
                VALUES (?, ?, ?, 'draft', ?, ?, NULL, ?, ?)
                """,
                (
                    data["title"],
                    data["summary"],
                    data["content"],
                    g.user["id"],
                    data["category_id"],
                    now,
                    now,
                ),
            )
            replace_article_tags(db, cursor.lastrowid, data["tags"])
            db.commit()
            flash("文章已保存为草稿。", "success")
            return redirect(url_for("author_article_edit", article_id=cursor.lastrowid))
        return render_article_form(
            None,
            {"title": "", "summary": "", "content": "", "category_id": "", "tags": ""},
            "draft",
        )

    @app.route("/author/articles/<int:article_id>/edit", methods=["GET", "POST"])
    @role_required("author")
    def author_article_edit(article_id: int):
        db = get_db()
        article = db.execute(
            "SELECT * FROM articles WHERE id = ? AND author_id = ?",
            (article_id, g.user["id"]),
        ).fetchone()
        if article is None:
            abort(404)
        if article["status"] == "deleted":
            flash("已删除的文章不能继续编辑。", "error")
            return redirect(url_for("author_articles"))
        if request.method == "POST":
            data, errors = validate_article_form(request.form)
            if errors:
                for error in errors:
                    flash(error, "error")
                return render_article_form(article_id, request.form, article["status"])
            db.execute(
                """
                UPDATE articles
                SET title = ?, summary = ?, content = ?, category_id = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    data["title"],
                    data["summary"],
                    data["content"],
                    data["category_id"],
                    now_iso(),
                    article_id,
                ),
            )
            replace_article_tags(db, article_id, data["tags"])
            db.commit()
            flash("文章内容已更新。", "success")
            return redirect(url_for("author_article_edit", article_id=article_id))
        form = {
            "title": article["title"],
            "summary": article["summary"],
            "content": article["content"],
            "category_id": article["category_id"] or "",
            "tags": "，".join(tags_for_article(db, article_id)),
        }
        return render_article_form(article_id, form, article["status"])

    @app.post("/author/articles/<int:article_id>/transition")
    @role_required("author")
    def author_article_transition(article_id: int):
        db = get_db()
        article = db.execute(
            "SELECT * FROM articles WHERE id = ? AND author_id = ?",
            (article_id, g.user["id"]),
        ).fetchone()
        if article is None:
            abort(404)
        action = request.form.get("action")
        transitions = {
            ("draft", "publish"): "published",
            ("published", "archive"): "archived",
            ("archived", "restore"): "published",
            ("draft", "delete"): "deleted",
            ("published", "delete"): "deleted",
            ("archived", "delete"): "deleted",
        }
        new_status = transitions.get((article["status"], action))
        if new_status is None:
            flash("当前状态不支持这个操作。", "error")
            return redirect(url_for("author_articles"))
        now = now_iso()
        if action == "publish":
            db.execute(
                """
                UPDATE articles
                SET status = ?, published_at = COALESCE(published_at, ?), updated_at = ?
                WHERE id = ?
                """,
                (new_status, now, now, article_id),
            )
        elif action == "restore":
            db.execute(
                "UPDATE articles SET status = ?, updated_at = ? WHERE id = ?",
                (new_status, now, article_id),
            )
        else:
            db.execute(
                "UPDATE articles SET status = ?, updated_at = ? WHERE id = ?",
                (new_status, now, article_id),
            )
        db.commit()
        messages = {
            "publish": "文章已发布，访客现在可以看到它。",
            "archive": "文章已归档，不再公开展示。",
            "restore": "文章已恢复发布。",
            "delete": "文章已删除（软删除）。",
        }
        flash(messages[action], "success")
        return redirect(url_for("author_articles"))

    @app.get("/admin/comments")
    @role_required("admin")
    def admin_comments():
        comments = get_db().execute(
            """
            SELECT cm.*, a.title AS article_title
            FROM comments cm
            JOIN articles a ON a.id = cm.article_id
            ORDER BY CASE cm.status
                        WHEN 'pending' THEN 0
                        WHEN 'approved' THEN 1
                        ELSE 2
                     END,
                     cm.created_at DESC,
                     cm.id DESC
            """
        ).fetchall()
        return render_template("admin_comments.html", comments=comments)

    @app.post("/admin/comments/<int:comment_id>/status")
    @role_required("admin")
    def admin_comment_status(comment_id: int):
        action = request.form.get("action")
        target = {"approve": "approved", "reject": "rejected"}.get(action)
        if target is None:
            abort(400, description="无效的操作。")
        db = get_db()
        comment = db.execute("SELECT id FROM comments WHERE id = ?", (comment_id,)).fetchone()
        if comment is None:
            abort(404)
        db.execute("UPDATE comments SET status = ? WHERE id = ?", (target, comment_id))
        db.commit()
        flash("评论已通过审核。" if target == "approved" else "评论已拒绝。", "success")
        return redirect(url_for("admin_comments"))

    @app.errorhandler(400)
    def bad_request(error):
        return (
            render_template(
                "error.html",
                code=400,
                message=getattr(error, "description", "请求无效。"),
            ),
            400,
        )

    @app.errorhandler(403)
    def forbidden(_error):
        return render_template("error.html", code=403, message="你没有权限访问这个页面。"), 403

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("error.html", code=404, message="没有找到这个页面。"), 404

    with app.app_context():
        init_db(app)

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
