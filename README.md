# ShiguangBlog（拾光博客）

软件过程与项目管理课程实验作品：一个包含文章管理、评论互动、数据持久化和公网部署的个人博客系统。

- 完成人：钟木林森
- 学号：2024214358
- 班级：13002403
- 学院：计算机科学与技术学院

## 开发进度

- 当前进度：文章管理模块已合并到主分支，系统已部署到公网并完成核心功能验证

## 系统简介

拾光博客面向个人记录场景，提供以下核心功能：

1. **文章管理**：博主登录后可以新建、编辑、发布、归档、恢复和删除文章；文章支持分类、标签、搜索和摘要。
2. **评论互动**：访客可以在已发布文章下提交评论；评论先进入待审核状态，由管理员审核通过后才会公开显示。

系统角色与主要操作：

| 角色 | 主要能力 |
| --- | --- |
| 访客 | 浏览文章、搜索文章、按分类/标签筛选、提交评论 |
| 博主 | 登录、新建文章、编辑文章、发布/归档/恢复/删除自己的文章 |
| 管理员 | 登录、查看评论、审核通过或拒绝评论 |

## 技术栈

- 后端：Python 3 + Flask 3
- 模板：Jinja2
- 数据库：SQLite（`sqlite3` 标准库）
- 前端：服务端渲染 HTML + CSS + 少量内联确认交互
- 测试：`unittest` 标准库
- 持续集成：GitHub Actions
- 部署：PythonAnywhere 免费 Web 应用

项目不依赖前端构建工具、外部 CDN 或独立数据库服务器，启动和部署都比较轻量。

## 主要文件

```text
.
├── app.py                    # Flask 应用、路由、权限、数据库和示例数据
├── schema.sql                # 数据表结构
├── requirements.txt          # Python 依赖
├── templates/                # 页面模板
├── static/                   # 样式和站点图标
├── tests/test_app.py         # 自动化测试
├── docs/uml/                 # PlantUML 源文件和导出的 UML 图片
│   ├── usecase.puml / .png
│   ├── class.puml / .png
│   └── state.puml / .png
├── docs/screenshots/         # 实验过程截图
└── .github/workflows/ci.yml  # CI 工作流
```

## 本地运行

在 Windows PowerShell 中执行：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

浏览器访问 `http://127.0.0.1:5000`。

默认会初始化两个演示账号：

- 博主：`author`
- 管理员：`admin`

演示密码见实验报告；公开仓库不保存密码。需要覆盖默认配置时，使用以下环境变量：

| 变量 | 作用 |
| --- | --- |
| `BLOG_SECRET_KEY` | Flask 会话密钥，部署时必须改成长随机值 |
| `BLOG_DB_PATH` | SQLite 文件路径；部署时建议放到代码目录之外 |
| `BLOG_AUTHOR_PASSWORD` | 博主演示账号的密码 |
| `BLOG_ADMIN_PASSWORD` | 管理员演示账号的密码 |

第一次启动会自动建表、创建分类、写入示例文章和评论；之后重启会保留已有数据。

## 测试

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

测试覆盖公开浏览和搜索、草稿和待审核内容不可见、评论提交与审核、登录和角色权限、文章状态转换、表单校验和 CSRF 防护。

## UML 设计

三张图均使用 PlantUML 绘制，源文件和导出图片放在 `docs/uml/`：

- 用例图：访客、博主、管理员三个参与者；包含 `<<include>>` 和 `<<extend>>` 关系。
- 类图：`User` 及其子类 `Author`、`Admin`，以及 `Article`、`Category`、`Tag`、`Comment`；包含一对多、多对多、继承和依赖关系。
- 状态图：文章对象的草稿、已发布、已归档、已删除四种状态及其触发事件。

## 版本控制与项目管理

- GitHub 仓库：`https://github.com/YEsoup91/ShiguangBlog-dev`
- 项目管理看板：`ShiguangBlog`（GitHub Projects，Board 模板）
- Wiki：《系统设计说明》《开发记录》
- 持续集成：每次推送或合并后自动运行测试并打包部署制品

开发中使用功能分支完成文章模块，并在合并时真实制造并手动解决过一次 README 冲突。提交历史和冲突处理过程保存在实验报告中。

## 部署

- 公网地址：`https://yesoup.pythonanywhere.com`
- 部署方式：PythonAnywhere 免费 Web 应用，从 GitHub 拉取代码后配置 WSGI 入口并重载
- Wiki 文档：`https://github.com/YEsoup91/ShiguangBlog-dev/wiki`
- 数据文件：部署时通过 `BLOG_DB_PATH` 指向代码目录之外的持久化路径

## 说明

本项目为个人项目，仓库中保留了设计图、运行截图和开发记录。
