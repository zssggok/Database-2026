# 拾音：HTTP API 统一规范

> 契约版本：0.4；更新日期：2026-11-29。读者：前端、后端及数据库负责人。
>
> 本文所列 v1 后端接口均已实现，并完成独立 MySQL 测试库中的集成验证；实际前端联调待进行。测试与当前限制见第 13 节及后端说明。已有存储过程与 HTTP 接口分别维护，不能仅根据过程数量判断接口状态。
>
> 本文约定前后端通信方式；《SQL_交接文档.md》约定后端与数据库的调用方式。HTTP 字段与数据库列名分别维护，由后端转换。

## 1. 阅读与协作约定

- 前端优先阅读第 2～5 节，按第 6～11 节制作请求和 Mock 数据。
- 接口表中的“返回”均指统一响应体的 `data`，不代表完整响应体。
- 本文明确的路由、字段、类型和业务行为作为实现目标；第 13 节标记的缺口需要补齐后才能接入真实服务。
- 未列入本文的能力不默认存在。修改契约时，先更新本文并通知另一端，再变更实现和 Mock。
- 示例中的编号、名称和地址均为虚构数据，资源是否存在以实际环境为准。

关联文档：[产品与数据库设计](拾音_设计文档.md)、[SQL 交接文档](SQL_交接文档.md)、[SQL 安装及过程清单](sql/backend/README.md)。

## 2. 地址、请求和字段规则

### 2.1 基础地址

统一前缀为 `/api/v1`，路径不带结尾 `/`，例如：

```text
GET /api/v1/tracks?page=1&page_size=20
GET /api/v1/tracks/10
POST /api/v1/auth/login
```

前端集中配置 API 地址。开发时推荐由前端开发服务器把 `/api` 代理到 Django，浏览器按同源地址访问；实际端口在启动说明中记录，不写死在各页面中。

后端直接注册上述路由，不依赖 Django 自动补斜杠或重定向来接收写请求。路径名称使用小写复数名词，动作仅在审核、退出等确有需要时出现。

### 2.2 HTTP 方法

| 方法 | 语义 | 本项目规则 |
| --- | --- | --- |
| GET | 查询 | 不改变业务数据 |
| POST | 创建或执行动作 | 上传、新建、登录、审核等；默认不可盲目重试 |
| PUT | 完整设置本文规定的可写字段或幂等建立关系 | 必须提供接口规定的全部可写字段，不是替换资源的所有只读字段 |
| PATCH | 局部修改 | 本版暂不使用，避免“未传”与“清空”的混用 |
| DELETE | 删除资源或关系 | 成功仍返回 JSON，不使用空响应 |

### 2.3 请求内容

- 普通写请求使用 `Content-Type: application/json`；没有请求体时不必设置。
- 普通 JSON 请求体最大 16 KiB（16,384 字节），超出返回 `413 PAYLOAD_TOO_LARGE`；音频 multipart 上传按第 7.2 节单独限制。
- 音频上传使用 `multipart/form-data`，由浏览器根据 `FormData` 自动设置边界；不要手写该请求的 `Content-Type`。
- GET 筛选条件放在查询参数中；资源编号放在路径中。
- JSON 不允许重复键；未知的请求体字段返回 `400 VALIDATION_ERROR`，避免字段拼错却假装成功。
- 列表接口仅接受已列出的查询参数；未知参数返回 `400 VALIDATION_ERROR`。
- 不接受客户端指定可信身份、审核人、文件路径、文件哈希或时长。`user_id` 和 `role` 只有在接口明确规定为操作目标或可写字段时才可传入，例如管理员赋权；不能作为请求者自身的身份或权限依据。

### 2.4 字段类型与空值

| 项目 | 统一规则 |
| --- | --- |
| 字段名 | `snake_case`，如 `created_at`、`artist_ids` |
| 编号 | 正整数 JSON number，范围 1～2,147,483,647；路径和查询参数按同一范围解析，不接受布尔值或有小数部分的值 |
| 布尔值 | JSON 使用 `true` / `false`，不使用 `0`、`1` 或字符串 |
| 时间 | ISO 8601，必须包含时区，例如 `2026-11-29T14:30:00+08:00`；前端按时间值解析 |
| 日期 | `YYYY-MM-DD`，例如专辑发行日期 |
| 时长 | `duration_seconds`，正整数，单位为秒 |
| 可空标量 | 用 `null`，不使用 `"null"` 或 `undefined` |
| 集合 | 无数据用 `[]`，不用 `null` |
| 未传字段 | 必填字段缺失报错；可选字段使用接口明确规定的默认值 |
| 清空字段 | 可空字段显式传 `null`；关联集合传 `[]` |
| 空字符串 | 查询中的可选关键词 `""` 视为未筛选；可空文本的空白值规范化为 `null`；必填文本拒绝全空白 |

用户名、名称、邮箱和普通文本去除首尾空白后验证；评论保留正文，仅用去除首尾空白的结果判断是否为空。密码不做裁剪或大小写转换。普通文本按纯文本显示，不当作 HTML 渲染。

数据库现有 `DATETIME` 不含时区。后端接入时必须确定数据库时间的实际时区，再转换成上述格式，不能直接给未知时区的时间追加 `Z`。

## 3. 统一响应与错误

### 3.1 JSON 响应体

所有 JSON 响应固定包含以下五个字段，不再额外嵌套 `result` 或 `response`：

```json
{
  "code": "OK",
  "message": "成功",
  "data": {"id": 10},
  "errors": [],
  "request_id": "71c8ed61ef4b499b9bdb4bc0bc38f647"
}
```

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `code` | string | 成功固定为 `OK`；失败为稳定的业务错误码 |
| `message` | string | 可展示的提示，前端不通过匹配此文字判断错误种类 |
| `data` | object / null | 成功数据；无载荷成功和所有失败均为 `null`；列表也包在对象内 |
| `errors` | array | 字段错误数组；没有字段错误时为 `[]` |
| `request_id` | string | 服务端生成的请求标识，便于联调定位问题 |

响应头同步返回 `X-Request-ID`。修改、删除等没有业务载荷的成功响应使用 `data: null`。

参数错误示例：

```json
{
  "code": "VALIDATION_ERROR",
  "message": "请求参数不合法",
  "data": null,
  "errors": [
    {"field": "username", "code": "MAX_LENGTH", "message": "用户名最多 7 个字符"},
    {"field": "artist_ids[0]", "code": "NOT_FOUND", "message": "歌手不存在"}
  ],
  "request_id": "0fb972085fed4cfdb5b60c3cd95a378b0"
}
```

`errors` 的每项固定为 `field`、`code`、`message`；`field` 使用请求字段名，嵌套字段使用点号、数组元素使用下标。无法归属单个字段时用 `non_field_errors`。字段错误码使用 `REQUIRED`、`INVALID`、`MAX_LENGTH`、`MIN_LENGTH`、`OUT_OF_RANGE`、`DUPLICATE`、`NOT_FOUND`。

### 3.2 HTTP 状态与业务错误码

**使用真实 HTTP 状态码，不把所有响应都返回成 200。** 前端同时依据 HTTP 状态和 `code` 处理。

| HTTP | `code` | 含义与前端建议 |
| --- | --- | --- |
| 200 | `OK` | 查询、修改、动作、删除成功 |
| 201 | `OK` | 创建新账号、音乐、歌单、歌单曲目关联、评论或资料成功 |
| 400 | `INVALID_JSON` | JSON 格式错误 |
| 400 | `VALIDATION_ERROR` | 参数、类型、长度、范围不合法，展示字段错误 |
| 401 | `AUTH_REQUIRED` | 未登录、会话过期或账号已注销，清空本地用户状态 |
| 401 | `INVALID_CREDENTIALS` | 用户名或密码错误，统一提示，不区分账号是否存在 |
| 403 | `PERMISSION_DENIED` | 已登录但无操作权限 |
| 403 | `CSRF_FAILED` | CSRF 校验失败，重新获取令牌后由用户重新提交 |
| 404 | `NOT_FOUND` | 资源不存在，或当前身份不可查看该资源 |
| 405 | `METHOD_NOT_ALLOWED` | 路径不支持该方法；同时返回 `Allow` 响应头 |
| 409 | `USERNAME_EXISTS` | 用户名重复 |
| 409 | `EMAIL_EXISTS` | 邮箱重复 |
| 409 | `AUDIO_EXISTS` | 相同 SHA-256 的音频已存在，不泄露非公开音乐信息 |
| 409 | `TAG_NAME_EXISTS` | 标签名重复 |
| 409 | `TRACK_ALREADY_IN_PLAYLIST` | 曲目已在歌单内 |
| 409 | `INVALID_STATE` | 当前状态不允许该操作，例如审核已处理的音乐 |
| 409 | `RESOURCE_IN_USE` | 歌手、专辑或标签仍有引用，不能删除 |
| 413 | `PAYLOAD_TOO_LARGE` | 请求体或音频超过大小限制 |
| 415 | `UNSUPPORTED_MEDIA_TYPE` | 请求内容类型或音频格式不支持 |
| 416 | `RANGE_NOT_SATISFIABLE` | 音频字节区间无法满足，具体响应头见第 7.3 节 |
| 429 | `RATE_LIMITED` | 若启用限流，提示稍后再试，并返回 `Retry-After` |
| 500 | `INTERNAL_ERROR` | 未预期的服务端错误，不向前端输出 SQL 或堆栈 |
| 503 | `SERVICE_UNAVAILABLE` | 数据库或必要服务暂时不可用 |

私有歌单、非公开音乐的读取统一用 404 隐藏其存在；已通过可见性检查但没有写权限的操作用 403。错误不得包含数据库密码、密码哈希、原始 SQL、本机绝对路径或未公开资源详情。

后端负责把 Django 的 CSRF、404、405 等框架错误转换成上述 JSON。反向代理或网络故障可能返回非 JSON，前端请求层需有兜底提示。

### 3.3 列表与分页

除明确标记为固定集合的接口，所有列表使用以下 `data`：

```json
{
  "items": [],
  "pagination": {
    "page": 1,
    "page_size": 20,
    "total": 0,
    "total_pages": 0
  }
}
```

- `page` 默认 1，最小 1；`page_size` 默认 20，范围 1～100；非法值报 400，不静默修正。
- `total` 是满足当前筛选及可见性条件的记录数；`total_pages = ceil(total / page_size)`。
- 请求超出最后一页返回 200 和空 `items`，保留实际总数和请求页码。
- 服务端在 SQL 层筛选、计数、分页，不能先取全量数据再切片。
- 每个列表规定固定排序，并用编号作为同值时的第二排序键。当前不提供任意 `sort` 参数。
- 本版采用普通分页，不承诺并发新增或删除期间跨页结果的快照一致性；前端变更筛选后回到第 1 页。

## 4. 登录、Cookie 与 CSRF

### 4.1 认证方式

本版使用 **服务端 Session + Cookie**。前端不保存密码、不保存自定义登录 Token，也不提交 `Authorization: Bearer ...`。

- 会话 Cookie 名为 `sessionid`，由浏览器管理，设置 `HttpOnly`；HTTPS 环境设置 `Secure`。
- 会话空闲有效期统一为 24 小时，成功认证的请求续期；前端不根据本地计时器认定登录是否有效。
- 页面初始化调用 `GET /me` 恢复用户信息；401 表示当前未登录。
- 前端所有 API 请求设置 `credentials: "include"`，Axios 则设置 `withCredentials: true`。
- 后端每次处理认证请求都检查用户仍存在，并读取当前角色；前端隐藏按钮只负责交互，权限由后端保证。
- 登录成功轮换会话标识；退出、注销账号后清理会话。注销后即使旧 Cookie 尚存，也不能继续访问。
- 开发及部署优先同源代理；确需跨域时，后端明确配置允许来源、凭据和 CSRF 信任来源，不使用允许任意来源的凭据配置。

### 4.2 CSRF 流程

1. 页面首次写操作前调用 `GET /auth/csrf`，取得 `data.csrf_token`，同时接收必要 Cookie。
2. 所有 POST、PUT、DELETE 请求都携带 `X-CSRFToken`，包括注册和登录。
3. 登录成功会轮换 CSRF 令牌；使用登录响应中的新 `csrf_token` 替换内存值。
4. 退出成功同样使用响应中的新令牌；页面刷新、令牌失效后可以重新获取。
5. 收到 `403 CSRF_FAILED` 后刷新令牌并提示重新提交，不自动重放上传、评论、审核等操作。

`/auth/csrf`、登录、当前用户以及其他包含私人数据的 JSON 响应使用 `Cache-Control: no-store`。前端不持久化 CSRF 令牌到长期存储。

### 4.3 身份术语

| 标记 | 说明 |
| --- | --- |
| 公开 | 游客可访问 |
| 登录 | 普通用户和管理员可访问 |
| 本人 / 创建者 / 上传者 | 当前用户拥有该资源；管理员也不因此自动获得编辑权限 |
| 管理员 | 当前数据库角色为 `admin` |

## 5. 公共数据结构

以下结构是 HTTP 结构，不直接透传数据库的 `SELECT *`。对象内列出的字段均应返回，可空字段也不得省略。

### 5.1 用户与资料

| 结构 | 字段 |
| --- | --- |
| `User`，仅本人账号响应 | `id: number`、`username: string`、`email: string`、`nickname: string/null`、`bio: string/null`、`role: "user"/"admin"`、`created_at: string`、`updated_at: string` |
| `UserRef`，资源作者引用 | `id: number/null`、`display_name: string` |
| `ArtistRef` | `id: number`、`name: string` |
| `AlbumRef` | `id: number`、`name: string` |
| `TagRef` | `id: number`、`name: string` |
| `Artist` | `id`、`name`、`bio: string/null`、`created_at` |
| `Album` | `id`、`name`、`release_date: string/null`、`bio: string/null`、`artists: ArtistRef[]`、`created_at` |
| `Tag` | `id`、`name`、`description: string/null` |

未再次标注类型的 `id` 为 number，`name` 和时间字段为 string。`display_name` 优先昵称、其次用户名；已注销作者为 `{ "id": null, "display_name": "该用户已注销" }`。公开用户引用不包含邮箱、简介或角色。

### 5.2 音乐

`TrackSummary` 示例：

```json
{
  "id": 10,
  "name": "示例曲目",
  "duration_seconds": 180,
  "artists": [{"id": 1, "name": "示例歌手"}],
  "album": null,
  "tags": [{"id": 3, "name": "轻音乐"}],
  "uploader": {"id": 2, "display_name": "小音"},
  "status": "approved",
  "created_at": "2026-11-29T14:30:00+08:00"
}
```

| 结构 | 与 `TrackSummary` 的关系 |
| --- | --- |
| `TrackSummary` | 上述全部字段；非公开列表也使用同样结构，但 `status` 可为其他合法状态 |
| `TrackDetail` | 增加 `updated_at: string`、`audio_url: string`；仅公开已通过音乐 |
| `OwnedTrack` | 增加 `updated_at: string`、`preview_url: string`、`review: Review/null`；仅上传者使用 |
| `AdminTrack` | 增加 `updated_at: string`、`preview_url: string`、`review: Review/null`；仅管理员使用 |

`status` 只允许 `pending`、`approved`、`rejected`、`offline`。`Review` 为 `{ reviewer: UserRef, reviewed_at: string, comment: string/null }`；没有审核记录时 `review: null`，审核人注销时 `reviewer.id: null`。重新待审时清空旧审核记录。

`artists`、`tags` 按各自编号升序返回；没有关联时为 `[]`，没有专辑时 `album: null`。

`audio_url`、`preview_url` 是服务端生成的受控 API 相对地址，以 `/api/v1/` 开头，不是数据库路径。前端按 API 服务来源解析，不能根据文件名或 ID 拼接本机存储地址。私有音频预览地址同样依赖 Cookie；开发代理需覆盖音频路径。

### 5.3 歌单与评论

| 结构 | 字段 |
| --- | --- |
| `PlaylistSummary` | `id: number`、`name: string`、`bio: string/null`、`is_public: boolean`、`creator: UserRef`、`created_at: string`、`updated_at: string` |
| `PlaylistDetail` | `PlaylistSummary` 全部字段，加 `is_favorited: boolean`、`can_edit: boolean`、`can_delete: boolean` |
| `FavoriteItem` | `playlist: PlaylistSummary`、`favorited_at: string` |
| `PlaylistTrack` | `position: number`、`track: TrackSummary` |
| `Comment` | `id: number`、`content: string`、`author: UserRef`、`created_at: string`、`can_delete: boolean` |
| `HotPlaylist` | `id: number`、`name: string`、`favorite_count: number` |

游客的 `is_favorited` 和所有操作权限字段为 `false`。`can_edit` 仅创建者为 true；`can_delete` 对创建者和管理员为 true。这些字段用于页面展示，写接口仍会重新验证权限。

## 6. 账号接口

本节及后续接口路径均省略 `/api/v1`。

| 方法与路径 | 权限 | 请求 | 成功返回 `data` |
| --- | --- | --- | --- |
| `GET /auth/csrf` | 公开 | 无 | `{ csrf_token: string }` |
| `POST /auth/register` | 公开 | `username`、`email`、`password`；可选 `nickname` | 201，`{ user: User }`；不自动登录 |
| `POST /auth/login` | 公开 | `username`、`password` | `{ user: User, csrf_token: string }` |
| `POST /auth/logout` | 公开，可重复退出 | 无 | `{ csrf_token: string }`；清空当前会话 |
| `GET /me` | 登录 | 无 | `{ user: User }` |
| `PUT /me/profile` | 登录 | `nickname`、`bio`，均必传但可 null | `{ user: User }` |
| `DELETE /me` | 登录 | `{ current_password: string }` | `null`；校验密码后注销并清理会话 |
| `PUT /admin/users/{user_id}/role` | 管理员 | `{ role: "admin" }` | `{ id: number, role: "admin" }`；重复赋权成功 |

输入约束：

| 字段 | 规则 |
| --- | --- |
| `username` | 1～7 个字符，不含空白或控制字符；当前不扩展数据库长度 |
| `email` | 合法邮箱，最多 50 个字符；本项目统一去除首尾空白并转小写 |
| `password` / `current_password` | 新密码为 8～128 个字符；验密字段非空且最多 128 个字符；不裁剪 |
| `nickname` | null 或 1～50 个字符；注册省略时为 null |
| `bio` | null 或最多 2000 个字符 |

用户名是否重复最终以数据库唯一约束及实际排序规则为准；前端不自行把用户名转小写。数据库负责人需要在联调前固定大小写和重音比较规则。登录与注销验密失败均返回 `401 INVALID_CREDENTIALS`，注销失败时不删除账号、不撤销现有会话。

管理员赋权只支持授予 `admin`，不支持降权；首位管理员由受控初始化创建，不开放匿名初始化接口。

注销保留该用户上传的音乐与评论，作者引用转为已注销；其歌单与收藏删除。前端成功后回到游客状态。

## 7. 音乐、上传、播放与审核

### 7.1 查询接口

| 方法与路径 | 权限 | 查询参数 | 成功返回 `data` |
| --- | --- | --- | --- |
| `GET /tracks` | 公开 | 可选 `name`、`artist`、`tag_id`，以及分页 | `items: TrackSummary[]` 和 `pagination` |
| `GET /tracks/{track_id}` | 公开 | 无 | `{ track: TrackDetail }`，非 approved 返回 404 |
| `GET /me/tracks` | 登录 | 可选 `status`，以及分页 | `items: TrackSummary[]` 和 `pagination` |
| `GET /me/tracks/{track_id}` | 上传者 | 无 | `{ track: OwnedTrack }` |
| `GET /admin/tracks` | 管理员 | 可选 `status`，以及分页 | `items: TrackSummary[]` 和 `pagination` |
| `GET /admin/tracks/{track_id}` | 管理员 | 无 | `{ track: AdminTrack }` |

- `name` 最多 100 字符，`artist` 最多 100 字符；曲名和歌手使用包含匹配，筛选条件之间为 AND；当前一次只支持一个 `tag_id`。
  可用 `artist_id`、`album_id` 精确筛选；`tag_ids` 接收最多 50 个逗号分隔的标签编号，曲目须匹配全部指定标签。公开曲库可按 `newest`、`oldest`、`title` 或 `duration` 排序后分页。
- 本版关键词中的 `%` 和 `_` 保留现有 SQL 的 LIKE 通配符含义；前端提示按此规则，不声称它们是字面匹配。
- 公共列表仅返回 `approved`；个人列表返回自己的全部状态，管理列表返回全部状态。`status` 省略表示不限，传入时必须是合法枚举。
- 默认按 `created_at DESC, id DESC` 排序；管理员筛选 `status=pending` 时按 `created_at ASC, id ASC` 排序，便于先处理旧任务。

### 7.2 上传与修改

`POST /tracks`：登录用户上传，使用 `multipart/form-data`。

| 表单字段 | 类型及规则 |
| --- | --- |
| `audio` | 必传，一个音频文件；本版支持 MP3、FLAC、WAV，最大 50 MiB（52,428,800 字节） |
| `name` | 必传，1～100 个字符 |
| `album_id` | 可选，正整数字符串；不传表示单曲，不发送字符串 `"null"` |
| `artist_ids` | 必传，JSON 数组字符串，例如 `"[1,2]"`，允许 `"[]"` |
| `tag_ids` | 必传，JSON 数组字符串，例如 `"[3]"`，允许 `"[]"` |

关联数组元素必须是正整数且不重复，引用必须存在。当前不强制歌手或标签非空；后续如果更改此业务规则，需同步修改本文、SQL 和前端校验。

后端校验文件实际格式和可读取的正时长，计算 SHA-256；扩展名或浏览器 MIME 不能作为唯一依据。无法解析的音频返回 `400 VALIDATION_ERROR`，字段为 `audio`；已识别但不支持的格式返回 415。若时长包含小数，向上取整到秒。

所有大小限制在浏览器、Django 和反向代理中对齐；50 MiB 仅指音频文件，整请求限制需额外预留表单开销。上传失败清理本次新增文件，音乐及关联任一步失败不得留下半成品记录。

成功返回 201，`data: { track: OwnedTrack }`，状态为 `pending`。

`PUT /tracks/{track_id}`：仅上传者，JSON 完整提交以下四个字段：

```json
{
  "name": "修改后的曲名",
  "album_id": null,
  "artist_ids": [1, 2],
  "tag_ids": [3]
}
```

成功返回 `{ track: OwnedTrack }`。基础信息与全部关联整体更新，任何一步失败整体回滚；成功后**总是重新待审**，即使内容与原值相同。更新后的状态和审核信息以响应为准。

本版此接口只修改元信息，不接收音频替换。音频替换、用户自行删除音乐尚未纳入本版契约，前端暂不提供对应操作；若要实现，另行补充权限、文件生命周期及接口定义。

### 7.3 音频响应

| 方法与路径 | 可访问条件 |
| --- | --- |
| `GET /tracks/{track_id}/audio` | 公开，仅 approved |
| `GET /me/tracks/{track_id}/audio` | 登录且为上传者，可试听自己的全部状态音乐 |
| `GET /admin/tracks/{track_id}/audio` | 管理员，可试听全部状态音乐 |

这些接口成功返回二进制音频，**不使用 JSON 包装**；支持 HEAD，返回完整音频的响应头而不返回响应体，HEAD 忽略 Range。每次 GET、HEAD 和 Range 请求均检查权限及最新状态。

| 场景 | 响应 |
| --- | --- |
| 无 Range | 200、正确 `Content-Type`、`Content-Length`、`Accept-Ranges: bytes` |
| 合法的单个字节区间 | 206，并返回 `Content-Range` 和当前区间长度 |
| 合法但无法满足的字节区间 | 416，`Content-Range: bytes */总字节数`，GET 使用统一 JSON，错误码 `RANGE_NOT_SATISFIABLE` |
| 格式错误、未知单位或多区间 Range | 忽略 Range，按完整音频返回 200；本版不生成 multipart 多区间响应 |
| 无权访问、未通过、已删除或文件不存在 | 404；GET 使用统一 JSON，HEAD 不返回响应体 |

必须支持 `bytes=0-1023`、`bytes=1024-`、`bytes=-1024`。所有音频响应使用 `Cache-Control: private, no-store`，避免下架后客户端通过新请求复用公开缓存；已经下载到客户端的字节无法撤回。

前端使用服务端返回的 `audio_url` 或 `preview_url` 设置播放器 `src`。播放器网络失败时通过 `error` 事件显示“音频暂不可播放”，必要时重新获取详情，不尝试把音频响应当 JSON 解析。

### 7.4 审核和管理

| 方法与路径 | 权限 | 请求 | 成功返回 `data` |
| --- | --- | --- | --- |
| `POST /admin/tracks/{track_id}/review` | 管理员 | `status: "approved"/"rejected"`、`comment: string/null`，均必传 | `{ track: AdminTrack }` |
| `POST /admin/tracks/{track_id}/offline` | 管理员 | 无 | `{ track: AdminTrack }` |
| `DELETE /admin/tracks/{track_id}` | 管理员 | 无 | `null` |

`comment` 最多 2000 字符。审核只允许从 pending 转为 approved/rejected；下架只允许 approved → offline，状态冲突返回 `409 INVALID_STATE`。音乐不存在返回 404，删除已不存在音乐也返回 404。

管理员修改或管理自己的内容时仍遵循上传者接口规则，不提供编辑其他人音乐元信息的入口。成功审核、下架、编辑、删除后，前端刷新详情和受影响的列表。

## 8. 歌单与收藏

| 方法与路径 | 权限 | 请求或查询参数 | 成功返回 `data` |
| --- | --- | --- | --- |
| `POST /playlists` | 登录 | `name`；可选 `bio`，省略为 null | 201，`{ playlist: PlaylistDetail }`，初始私有 |
| `GET /playlists/{playlist_id}` | 按可见性 | 无 | `{ playlist: PlaylistDetail }` |
| `PUT /playlists/{playlist_id}` | 创建者 | `name`、`bio`、`is_public`，全部必传 | `{ playlist: PlaylistDetail }` |
| `DELETE /playlists/{playlist_id}` | 创建者或管理员 | 无 | `null` |
| `GET /me/playlists` | 登录 | 分页 | `items: PlaylistSummary[]` 和 `pagination` |
| `GET /playlists/{playlist_id}/tracks` | 按可见性 | 分页 | `items: PlaylistTrack[]` 和 `pagination` |
| `POST /playlists/{playlist_id}/tracks` | 创建者 | `{ track_id: number }` | 201，`{ track_id: number, position: number }` |
| `DELETE /playlists/{playlist_id}/tracks/{track_id}` | 创建者 | 无 | `null`；歌单存在且可编辑时，移除已不存在关联也成功 |
| `POST /playlists/{playlist_id}/tracks/swap` | 创建者 | `{ track_a_id: number, track_b_id: number }` | `null`；两个不同编号必须都在该歌单中 |
| `POST /playlists/{playlist_id}/tracks/batch` | 创建者 | `{ action, track_ids, previous? }` | `null` |
| `PUT /playlists/{playlist_id}/favorite` | 登录 | 无 | `{ is_favorited: true }` |
| `DELETE /playlists/{playlist_id}/favorite` | 登录 | 无 | `{ is_favorited: false }` |
| `GET /me/favorites` | 登录 | 分页 | `items: FavoriteItem[]` 和 `pagination` |
| `GET /playlists/hot` | 公开 | 无 | 固定集合 `{ items: HotPlaylist[] }`，最多 10 项，无分页 |

歌单名称 1～100 字符，简介为 null 或最多 2000 字符。`is_public` 为 JSON boolean。

批量操作支持 `add`、`remove` 和 `reorder`。前两者接收曲目编号数组，添加操作整体校验公开状态和重复入单，移除操作可重复提交。排序时 `track_ids` 是来源曲目和目标曲目，`previous` 是两者操作前的位置。服务端保留不可播放曲目的位置，发生位置冲突时返回 409。歌单详情提供公开收藏数和可播放曲目数。

业务约定：

- 公开歌单对游客可见；私有歌单仅创建者和管理员可见。不可见时，详情和曲目列表都返回 404，不能用空列表掩盖权限问题。
- 管理员可删除违规歌单、查看私有歌单，但不能编辑他人歌单信息、增删或交换他人歌单曲目。
- 新增曲目只接受 approved 音乐；重复加入返回 `409 TRACK_ALREADY_IN_PLAYLIST`。曲目不存在或不公开返回 404。
- 曲目列表仅返回 approved 音乐，按 `position ASC, track.id ASC` 排序；位置不保证连续，前端不要据此推算列表总数。
- 交换时任一曲目不在歌单内返回 404；交换后重新拉取列表，不在客户端推测服务端位置。
- 收藏 PUT 是幂等设置：歌单当前必须公开，已收藏时也成功。取消收藏是幂等操作，即使歌单转为私有、已删除或未收藏，也可清理自己的关系并成功；不泄露歌单资料。
- 收藏列表过滤当前不可见歌单；歌单转私有后不保证立即删除其他用户已有的收藏记录。
- 自建歌单按 `created_at DESC, id DESC` 排序，收藏按 `favorited_at DESC, playlist.id DESC` 排序，热门歌单按 `favorite_count DESC, id ASC` 排序。
- `/playlists/hot` 是静态路由，后端需避免被动态编号路由匹配；编号路由只匹配正整数。

## 9. 评论

| 方法与路径 | 权限 | 请求或查询参数 | 成功返回 `data` |
| --- | --- | --- | --- |
| `GET /tracks/{track_id}/comments` | 按音乐可见性 | 分页 | `items: Comment[]` 和 `pagination` |
| `POST /tracks/{track_id}/comments` | 登录，音乐必须 approved | `{ content: string }` | 201，`{ comment: Comment }` |
| `DELETE /comments/{comment_id}` | 评论作者或管理员 | 无 | `null`；不存在返回 404 |

- 评论为 1～1000 字符，拒绝全空白；不支持修改、回复或点赞。
- approved 音乐的评论公开；非公开音乐的评论仅上传者和管理员可读，其他身份统一 404。
- 先检查音乐可见性，再查询评论；可见但尚无评论返回 200 和空列表，不可见不能返回空列表冒充成功。
- 按 `created_at ASC, id ASC` 排序；前端依赖响应中的 `can_delete` 显示按钮，不通过昵称判断作者。
- 作者注销后保留评论；音乐删除时评论一并删除。

## 10. 歌手、专辑、标签

### 10.1 公开查询

| 方法与路径 | 查询参数 | 成功返回 `data` |
| --- | --- | --- |
| `GET /artists` | 可选 `q`，以及分页 | `items: Artist[]` 和 `pagination` |
| `GET /artists/{artist_id}` | 无 | `{ artist: Artist }` |
| `GET /albums` | 可选 `q`、`artist_id`，以及分页 | `items: Album[]` 和 `pagination` |
| `GET /albums/{album_id}` | 无 | `{ album: Album }` |
| `GET /tags` | 可选 `q`，以及分页 | `items: Tag[]` 和 `pagination` |
| `GET /tags/{tag_id}` | 无 | `{ tag: Tag }` |

`q` 是名称包含匹配，歌手和专辑最多 100 字符，标签最多 50 字符；与音乐搜索一致保留 LIKE 通配符含义。全部按 `id ASC` 排序；专辑的多个筛选之间为 AND，`artists` 按歌手编号升序返回。

这些资料允许公开查询，但只允许管理员维护。前端选择框也走分页查询，不能假设单页包含所有选项。

### 10.2 管理员维护

| 方法与路径 | 请求 | 成功返回 `data` |
| --- | --- | --- |
| `POST /admin/artists` | `name`；可选 `bio` | 201，`{ artist: Artist }` |
| `PUT /admin/artists/{artist_id}` | `name`、`bio`，均必传 | `{ artist: Artist }` |
| `DELETE /admin/artists/{artist_id}` | 无 | `null` |
| `POST /admin/albums` | `name`；可选 `release_date`、`bio` | 201，`{ album: Album }` |
| `PUT /admin/albums/{album_id}` | `name`、`release_date`、`bio`，均必传 | `{ album: Album }` |
| `DELETE /admin/albums/{album_id}` | 无 | `null` |
| `PUT /admin/albums/{album_id}/artists/{artist_id}` | 无 | `null`，幂等建立关联 |
| `DELETE /admin/albums/{album_id}/artists/{artist_id}` | 无 | `null`，关联已不存在也成功 |
| `POST /admin/tags` | `name`；可选 `description` | 201，`{ tag: Tag }` |
| `PUT /admin/tags/{tag_id}` | `name`、`description`，均必传 | `{ tag: Tag }` |
| `DELETE /admin/tags/{tag_id}` | 无 | `null` |

新增请求中省略的可空字段默认 null。歌手和专辑名称 1～100 字符，简介最多 2000 字符；标签名称 1～50 字符，说明最多 255 字符。日期必须是真实有效日期。

歌手名和专辑名不唯一；标签名称唯一。资料不存在时更新和删除返回 404；有引用不能删除时返回 `409 RESOURCE_IN_USE`。关联操作要求专辑、歌手均存在，否则 404。

## 11. 管理统计

`GET /admin/statistics/library` 返回各审核状态曲目数、待审时长分组，以及最近 12 个有上传记录的 UTC 月份的上传量。

| 方法与路径 | 权限 | 成功返回 `data` |
| --- | --- | --- |
| `GET /admin/statistics/tags` | 管理员 | 固定集合 `{ items: TagStats[] }`，无分页 |
| `GET /admin/statistics/uploads` | 管理员 | 分页；`items: UploadStats[]` 和 `pagination` |
| `GET /admin/statistics/deleted-uploads` | 管理员 | `{ uploader: UserRef, counts: StatusCounts }` |

统一按状态给出数量，不向前端透传数据库的分组行：

```json
{
  "pending": 2,
  "approved": 8,
  "rejected": 1,
  "offline": 0,
  "total": 11
}
```

- 上述结构为 `StatusCounts`，缺失状态补 0；`total` 为四种状态数量之和。
- `TagStats` 为 `{ tag: TagRef, counts: StatusCounts }`，按标签编号升序；没有音乐的标签也返回全 0。
- `UploadStats` 为 `{ user: UserRef, counts: StatusCounts }`，按用户编号升序；包含没有上传的现存用户，分页总数按用户数计。
- 注销用户统计的 `uploader` 固定为已注销引用，统计所有上传者为空的音乐；没有记录时仍返回全 0。
- 标签统计包含所有状态；同一音乐可计入多个标签，不得将各标签总数相加当作系统音乐总数。用户上传统计不包含已注销用户，后者单独展示。

## 12. 前端接入示例与交互规则

### 12.1 最小请求示例

以下假设浏览器通过同源代理访问 API。正式项目把地址、CSRF 和错误解析集中在一个请求模块中。

```javascript
const API_BASE = "/api/v1";
let csrfToken = "";

async function readJson(response) {
  const contentType = response.headers.get("content-type") || "";
  if (!contentType.includes("application/json")) {
    throw new Error(`服务响应异常（HTTP ${response.status}）`);
  }
  const body = await response.json();
  if (!response.ok || body.code !== "OK") {
    const error = new Error(body.message || "请求失败");
    Object.assign(error, {
      status: response.status,
      code: body.code,
      errors: body.errors,
      requestId: body.request_id,
    });
    throw error;
  }
  return body.data;
}

async function refreshCsrf() {
  const response = await fetch(`${API_BASE}/auth/csrf`, {
    credentials: "include",
  });
  const data = await readJson(response);
  csrfToken = data.csrf_token;
}

async function login(username, password) {
  await refreshCsrf();
  const response = await fetch(`${API_BASE}/auth/login`, {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      "X-CSRFToken": csrfToken,
    },
    body: JSON.stringify({ username, password }),
  });
  const data = await readJson(response);
  csrfToken = data.csrf_token; // 登录后必须换成新令牌
  return data.user;
}

async function uploadTrack(file, name, artistIds, tagIds, albumId = null) {
  if (!csrfToken) await refreshCsrf();
  const form = new FormData();
  form.append("audio", file);
  form.append("name", name);
  form.append("artist_ids", JSON.stringify(artistIds));
  form.append("tag_ids", JSON.stringify(tagIds));
  if (albumId !== null) form.append("album_id", String(albumId));

  const response = await fetch(`${API_BASE}/tracks`, {
    method: "POST",
    credentials: "include",
    headers: { "X-CSRFToken": csrfToken },
    body: form,
  });
  return readJson(response);
}
```

### 12.2 页面与异常处理

- 请求期间禁用重复提交；网络超时不代表操作一定失败，上传、创建、评论、审核等 POST 不自动重试，先刷新资源或提示用户确认。
- 初始 `GET /me` 的 `401 AUTH_REQUIRED` 正常表示游客，不弹出全局错误提示；受保护页面遇到该错误才引导登录。
- `401 INVALID_CREDENTIALS` 展示在当前表单，不能被请求拦截器一律处理成“退出并跳登录”。
- 列表分别处理加载、空数据、失败三种状态；失败不能伪装为空列表。
- 页面展示使用 `message`，程序分支使用 `code`；字段错误绑定到对应控件。记录 `request_id` 便于反馈，但不记录密码、Cookie 或音频文件内容。
- 所有写操作成功后使用响应替换本地资源，或重新拉取受影响列表；音乐编辑后必须更新审核状态。
- Mock 同样使用真实状态码、统一包装、null、分页和权限场景，至少覆盖游客、普通用户、管理员三种身份。

## 13. 当前开发缺口及实现要求

截至 2026-11-29，基础接口 `GET /api/v1/health` 已提供，公开访问，无参数，成功返回 200，统一包装的 `data` 为 `{ "status": "ok" }`。该接口只检查 Web 服务，不连接数据库、不表示业务已就绪。

以下认证接口及第6～11节其余接口均已实现；前端可开始接入，尚未完成实际前端联调：

| 接口 | 状态与行为 |
| --- | --- |
| `GET /auth/csrf` | 获取令牌并设置 CSRF Cookie |
| `POST /auth/register` | 校验字段、密码哈希、重复账号处理；注册后不自动登录 |
| `POST /auth/login` | 校验密码、撤销旧会话、建立新会话、轮换 CSRF |
| `POST /auth/logout` | 幂等退出并返回新 CSRF；无请求体或空 JSON 对象均可 |
| `GET /me` | 每次读取当前用户和角色，续期24小时；会话过期或用户不存在返回401 |

本地 MySQL 8.4.13 开发库已安装12张表、49个过程（原47个及09扩展2个）、8个触发器及3个额外索引，后端应用账号连接成功。测试使用随机独立库、独立账号及临时文件目录，开发库未插入测试数据。应用连接使用 UTC，验证范围见 [后端说明](backend/README.md)。

下表记录已实现范围；“已验证”指后端自动化验证，不代表实际前端联调或生产负载验证。

| 模块 | 已实现 | 验证重点 |
| --- | --- | --- |
| 用户 | 认证、资料修改、注销、管理员赋权 | 重复账号、会话/CSRF轮换、最新角色、注销保留与撤销会话、无变化修改 |
| 音乐查询 | 公开、个人、管理列表及详情，关联字段、SQL分页和计数 | approved过滤、归属、AND筛选、稳定排序及空页 |
| 上传 | 09完整上传过程、音频解析、SHA-256和受控文件保存 | 关联失败整体回滚及文件清理、并发重复音频仅保留一份 |
| 修改与审核 | 元信息及关联整体修改、审核、下架、管理删除 | 重新待审、清空旧审核、管理员不能编辑他人音乐 |
| 播放 | 公开播放、本人/管理员试听、HEAD、单区间Range | 权限、206/416、前后缀区间、下架后不可通过公开地址访问 |
| 歌单 | 增删改查、曲目增删交换、幂等收藏、热门列表 | 私有歌单与收藏过滤、管理员边界、并发添加位置唯一 |
| 评论 | 发表、列表、删除及作者权限字段 | 空白、正文保留、非公开音乐可见性、作者/管理员删除 |
| 资料 | 歌手/专辑/标签列表、搜索、详情及管理、专辑歌手关联 | 外键引用拒绝、标签重名、关联幂等、日期校验 |
| 统计 | 标签、用户上传、注销用户上传统计 | 分状态计数、零值补齐、用户分页及权限 |

文件与数据库不共享事务：已确认回滚的上传错误会清理本次文件；断连导致提交结果不明时保留文件，避免误删可能已提交的音频，由管理员核对孤立文件后处理。删除音乐后的文件清理失败只记录日志，不撤销已完成的数据库删除。开发和部署都不能公开映射音频存储目录。

本版保持第7.2节的范围：不提供音频替换及普通用户自行删除音乐。测试不覆盖所有浏览器或生产规模负载，前端播放器及表单还需实际联调。

后端与数据库实现遵循：

1. 使用数据库驱动游标执行原生 SQL / CALL，不使用 ORM 模型、QuerySet、模型序列化器或 ORM 自动建表；当前采用 PyMySQL 直接连接，Django 不配置 ORM 数据库后端。默认数据库 Session、内置用户认证和后台不能直接沿用，会话存储选用不依赖 ORM 的实现。
2. 数据库调用必须绑定参数，完整消费全部结果集，等待整个调用完成后再返回成功；数据库路径、哈希等内部字段不得直接透传。
3. 写过程自行管理事务，调用时不能已有事务；不启用请求级自动事务，也不把多个自行提交的 CALL 包进外层事务来声称整体原子性。完整上传等组合写操作需有单一事务入口。
4. 音乐、歌单和评论模块13处 `@@session.in_transaction` 已改为 MySQL 原生事务声明，在本地8.4.13完成安装与基础验证；其他兼容性、完整业务及并发仍须实际验证。不能把静态代码存在或安装成功视为所有业务运行通过。
5. SQL 的空结果或 `affected_rows=0` 不能一律当作 404；更新值未变化仍可成功，须正确区分不存在、无权访问和未变化。私有资源缺失与空集合也须区分。
6. 本文规定的幂等收藏、专辑歌手关联需在后端或数据库适配。只能识别并处理目标关系的重复键，不可把所有完整性异常吞掉当成功；仍要验证资源存在和当前权限。
7. 数据库 `SIGNAL` 当前缺少稳定业务编号，需建立明确的异常映射；不得把任意异常文字直接发给前端，或统一映射成“参数错误”。
8. 补齐多歌手、多标签查询时避免 JOIN 造成音乐重复或分页数量错误；列表和总数使用相同筛选、权限条件。
9. 对外接口成功必须与实际提交结果一致；写后读取详情时仍须按当前权限和状态构造响应，不能返回前端提交内容充当数据库事实。

建议实现顺序：认证与公开查询 → 上传、试听、审核、播放 → 歌单收藏 → 评论 → 资料管理和统计。每个接口完成后记录“开发完成 / 已联调 / 已验证”的实际状态，附环境与验证证据。

## 14. 变更与验收

### 14.1 契约变更

- 新增可选请求字段或扩展响应字段，需要先更新本文及示例，前端解析响应时忽略不认识的字段。
- 删除或重命名字段、变更类型、增加必填字段、变更权限、状态流转、默认排序或错误码，均为影响双方的变更，必须在代码修改前同步。
- `/api/v1` 内尽量保持兼容；必须破坏兼容且需要旧客户端并存时使用新版本前缀。课程开发期也要记录改动，不直接用“以代码为准”替代文档。
- 每次修改同步更新文首日期和下方变更记录；HTTP 契约、SQL 契约和前端 Mock 保持一致。

### 14.2 每个接口的完成标准

- 方法、路径、权限、字段、状态码与本文一致；JSON 错误及空结果格式一致。
- 正常请求、字段错误、未登录、无权限、对象不存在和重复操作有可复现验证结果。
- 音乐非公开、歌单转私有、作者注销等业务场景不泄露资源或错误展示作者。
- 组合写入验证失败回滚；文件操作验证失败清理；同一连接连续调用过程后可正常继续查询。
- 前端可以按文档接入，代码中没有数据库凭据、本机绝对路径或不必要的敏感响应字段。
- 文档验证以静态校对和示例检查为主；业务运行结论另在隔离测试环境实际验证后记录。

### 14.3 变更记录

| 日期 | 版本 | 内容 |
| --- | --- | --- |
| 2026-11-29 | 0.1 | 建立统一 HTTP 契约：认证、CSRF、响应、分页、错误、数据结构和各模块目标接口；标记实现缺口 |
| 2026-11-29 | 0.2 | 新增已提供的健康检查接口，更新最小服务及业务接口的开发状态 |
| 2026-11-29 | 0.3 | 标记五个认证接口已实现，补充普通 JSON 请求体16 KiB限制、退出空请求及认证验证范围 |
| 2026-11-29 | 0.4 | 完成全部v1接口、09事务扩展及模块验证；明确HEAD忽略Range、文件补偿与前端联调边界 |
