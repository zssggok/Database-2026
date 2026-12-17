# 拾音后端开发环境

已实现 [API v1规范](../API_统一规范.md) 中的全部后端接口：账号、音乐上传/查询/播放/审核、歌单收藏、评论、歌手/专辑/标签管理及统计。数据库访问仅使用原生 SQL 和存储过程；本地 MySQL 已接通，真实前端联调待进行。

## 1. 技术与目录

- Python 3.12、Django 5.2 LTS、PyMySQL（含 MySQL 8 密码认证依赖）、python-dotenv、Mutagen；开发检查使用 Ruff。
- 使用 uv 管理独立虚拟环境和 `uv.lock`，不修改系统 Python 环境。
- `config/`：配置和总路由；`common/`：SQL调用、校验、响应及错误；`api/` 下按 accounts、catalog、tracks、playlists、comments、statistics 划分模块，management 提供管理命令。
- 只使用原生 SQL；未安装 auth、admin、contenttypes、数据库 Session 等 ORM 应用。Django 的 `DATABASES` 为空，MySQL 连接统一由 `common/db.py` 的 PyMySQL 驱动管理，开启自动提交并将连接时区设为 UTC。
- 文件 Session 保存在 `.runtime/sessions/`，本地环境与运行时数据不提交到 Git。

## 2. 首次配置

以下命令从本目录 `backend/` 执行。先安装 uv；macOS 可执行 `brew install uv`。

驱动不需要本机 MySQL 客户端或编译库。安装 Python 依赖不会安装、启动或初始化数据库服务：

```bash
# 安装依赖，缺少 Python 3.12 时由 uv 下载
uv sync --locked
uv run python scripts/bootstrap_env.py
```

`.env` 初始化脚本仅首次创建文件，生成随机密钥，不覆盖已有配置。环境变量优先于 `.env`。`DJANGO_DEBUG=true` 仅用于本地开发；HTTPS 部署时改为 false 并配置真实主机名。

在本地编辑 `.env` 中的 `DB_HOST`、`DB_PORT`、`DB_NAME`、`DB_USER`、`DB_PASSWORD`。不要将密码提交到 Git 或发到聊天记录。

## 3. 启动与验证

```bash
uv run python manage.py check
uv run python manage.py test
uv run python manage.py runserver 127.0.0.1:8000
```

另开终端验证：

```bash
curl -i http://127.0.0.1:8000/api/v1/health
```

预期 HTTP 200，`code` 为 `OK`，`data` 为 `{"status":"ok"}`，请求标识位于响应体及 `X-Request-ID`。

健康接口只检查 Web 服务，不连接数据库；因此 MySQL 尚未就绪时也可以启动服务。`runserver` 已关闭 Django 默认迁移检查，不会查询或创建 `django_migrations` 表。默认测试使用 Mock 和 `SimpleTestCase`，不访问真实数据库；MySQL 集成测试默认跳过，需要按第 7 节显式启用。

前端开发服务器把 `/api` 代理至 `http://127.0.0.1:8000`，浏览器保持同源请求。完整字段和 JavaScript 示例见根目录 [API 规范](../API_统一规范.md)。所有v1接口可开始接入，尚未完成实际前端联调。

认证接入顺序：先 `GET /api/v1/auth/csrf`，将令牌保存在内存；写请求携带 `X-CSRFToken` 和 Cookie。注册不自动登录；登录成功后使用响应中的新令牌，`GET /api/v1/me` 恢复当前用户；退出后同样替换令牌。前端所有请求使用 `credentials: "include"`。

普通 JSON 请求最大16 KiB；拒绝重复键、未知字段和错误类型。会话有效期24小时，`/me` 成功认证后续期；读取最新角色，不从 Cookie、请求体或会话中信任角色字段。密码只保存哈希，不将哈希返回客户端。

## 4. 接通 MySQL

本机 `shiyin` 库现已初始化，`.env` 已使用 `shiyin_app` 连接。日常开发只需运行只读检查：

```bash
uv run python manage.py check_database
```

该命令还按仓库脚本核对必要表和存储过程的名称，缺失或当前账号不可见时以非零退出码结束；不能只用对象数量判断完整性。管理连接可执行 `uv run python manage.py check_database --strict`，额外核对8个触发器名称。低权限应用账号通常没有触发器元数据查看权限，默认模式会提示使用管理连接检查；严格模式不能替代对象定义与业务验证。

该命令通过游标执行只读 SQL，检查版本、当前数据库、自动提交、字符集、排序规则、会话时区及可见表/过程/触发器数量；连接失败会返回非零退出码和经过筛选的错误原因。它不会建库、建表、导入或修改业务数据，也不证明所有业务已验证可用。应用账号没有 TRIGGER 权限，因此显示可见触发器数为 0 时不能推断触发器未安装。

在另一台机器首次配置时，先启动 MySQL，再使用本地管理账号填写 `.env`，在目标库**尚不存在**时显式执行：

```bash
uv run python manage.py init_database
uv run python manage.py check_database
uv run python scripts/provision_app_user.py
uv run python manage.py check_database
```

`init_database` 安装 `schema.sql` 和 01～10 脚本，创建 utf8mb4/InnoDB 开发库，不插入业务数据；拒绝覆盖任何已有数据库。DDL 无法整体回滚，失败时保留部分安装对象以供检查，不自动 DROP 或重试。脚本解析器仅支持本仓库的行尾分隔符格式，不接收外部 SQL 文件。

已有本项目前一阶段47个过程的开发库，使用管理连接首次追加09的两个过程：

```bash
uv run --env-file .env.admin python manage.py install_api_extensions
```

这会新增 `sp_upload_track_full` 和 `sp_add_comment_returning`，不覆盖旧过程；任一同名对象已存在时拒绝重复安装。如果其他机器仍安装着本分支修正前的13个事务检查，数据库负责人需要先备份并审查这些旧过程的独立升级，不能依靠09或重复初始化来替换它们。

已有以上过程的库，使用安装账号补装批量歌单过程。

```powershell
uv run --env-file .env.admin python manage.py install_api_extensions --playlist-batch
```

脚本 10 新增一个过程，沿用既有的表、字段、约束和应用账号权限。

`provision_app_user.py` 仅用于本机首次配置，创建 `shiyin_app@127.0.0.1`，只授予项目库 SELECT 和 EXECUTE 权限，验证后将 `.env` 切换为应用账号。已有同名账号或备份文件时拒绝覆盖。管理配置保留在 `.env.admin`；异常时可能保留候选配置 `.env.app`，应先检查，不直接重跑。所有配置文件权限为 600，并被 Git 忽略；脚本不打印密码。

日常使用 `.env`；需要管理连接时，可通过 `uv run --env-file .env.admin python manage.py check_database` 临时加载管理配置，不替换应用配置。存储过程通过安装账号的 DEFINER 权限执行，后续 SQL 升级应继续使用管理连接。

原有 SQL 目标为 MySQL 8.0，本机实际使用 MySQL 8.4.13。已修复13处事务检查的兼容问题，09的两个新过程也使用相同事务声明；已完成第6节自动化验证。数据库调用方仍须确保没有已有事务，不能认为所有过程都已加上相同检查。详见 [SQL交接文档](../SQL_交接文档.md)。

**不要运行 `makemigrations`、`migrate`、`flush` 或 `createcachetable`。** 本项目通过 `manage.py` 拒绝这些命令；不要改用 `django-admin` 绕过限制。业务数据库结构和升级均由原生 SQL 管理。

## 5. 演示与联调顺序

1. 管理员创建歌手、专辑和标签；普通用户注册登录。
2. 普通用户上传音频及关联资料，查看个人上传和待审状态；管理员试听并审核。
3. 游客搜索和播放已通过音乐；用户创建公开歌单、添加曲目、收藏和评论。
4. 修改音乐验证重新待审和公开列表过滤；下架、删除及注销验证权限与保留策略。

首位产品管理员需要管理连接，在终端交互输入密码，不将密码写在命令参数中：

```bash
uv run --env-file .env.admin python manage.py create_admin --username admin --email admin@example.com
```

该命令不通过公开HTTP入口创建管理员，已有用户名或邮箱会拒绝覆盖；后续可由现有管理员通过赋权接口授予角色。数据库管理账号与产品管理员不是同一概念。本地尚未创建演示用户或产品管理员，开发库保持空业务数据。

不要把 `check` 或当前单元测试通过解读成数据库和业务功能已经通过验证。

## 6. 当前验证记录

2026-11-29，在 macOS arm64、Python 3.12.14、Django 5.2.19 环境完成以下验证：

| 验证 | 实际结果 |
| --- | --- |
| `manage.py check` | 通过，无配置检查错误 |
| 默认 `manage.py test` | 21项普通测试通过，25项MySQL集成测试按设计跳过；不访问真实数据库 |
| 显式启用 MySQL 集成测试 | 46项全部通过，包括25项真实MySQL认证、业务与SQL调用测试；独立库和临时账号已清理 |
| Ruff代码检查及格式 | 通过，覆盖全部后端Python源文件 |
| 实际启动 `runserver --noreload` 后请求健康接口 | HTTP 200，统一 JSON 及请求标识正确 |
| 实际 HTTP 请求不存在路径、带结尾斜杠路径 | HTTP 404，错误码 `NOT_FOUND` |
| 实际 HTTP POST 缺少 CSRF 令牌 | HTTP 403，错误码 `CSRF_FAILED` |
| 实际 HTTP 认证基础请求 | 获取 CSRF JSON 与浏览器 Cookie 成功；游客 `/me` 返回401；携带 Cookie、令牌的无请求体退出返回200 |
| 开发库安装及09升级 | MySQL 8.4.13：12张 InnoDB/utf8mb4 表、49个过程、8个触发器、3个额外查询索引；管理员核对完成，业务表为空 |
| 事务兼容检查 | 13 个修正后的过程均拒绝已有事务，返回 1568；临时表探针确认没有提交或回滚调用方事务 |
| 公开查询与结果集 | 搜索、可播放音乐、歌单详情、歌单曲目、评论、热门歌单共 6 个过程可调用；消费全部结果后同一连接继续查询正常 |
| 重复初始化 | 拒绝已有数据库，不覆盖对象 |
| 应用账号连接 | shiyin_app 连接成功，仅项目库 SELECT、EXECUTE；应用连接时区 UTC；无 TRIGGER 元数据可见权限 |
| 认证测试后的开发库检查 | 独立测试库和临时账号均已清理，开发库12张业务表仍为空 |
| v1契约路由核对 | 规范中59条去重后的方法/路径引用均可解析到后端路由 |

真实 HTTP 验证使用临时端口，验证后已停止服务器；需要使用时按第3节自行启动。基础验证未向开发库插入持久业务数据；自动化业务测试仅写入临时独立库。自动化通过不等于已完成实际前端、跨浏览器或生产负载验证。

## 7. 测试与代码检查

只运行普通测试，不接触真实 MySQL：

```bash
uv run python manage.py test
```

显式启用真实 MySQL 集成测试，需要本地 `.env.admin` 中的管理账号能创建和删除测试库及测试账号：

```bash
SHIYIN_INTEGRATION_TESTS=1 uv run python manage.py test
```

```bash
uv run ruff check .
uv run ruff format --check .
```

测试生成随机的 `shiyin_test_...` 数据库和 `st_...` 应用账号，导入仓库 SQL，仅授予测试应用账号 SELECT、EXECUTE；通过 Django 测试客户端执行带真实 CSRF 校验的请求，使用独立临时 Session 目录。正常完成或断言失败时清理本次创建的库和账号，不修改 `.env`、开发库或开发账号。若进程被强行终止，临时对象可能残留，应先核对归属，不批量删除同前缀对象。

覆盖认证、权限与SQL调用；业务测试使用合成WAV，验证上传审核、关联回滚、重复音频及失败文件清理、Range/HEAD/下架/删除、歌单私有过滤与交换、评论权限、注销保留和统计补零。包含两项双连接并发测试：重复上传只产生一条记录和一个文件，歌单并发添加保持位置唯一；不代表生产负载压测。另验证审核人注销后的历史记录和后续下架。

GitHub Actions 工作流见 [.github/workflows/backend.yml](../.github/workflows/backend.yml)，使用 MySQL 8.4 执行相同集成测试。CI的容器端口映射会改变MySQL看到的客户端IP，因此仅在CI对随机临时账号设置 `SHIYIN_TEST_ACCOUNT_HOST='%'`；开发应用账号权限不变。工作流已配置，远端运行结果需以PR检查为准。

公共调用层位于 `common/db.py`：查询使用 `query_one` / `query_all`，过程使用 `call_procedure`，每次操作独立连接，绑定所有参数，消费全部结果和最终状态。未知数据库错误返回500并记录请求标识及错误编号，不透传原始错误；注册冲突另用受唯一约束同一排序规则的查询区分用户名与邮箱。

## 8. 音频与运行配置

- 音频保存在 `.runtime/media/audio/`，使用服务端随机文件名、600文件权限，按实际内容识别MP3/FLAC/WAV、计算SHA-256和时长；客户端文件名、MIME、路径、哈希和时长不可信。
- 只能通过受权限检查的音频接口读取；不要用Django静态路由或Nginx公开映射该目录。支持GET的单字节区间，HEAD返回完整长度并忽略Range。
- 已确认数据库回滚时清理新增文件；网络断开导致提交结果未知时保留文件，避免破坏已提交音乐。管理员可核对数据库引用后清理孤立文件，不自动重试上传。
- 数据库删除成功后文件清理失败会记录日志，保留待核对孤立文件；用户注销保留音乐与文件。本版不提供音频替换或普通用户删除音乐。
- 上传最大50 MiB，反向代理请求体上限应至少为50 MiB加64 KiB表单开销；普通JSON请求最大16 KiB。多进程部署需要共享音频与Session目录，HTTPS环境设置 `DJANGO_DEBUG=false`、真实主机名和明确的CSRF来源。
- 项目默认仅绑定本机开发服务；对外部署应使用WSGI/ASGI服务和反向代理，保留Cookie及Range头。生产部署及前端播放器联调不在本地验证结论内。

## Windows 本地修复记录（2026-11-29）

本机 MySQL 8.0.46 的 shiyin 库原有12张表但缺少过程与触发器。本次核对表结构后安装仓库01～09中的49个过程、8个触发器与3个索引，未重新导入schema.sql，安装前后12张表的数据校验一致。备份保存在仓库外的 shiyin-backups 目录。此记录仅描述当前机器，不代表其他机器已安装完整。
