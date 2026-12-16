# ShiguangBlog 测试 - 钟木林森 2024214358
import os
import re
import sqlite3
import tempfile
import unittest

from app import create_app


class BlogTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test_blog.db")
        self.app = create_app(
            {
                "TESTING": True,
                "DATABASE_PATH": self.db_path,
                "SECRET_KEY": "test-secret",
                "CSRF_ENABLED": True,
                "AUTHOR_PASSWORD": "Author@2026",
                "ADMIN_PASSWORD": "Admin@2026",
            }
        )
        self.client = self.app.test_client()

    def tearDown(self):
        self.temp_dir.cleanup()

    def csrf_from(self, path="/login"):
        response = self.client.get(path)
        match = re.search(r'name="_csrf" value="([^"]+)"', response.get_data(as_text=True))
        self.assertIsNotNone(match, f"no csrf token on {path}")
        return match.group(1)

    def login(self, username, password):
        token = self.csrf_from("/login")
        return self.client.post(
            "/login",
            data={
                "_csrf": token,
                "username": username,
                "password": password,
            },
            follow_redirects=True,
        )

    def query_one(self, sql, params=()):
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        try:
            return connection.execute(sql, params).fetchone()
        finally:
            connection.close()

    def query_all(self, sql, params=()):
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        try:
            return connection.execute(sql, params).fetchall()
        finally:
            connection.close()

    def article_id(self, title):
        row = self.query_one("SELECT id FROM articles WHERE title = ?", (title,))
        self.assertIsNotNone(row)
        return row["id"]

    def test_public_pages_and_search(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("欢迎来到拾光博客", response.get_data(as_text=True))
        self.assertIn("Flask + SQLite 开发笔记", response.get_data(as_text=True))

        response = self.client.get("/?q=SQLite")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Flask + SQLite 开发笔记", response.get_data(as_text=True))

        response = self.client.get("/?q=完全不存在的关键词")
        self.assertEqual(response.status_code, 200)
        self.assertIn("这里还没有符合条件的文章", response.get_data(as_text=True))

        response = self.client.get("/?tag=Flask")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Flask + SQLite 开发笔记", response.get_data(as_text=True))

        category = self.query_one("SELECT id FROM categories WHERE name = ?", ("技术笔记",))
        response = self.client.get(f"/?category={category['id']}")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Flask + SQLite 开发笔记", response.get_data(as_text=True))

    def test_pending_and_draft_not_public(self):
        draft_id = self.article_id("我的读书计划")
        self.assertEqual(self.client.get(f"/article/{draft_id}").status_code, 404)

        notes_id = self.article_id("Flask + SQLite 开发笔记")
        response = self.client.get(f"/article/{notes_id}")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("请问列表页的搜索会匹配正文内容吗？", response.get_data(as_text=True))

        welcome_id = self.article_id("欢迎来到拾光博客")
        response = self.client.get(f"/article/{welcome_id}")
        self.assertIn("读起来很舒服，期待后续的更新！", response.get_data(as_text=True))

    def test_comment_requires_moderation(self):
        notes_id = self.article_id("Flask + SQLite 开发笔记")
        token = self.csrf_from(f"/article/{notes_id}")
        response = self.client.post(
            f"/article/{notes_id}/comment",
            data={
                "_csrf": token,
                "author_name": "测试访客",
                "content": "这是一条待审核测试评论",
            },
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("评论已提交", response.get_data(as_text=True))
        self.assertNotIn("这是一条待审核测试评论", response.get_data(as_text=True))

        row = self.query_one(
            "SELECT status FROM comments WHERE content = ?", ("这是一条待审核测试评论",)
        )
        self.assertEqual(row["status"], "pending")

        self.login("admin", "Admin@2026")
        token = self.csrf_from("/admin/comments")
        comment = self.query_one(
            "SELECT id FROM comments WHERE content = ?", ("这是一条待审核测试评论",)
        )
        response = self.client.post(
            f"/admin/comments/{comment['id']}/status",
            data={"_csrf": token, "action": "approve"},
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("评论已通过审核", response.get_data(as_text=True))

        public_response = self.client.get(f"/article/{notes_id}")
        self.assertIn("这是一条待审核测试评论", public_response.get_data(as_text=True))

    def test_empty_comment_is_rejected(self):
        notes_id = self.article_id("Flask + SQLite 开发笔记")
        token = self.csrf_from(f"/article/{notes_id}")
        response = self.client.post(
            f"/article/{notes_id}/comment",
            data={"_csrf": token, "author_name": "", "content": ""},
            follow_redirects=True,
        )
        self.assertIn("请填写昵称", response.get_data(as_text=True))
        count = self.query_one(
            "SELECT COUNT(*) AS n FROM comments WHERE content = ''"
        )["n"]
        self.assertEqual(count, 0)

    def test_authentication_and_roles(self):
        response = self.client.get("/author/articles")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

        response = self.login("author", "wrong-password")
        self.assertIn("用户名或密码不正确", response.get_data(as_text=True))

        response = self.login("admin", "Admin@2026")
        self.assertEqual(response.status_code, 200)
        self.assertIn("评论审核", response.get_data(as_text=True))
        self.assertEqual(self.client.get("/author/articles").status_code, 403)

        self.client.post("/logout", data={"_csrf": self.csrf_from("/admin/comments")})

        response = self.login("author", "Author@2026")
        self.assertEqual(response.status_code, 200)
        self.assertIn("文章管理", response.get_data(as_text=True))
        self.assertEqual(self.client.get("/admin/comments").status_code, 403)

    def test_article_lifecycle(self):
        self.login("author", "Author@2026")
        token = self.csrf_from("/author/articles/new")
        response = self.client.post(
            "/author/articles/new",
            data={
                "_csrf": token,
                "title": "状态图演示文章",
                "summary": "用于验证文章状态转换。",
                "content": "这是一篇通过测试创建的文章。",
                "category_id": "",
                "tags": "测试，流程",
            },
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        article = self.query_one("SELECT * FROM articles WHERE title = ?", ("状态图演示文章",))
        self.assertIsNotNone(article)
        self.assertEqual(article["status"], "draft")
        article_id = article["id"]

        token = self.csrf_from("/author/articles")
        self.client.post(
            f"/author/articles/{article_id}/transition",
            data={"_csrf": token, "action": "publish"},
            follow_redirects=True,
        )
        self.assertEqual(
            self.query_one("SELECT status FROM articles WHERE id = ?", (article_id,))["status"],
            "published",
        )
        self.assertIn("状态图演示文章", self.client.get("/").get_data(as_text=True))
        self.assertEqual(self.client.get(f"/article/{article_id}").status_code, 200)

        token = self.csrf_from("/author/articles")
        self.client.post(
            f"/author/articles/{article_id}/transition",
            data={"_csrf": token, "action": "archive"},
            follow_redirects=True,
        )
        self.assertEqual(
            self.query_one("SELECT status FROM articles WHERE id = ?", (article_id,))["status"],
            "archived",
        )
        self.assertEqual(self.client.get(f"/article/{article_id}").status_code, 404)

        token = self.csrf_from("/author/articles")
        self.client.post(
            f"/author/articles/{article_id}/transition",
            data={"_csrf": token, "action": "restore"},
            follow_redirects=True,
        )
        self.assertEqual(
            self.query_one("SELECT status FROM articles WHERE id = ?", (article_id,))["status"],
            "published",
        )

        token = self.csrf_from(f"/author/articles/{article_id}/edit")
        response = self.client.post(
            f"/author/articles/{article_id}/edit",
            data={
                "_csrf": token,
                "title": "状态图演示文章（已修改）",
                "summary": "修改后的摘要",
                "content": "修改后的正文。",
                "category_id": "",
                "tags": "修改",
            },
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        row = self.query_one("SELECT title, content FROM articles WHERE id = ?", (article_id,))
        self.assertEqual(row["title"], "状态图演示文章（已修改）")
        self.assertEqual(row["content"], "修改后的正文。")

        token = self.csrf_from("/author/articles")
        response = self.client.post(
            f"/author/articles/{article_id}/transition",
            data={"_csrf": token, "action": "delete"},
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.query_one("SELECT status FROM articles WHERE id = ?", (article_id,))["status"],
            "deleted",
        )
        self.assertEqual(self.client.get(f"/article/{article_id}").status_code, 404)

    def test_form_validation_and_csrf(self):
        self.login("author", "Author@2026")
        token = self.csrf_from("/author/articles/new")
        response = self.client.post(
            "/author/articles/new",
            data={
                "_csrf": token,
                "title": "",
                "summary": "",
                "content": "",
                "category_id": "9999",
                "tags": "a,b,c,d,e,f",
            },
        )
        html = response.get_data(as_text=True)
        self.assertIn("标题不能为空", html)
        self.assertIn("正文不能为空", html)
        self.assertIn("所选分类不存在", html)
        self.assertIn("最多填写 5 个标签", html)

        self.client.post("/logout", data={"_csrf": token})
        response = self.client.post("/login", data={"username": "author", "password": "x"})
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
