# 拾音运行与服务器部署交接

更新日期：2026-11-29。面向接手部署的 agent 和项目成员。目标是建立供多人共同测试的服务器环境，使用真实 HTTP API、MySQL 和持久化音频存储。

本文按单台 Linux 服务器、同域名部署前后端的方案说明。域名、路径、数据库账号均为示例，需要按目标服务器替换。本文没有执行服务器部署；示例配置需要在目标机器验证后启用。

## 接手时先确认

开始前读取 [后端说明](backend/README.md)、[前端说明](frontend/README.md)、[API 规范](API_统一规范.md) 和 [SQL 说明](sql/backend/README.md)。确认以下参数并记录最终值，不在记录中填写密码。

| 参数 | 示例或要求 |
| --- | --- |
| 代码版本 | 记录实际部署的 Git commit；检查工作区是否有未提交修改 |
| 服务器 | Linux 发行版、CPU、内存、磁盘、SSH 登录方式 |
| 访问地址 | 示例 `https://music.example.com`；需要 DNS 和有效证书 |
| 代码目录 | 示例 `/srv/shiyin/app` |
| 后端系统用户 | 示例 `shiyin`，不以 root 运行 Web 服务 |
| 前端发布目录 | 示例 `/var/www/shiyin`，存放构建后的文件 |
| 持久化目录 | 示例 `/var/lib/shiyin/runtime`，保存上传音频和会话 |
| 数据库 | MySQL 8.0 或 8.4；主机、端口、库名、字符集与排序规则 |
| 数据迁移 | 使用独立测试库，还是迁移已有数据与音频；先明确再执行 |
| 账号来源 | 数据库看到的应用连接来源，可能是本机、容器网段或远程服务器 |

当前仓库没有完整的 Nginx、systemd 或 Docker 部署配置，也没有声明 Gunicorn 依赖。部署 agent 应按所选方案添加并验证这些配置。不要把本文示例误认为已经生效的服务器配置。

## 系统组成与端口

推荐浏览器只访问一个 HTTPS 域名：

```text
浏览器 → Nginx 443
           ├─ 页面和静态资源 → frontend/dist 构建产物
           └─ /api/ → Gunicorn 127.0.0.1:8000 → Django → MySQL
                                                └─ 受控音频与文件会话
```

公网仅开放必要的 SSH 和网站端口，MySQL 与 Gunicorn 使用本机或受限私网。前端开发代理只在 Vite 开发服务中存在；构建后必须由 Nginx 等服务提供 `/api/` 代理。

前端使用 Vue 3、TypeScript、Vite，要求 Node.js >=22.12。后端要求 Python >=3.12,<3.13，由 uv 和 `backend/uv.lock` 管理依赖，使用 PyMySQL 执行原生 SQL / CALL。

## 代码和本地配置的边界

Git 上传代码，不会复制任何机器上的 MySQL 实例、已安装过程、网站用户、上传音频、会话或 `.env`。

- `sql/` 保存数据库安装代码，文件存在不表示目标 MySQL 已执行过。
- `backend/.env` 保存本环境的连接信息和密钥；环境变量优先于此文件。
- `frontend/.env.local` 是本机配置，默认被忽略，服务器不能依赖它存在。
- 前端模拟账号只在 mock 模式有效。真实后端需要注册用户并单独创建产品管理员。
- 接手时运行 `git status --short`。本轮标题句号修改曾保存在本地，是否已提交应以实际仓库为准；不要用强制重置覆盖成员工作。

## 后端配置

从仓库根目录进入后端，安装锁定依赖并首次生成配置：

```bash
cd /srv/shiyin/app/backend
uv sync --locked
uv run python scripts/bootstrap_env.py
```

初始化脚本只在 `.env` 不存在时生成随机密钥，不覆盖已有配置。服务器使用自己的密钥，不复制开发机密钥。

```dotenv
DJANGO_SECRET_KEY=替换为服务器独立生成的随机密钥
DJANGO_DEBUG=false
DJANGO_ALLOWED_HOSTS=music.example.com
DJANGO_CSRF_TRUSTED_ORIGINS=https://music.example.com

DB_HOST=127.0.0.1
DB_PORT=3306
DB_NAME=shiyin
DB_USER=shiyin_app
DB_PASSWORD="替换为服务器应用账号密码"
```

`ALLOWED_HOSTS` 填主机名，不含协议或路径；CSRF 来源包含协议和实际非标准端口。密码特殊字符按 dotenv 语法正确引用。所有 `VITE_*` 变量会用于浏览器代码，不能在其中放数据库密码或其他秘密。

目前设置中 `SESSION_COOKIE_SECURE` 和 `CSRF_COOKIE_SECURE` 随 `DEBUG=false` 启用，因此正式测试地址必须使用 HTTPS。不能关闭 CSRF 或开启 DEBUG 来规避部署问题。

Nginx 应保留原始 Host，并设置 `X-Forwarded-Proto`。部署 agent 应验证 Django 能正确识别外部 HTTPS：Gunicorn 是否把可信代理的转发头转换为 HTTPS scheme 取决于运行配置。如果仍被识别成 HTTP，可在受控的生产设置中配置：

```python
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
```

当前仓库没有此项设置，也没有对应的 `.env` 开关。只有在可信代理覆盖该头、外部无法绕过代理直连应用时才信任它。不要只添加一个源码未读取的环境变量并认为已生效。参考 [Django 代理设置](https://docs.djangoproject.com/en/5.2/ref/settings/#secure-proxy-ssl-header)。

## SQL 安装与账号

### 区分三类账号

| 账号 | 用途 | 配置位置 |
| --- | --- | --- |
| MySQL 安装或管理账号 | 建库、创建过程与触发器、升级、创建应用账号 | 受保护的管理配置或凭据管理器 |
| MySQL 应用账号 | 后端日常 SELECT 与 EXECUTE | 后端运行环境的 DB_USER 与 DB_PASSWORD |
| 网站管理员 | 登录网页、审核音乐、维护资料、赋权 | users 表中的产品账号 |

三者的用户名和密码互相独立。开发机曾临时用 root 检查数据库；这不是服务器应用账号要求。DB_USER、DB_PASSWORD、DB_HOST、DB_PORT、DB_NAME 均可按服务器改变，无需改 API 或前端业务代码。

### 全新数据库

仅在目标库不存在时，用管理连接执行：

```bash
# 当前 backend/.env 暂时使用管理连接，或者通过受保护的环境注入管理连接
uv run python manage.py init_database
uv run python manage.py check_database --strict
```

`init_database` 按 schema.sql、01～09 顺序安装，拒绝覆盖已有库，不插入业务数据。它会按 `DB_NAME` 选择库，跳过脚本中的 `USE shiyin`，因此可以使用其他合法库名。DDL 无法整体回滚，失败后必须先检查部分安装结果，不能直接删除数据库或反复重跑。

预期有12张业务表、49个存储过程、8个触发器，以及08脚本的3个额外索引。外键自建的索引可能被等效复合索引替代，不能只比较索引总数。

### 已有数据库

先备份结构、数据、过程、触发器和音频，再检查当前安装状态及表结构。不要重新导入 `schema.sql`，不要运行 `init_database` 覆盖已有库。

- 只有12张表、没有过程和触发器：核对表结构与脚本一致后，安装缺失的01～09对象；08索引需检查同名及等效索引，避免重复。此前本机的补安装是一次性核对后执行，不是现成的自动升级命令。
- 已有原47个过程：单独核对事务兼容修正，再安装09的两个新过程。09不是旧过程升级器。
- `install_api_extensions` 仅用于首次添加09，任一同名过程已存在就会拒绝；它不会修复已有过程定义。
- 脚本含 `USE shiyin`。若手工执行脚本而不是使用初始化命令，必须审查并改为实际目标库，避免操作错误数据库。

管理连接下执行 `check_database --strict` 按名称检查必要表、过程、触发器。普通应用账号可能看不到触发器，日常用 `check_database`；检查通过不保证对象定义正确，也不替代业务测试。

### 应用账号与来源限制

参考授权如下，由管理账号在目标 MySQL 中执行，替换全部占位值，不把密码写入仓库或日志：

```sql
CREATE USER 'shiyin_app'@'<APP_CLIENT_HOST>' IDENTIFIED BY '<STRONG_RANDOM_PASSWORD>';
GRANT SELECT, EXECUTE ON `shiyin`.* TO 'shiyin_app'@'<APP_CLIENT_HOST>';
```

`<APP_CLIENT_HOST>` 指 MySQL 看到的客户端来源，不是网站域名。容器内 `127.0.0.1` 通常指容器自身，数据库连接地址与账号 Host 必须结合网络拓扑设置。优先采用明确来源或受限网段，验证 `USER()`、`CURRENT_USER()` 和实际权限，不因1045错误直接开放所有来源。

当前写操作由存储过程管理，应用账号只需项目库 SELECT、EXECUTE；建库、创建网站首位管理员等管理动作使用管理连接。存储过程和触发器依赖其 DEFINER 权限，应保留有效且受控的安装者身份；跨服务器恢复时审查 dump 中的 DEFINER，不删除身份后留下失效对象。

`scripts/provision_app_user.py` 是本机辅助脚本，固定创建 `shiyin_app@127.0.0.1`，仅接受 localhost 或127.0.0.1，拒绝已有同名用户和已有备份配置。远程或容器数据库不应直接套用此脚本。若使用它，操作前确认其限制，操作后 `.env` 切换为应用账号，`.env.admin` 保留管理配置。

本项目禁止 `makemigrations`、`migrate`、`flush`、`createcachetable`，也不要用 django-admin 绕过限制。Django 的 `DATABASES` 为空，业务库由原生 SQL 管理。

## 创建产品管理员

用管理数据库连接执行，终端会交互要求设置密码：

```bash
cd /srv/shiyin/app/backend
uv run --env-file .env.admin python manage.py create_admin \
  --username admin --email admin@example.com
```

上述命令要求已安全准备 `.env.admin`；不要把示例邮箱当成正式联系地址。用户名最多7字符，密码8～128字符；已有同名或同邮箱账号不会覆盖。若凭据由其他方式注入，则使用对应管理环境执行同一命令，不能使用只有 SELECT、EXECUTE 的日常应用账号创建管理员。

## 前端构建

在构建环境显式设置接口模式，不能依赖开发机的忽略文件：

```bash
cd /srv/shiyin/app/frontend
npm ci
VITE_API_MODE=http VITE_API_BASE_URL=/api/v1 npm run build
```

产物在 `frontend/dist/`，发布到 Nginx 的静态根目录。Vite 环境变量在构建时写入产物，修改后需要重新构建；仅重启 Nginx 不会切换 mock/http 模式。`VITE_API_PROXY_TARGET` 只配置本地开发代理，不会把生产 API 自动转发。

构建可能读取服务器已有的 `.env.local`、`.env.production*`。核对其内容和构建进程环境，确保最终模式是 http。浏览器页面不应出现演示账号按钮，真实数据应在不同浏览器间共享。

前端默认部署在域名根路径 `/`。若改成子路径，需要同步修改 Vite base、路由 base 和 Nginx 回退路径，并重新验证资源加载。直接用 Nginx 提供构建产物，见 [Vite 部署说明](https://vite.dev/guide/static-deploy.html)。

## 后端服务和持久化

### 生产服务依赖

当前锁文件未声明 Gunicorn。选择 Linux 与 Gunicorn 方案后，部署 agent 应在受控变更中执行 `uv add gunicorn`，审查 `pyproject.toml`、`uv.lock` 的变化并测试，再在服务器执行 `uv sync --locked`。不要假设当前虚拟环境已有该程序，也不要长期依赖未记录的临时安装。

安装后，从 backend 目录启动的示例为：

```bash
uv run gunicorn config.wsgi:application \
  --bind 127.0.0.1:8000 --workers 2 --timeout 120 \
  --access-logfile - --error-logfile -
```

2个 worker 和120秒只是初始示例，按内存、音频传输与实际负载调整。多 worker 本身不会让文件和数据库操作成为同一事务。使用 systemd 或等效进程管理器保障重启与日志，不能依赖保持 SSH 窗口打开。入口来自 [backend/config/wsgi.py](backend/config/wsgi.py)，Gunicorn 运行方式见 [官方说明](https://gunicorn.org/run/)。

服务模板如下，替换路径、用户和环境来源后验证：

```ini
[Unit]
Description=Shiyin API
After=network.target

[Service]
User=shiyin
Group=shiyin
WorkingDirectory=/srv/shiyin/app/backend
ExecStart=/srv/shiyin/app/backend/.venv/bin/gunicorn config.wsgi:application --bind 127.0.0.1:8000 --workers 2 --timeout 120 --access-logfile - --error-logfile -
Restart=on-failure
UMask=0077

[Install]
WantedBy=multi-user.target
```

该模板由 Django 自行读取 backend/.env；如改用服务管理器或容器注入环境，不要同时留下互相冲突的 DB_*。模板没有替你配置数据库服务启动顺序，远程数据库或本机数据库均应验证故障恢复行为。

### 运行数据目录

当前代码固定以下路径，均基于 backend 目录：

| 数据 | 当前路径 |
| --- | --- |
| 音频 | `.runtime/media/audio/` |
| 文件会话 | `.runtime/sessions/` |

当前没有读取 `MEDIA_ROOT`、`SESSION_FILE_PATH` 或 `RUNTIME_DIR` 环境变量的逻辑。需要持久化时，可在首次启动前将整个 `.runtime` 链接或挂载到持久卷；已有数据时应先停服务、备份并迁移，不能直接用空目录覆盖。

如需要通过环境变量配置目录，应由部署 agent 修改设置并测试，然后记录新增变量。所有 worker 必须访问同一个实际目录；多个后端实例还必须共享文件会话和音频存储，单机本地目录方案不能直接扩展为多机。

服务用户需有读写权限，Nginx 无需直接读取音频或会话。音频不能通过公共 `/media/` 或静态目录暴露，否则会绕过审核状态与所有权检查。按容量定期备份数据库与音频，并清理过期会话；核对孤立音频后再处理，不自动批量删除。

## Nginx 与 HTTPS

以下为已有有效证书时的示例。域名、证书、静态目录必须替换；证书申请或更新方式由部署环境决定。

```nginx
server {
    listen 80;
    server_name music.example.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    server_name music.example.com;
    ssl_certificate /etc/letsencrypt/live/music.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/music.example.com/privkey.pem;

    root /var/www/shiyin;
    index index.html;
    # 音频50 MiB上限之外，留出 multipart 表单开销
    client_max_body_size 51m;

    location /api/ {
        # 不带结尾斜杠，保留原始 /api/v1/... 路径
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 120s;
        proxy_send_timeout 120s;
        proxy_cache off;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

`/api/` 请求必须到达 Django，不能回退到 index.html；页面路径需要 SPA 回退，否则刷新歌单或音乐详情会404。标准代理会传递 Cookie、CSRF 请求头和 Range；不要在额外代理或 CDN 配置中剥离这些头、强制缓存 API，或把音频统一改成静态缓存响应。

启用前执行 `nginx -t`，成功后再 reload。开放测试前配置 HTTPS；仅有公网 IP、没有可用证书时，先解决可信 HTTPS 或受控访问方案，不直接关闭 Secure Cookie 来发布。

## 验证顺序

以下命令从 backend 目录运行，按实际凭据来源选择应用或管理环境：

```bash
uv run python manage.py check
uv run python manage.py check --deploy
uv run python manage.py check_database
# 已准备管理配置时执行完整名称检查
uv run --env-file .env.admin python manage.py check_database --strict
uv run python manage.py test
uv run ruff check .
uv run ruff format --check .
```

评估并处理 `check --deploy` 的告警；即使在代理层落实 HTTPS 跳转，也要确认 Django 的外部协议识别正确。部署检查不能替代数据库检查；普通测试会跳过真实 MySQL 测试。

具备创建独立测试库和测试账号的管理配置时，可运行：

```bash
SHIYIN_INTEGRATION_TESTS=1 uv run python manage.py test
```

集成测试自行读取 `.env.admin`，创建随机 `shiyin_test_...` 库与 `st_...` 账号并清理，不应拿网站共享测试库直接写测试数据。首次在服务器运行前审查权限及测试清理逻辑；托管 MySQL 不支持创建账号时，改在具备相应能力的隔离环境验证，记录未执行范围。不要在真实部署网络中直接套用 CI 的账号 Host `%`。

从外部浏览器和终端逐项验证：

1. `https://music.example.com/api/v1/health` 返回200、OK。它不检查数据库。
2. `/api/v1/playlists/hot`、`/api/v1/tracks`、`/api/v1/artists` 正常返回JSON；无数据应是成功的空集合。
3. 游客 `/api/v1/me` 返回401 AUTH_REQUIRED，这是正常行为。
4. 普通用户注册并登录，刷新后保留会话；不同账号使用不同浏览器或隐私窗口。
5. 管理员创建歌手、专辑、标签；普通用户上传音频，进入 pending 并可自行试听。
6. 游客不能访问待审音频；管理员审核通过后，游客能搜索播放并拖动进度，网络中可看到206响应。
7. 歌单私有和公开、添加排序、收藏、评论、管理员删除权限正确，刷新后保留。
8. 修改音乐后重新待审；下架后新的公开音频请求返回404。
9. 注销专用测试用户，验证音乐评论保留、本人歌单与收藏删除。此操作会真实删除该测试账号。
10. 重启后端和更新前端后，既有音频仍能访问；普通代码重启不应清空会话目录。

上传最多50 MiB，测试真实支持的 WAV、MP3 或 FLAC。重点观察上传耗时、音频 Range、登录 CSRF 与并发使用；现有自动化通过不代表已完成生产规模性能测试。

## 排错

| 现象 | 排查方向 |
| --- | --- |
| 页面仍显示演示模式 | 构建时没有设置 VITE_API_MODE=http，或浏览器仍取得旧产物 |
| API 返回 HTML | Nginx 的 API 路径被 SPA 回退处理、代理上游错误或代理路径被改写 |
| 登录后刷新退出 | Secure Cookie 与 HTTPS、域名路径、文件会话权限、不同实例是否共享目录 |
| 写请求403 CSRF_FAILED | Cookie和令牌、可信来源、Host、HTTPS scheme、反向代理头；不要关闭校验 |
| MySQL 1045 | 应用用户名、密码、账号 Host；不是网站登录密码 |
| MySQL 1044 或无权限 | 项目库授权、EXECUTE权限、DEFINER及安装者权限 |
| MySQL 1305 或接口500 | 所需过程不存在，先用管理连接执行严格对象检查 |
| 音频404 | 审核状态、所有权、数据库路径与实际音频文件是否同步迁移 |
| 上传413 | Nginx、其他代理和后端各层大小限制；后端单文件仍最多50 MiB |
| 502或504 | Gunicorn是否运行、绑定地址、超时、服务器资源、数据库可达性 |

保留响应中的 `request_id` 与后端日志关联，不记录或转发密码、Cookie、CSRF令牌、音频内容。`check_database` 报对象不可见时先用管理连接复核，不能因此直接重装。

## 更新和回退

发布前记录旧提交号、前端产物、后端依赖版本，并备份数据库与音频；更新代码不得清理 `.env` 或持久化目录。先构建验证，再切换前端产物和重启后端，最后执行外部冒烟检查。

当前初始化与09安装命令不是自动迁移工具。涉及 SQL 定义变化时，单独审查安装顺序、DEFINER、权限、兼容性和回退；不能认为切回 Git 提交就能回退数据库结构或恢复删除的数据。恢复数据库与音频时应保持引用一致。

测试站多人共享数据，审核、删除、注销都会影响其他测试者。使用专用测试账号和可丢弃的测试素材；重置共享环境前先明确数据保留要求。

## 本机交接状态与部署产出

本机 Windows 的 MySQL 8.0.46 曾只有12张表；2026-11-29按仓库脚本补装49个过程、8个触发器、3个索引，安装前后原有表数据一致。备份在本机仓库外的 `D:\my_database\shiyin-backups`，该路径与内容不会自动出现在服务器。

后端曾在独立 MySQL 测试库运行46项测试全部通过；补充对象检查测试后，普通测试24项通过、25项集成测试默认跳过，严格对象检查与6项公开接口检查通过。前端曾完成24项单元测试、12项浏览器测试和构建。以上为既有本机验证记录，目标服务器须重新记录实际结果。

部署 agent 完成后交付：实际访问地址、部署提交号、服务管理命令、配置和持久化路径、数据库账号用途与权限、SQL安装状态、验证结果、备份恢复方式和未解决事项。秘密凭据通过受保护渠道保管，不放进交接文档。

生产设置与运行服务还应结合 [Django 部署检查](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/) 审查，特别是独立密钥、DEBUG、域名和 HTTPS。当前任务只交接文档，尚未配置或启动服务器服务。
