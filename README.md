# Database-2026
2026 BUAA 数据库作业代码

## 后端开发

Django 后端位于 [backend/](backend/README.md)。使用 Python 3.12、Django 5.2 LTS 和原生 SQL，通过 uv 管理环境。首次安装、启动和只读 MySQL 连接检查见后端说明。

## 项目文档

- [运行与服务器部署交接](DEPLOYMENT.md)：部署参数、SQL账号与安装、前后端配置、持久化、验证及排错，供部署 agent 接手。
- [API 统一规范](API_统一规范.md)：全部已实现的 v1 接口、登录与 CSRF、响应、错误、分页及前端接入示例。
- [产品功能与数据库设计](拾音_设计文档.md)：产品范围、数据结构、业务规则与团队分工。
- [SQL 交接文档](SQL_交接文档.md)：后端调用数据库的约定、过程接口与已知问题。
- [数据库脚本说明](sql/backend/README.md)：SQL 文件组织、安装顺序和过程清单。

## Vue 前端演示

前端位于 [frontend](frontend/README.md)，使用浅蓝色主题和模拟 API，包含音乐发现、播放器、登录注册、个人中心、歌单收藏、评论、上传表单及管理端审核、资料维护、统计与赋权页面。

```powershell
cd frontend
npm ci
npm run dev
```

默认在本机 `http://127.0.0.1:5173/` 预览，普通用户 `linjian`、管理员 `admin` 的演示密码均为 `demo1234`。真实后端接入配置、页面范围及检查命令见前端说明。
