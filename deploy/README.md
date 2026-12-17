# Huawei-1 部署记录

2026-11-29 已部署。访问：https://113.44.166.122 ，管理页面：https://113.44.166.122/admin/reviews 。

当前为独立服务器新数据库，没有迁移开发机数据和音频。普通用户可自行注册。管理员用户名为 肖杰方，邮箱为 xiaojf@buaa.edu.cn，随机密码保存在服务器 `/root/shiyin-admin.txt`，通过 `ssh Huawei-1 'cat /root/shiyin-admin.txt'` 读取。

部署源为提交 `6eeffe6e81d9c60e3c5707788378fb94f445dce6` 加当前工作区改动，包括成员尚未提交的前端修改。前端按 `VITE_API_MODE=http VITE_API_BASE_URL=/api/v1` 构建，本机环境配置及数据没有上传。

- 前端：`/var/www/shiyin`，Nginx 提供静态页面并代理 `/api/`。
- 后端：`/srv/shiyin/app/backend`，Gunicorn 仅监听 `127.0.0.1:8000`，systemd 服务 `shiyin`，运行用户 `shiyin`，设置模块 `config.production`。
- 数据：MySQL 8.0.46，库 `shiyin`，12张表、49个过程、8个触发器完整；过程由本机 MySQL root 安装。应用账号仅 SELECT、EXECUTE，MySQL 仅本机监听。
- 音频和会话：`/var/lib/shiyin/runtime`，后端 `.runtime` 为符号链接。更新代码时保留此目录。
- 应用配置：后端 `.env`，权限600；管理配置 `.env.admin` 仅root读取，密码不写入文档。
- HTTPS：Let's Encrypt 公网 IP 证书，`/etc/letsencrypt/live/shiyin-ip/`。短期证书由 `/opt/certbot/bin/certbot` 配合 `shiyin-cert-renew.timer` 每天两次检查续期。部署模板在本目录。

学习小组模式启用 `SHIYIN_PRIVATE_SITE=true`，前端构建使用 `VITE_PRIVATE_SITE=true`。现有账号可登录，访客会跳转到登录页，匿名 API 无法读取曲库或音频，自助注册已关闭。生产机上的 Nginx 还包含其他项目配置，修改拾音路由时保留这些配置。

```bash
ssh Huawei-1
systemctl status shiyin nginx mysql
systemctl restart shiyin
journalctl -u shiyin -n 100
nginx -t && systemctl reload nginx
systemctl list-timers shiyin-cert-renew.timer
```

验证：前端生产构建通过；后端24项普通测试通过，25项集成测试按默认跳过；应用账号及管理账号对象检查通过；公网首页与查询API成功；真实HTTPS管理员登录、CSRF、会话恢复、退出均成功。未进行完整上传审核播放流程的浏览器验收。

备份需同时保留数据库、音频、服务器配置及受保护的凭据；可用服务器root运行 `mysqldump --single-transaction --routines --triggers --events shiyin` 导出数据库，并归档 `/var/lib/shiyin/runtime`。恢复到新实例前核对 DEFINER 和应用账号权限；已有库不要重跑初始化。

临时 sslip.io 域名受到云平台拦截，最终使用上述公网IP HTTPS链接。

