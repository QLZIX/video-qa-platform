# 🚀 快速部署指南

## 📋 目录

1. [上传到 GitHub](#1-上传到-github)
2. [服务器部署](#2-服务器部署)
3. [域名配置](#3-域名配置)
4. [SSL 证书](#4-ssl-证书)
5. [启动服务](#5-启动服务)

---

## 1. 上传到 GitHub

### 方式 A: 使用脚本 (推荐 - Windows)

```bash
# 双击运行
setup_github.bat
```

### 方式 B: 手动命令

```bash
# 1. 初始化 Git
git init

# 2. 添加远程仓库
git remote add origin https://github.com/QLZIX/video-qa-platform.git

# 3. 添加所有文件
git add .

# 4. 提交
git commit -m "Initial commit: Video QA Platform"

# 5. 推送到 GitHub
git branch -M main
git push -u origin main
```

### ⚠️ 注意事项

- 确保 `.gitignore` 文件存在 ✅
- **永远不要**提交 `.env` 文件 ❌
- **永远不要**提交 `cookies` 文件 ❌
- 使用 Personal Access Token 如果启用了 2FA

### 如何获取 GitHub Personal Access Token

1. 访问 https://github.com/settings/tokens
2. 点击 "Generate new token (classic)"
3. 勾选 `repo` 权限
4. 复制 token
5. 在 Git 命令提示时使用 token 作为密码

---

## 2. 服务器部署

### 2.1 准备服务器

**最低要求:**
- Ubuntu 20.04+ / CentOS 7+ / Debian 10+
- 4GB RAM (推荐 8GB+)
- 20GB 磁盘空间
- 公网 IP 或域名

### 2.2 连接服务器

```bash
ssh username@your-server-ip
```

### 2.3 一键安装 Docker (Ubuntu/Debian)

```bash
# 下载并运行安装脚本
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

# 添加用户到 docker 组
sudo usermod -aG docker $USER

# 重新登录使权限生效
exit
# 重新 SSH 连接
```

### 2.4 克隆代码

```bash
# 克隆仓库
git clone https://github.com/QLZIX/video-qa-platform.git
cd video-qa-platform
```

### 2.5 配置环境变量

```bash
# 复制模板
cp .env.production.example .env.production

# 编辑配置
nano .env.production
```

**必须修改的配置:**
```bash
# 1. 数据库密码 (使用强密码!)
DB_PASSWORD=your-strong-password-here
POSTGRES_PASSWORD=your-strong-password-here

# 2. OpenAI API Key
OPENAI_API_KEY=sk-proj-your-key

# 3. RapidAPI Key (推荐)
RAPIDAPI_KEY=your-rapidapi-key

# 4. 域名
CORS_ORIGINS=["https://yourdomain.com"]
```

---

## 3. 域名配置

### 3.1 DNS 设置

在你的域名服务商（如阿里云、腾讯云、Cloudflare）设置 DNS：

| 类型 | 主机记录 | 记录值 |
|------|---------|--------|
| A | @ | 你的服务器 IP |
| A | www | 你的服务器 IP |
| A | api | 你的服务器 IP |

**示例:**
```
yourdomain.com        → 123.456.789.0
www.yourdomain.com    → 123.456.789.0
api.yourdomain.com    → 123.456.789.0
```

### 3.2 等待 DNS 生效

```bash
# 检查 DNS 是否生效 (通常 5-30 分钟)
nslookup yourdomain.com
ping yourdomain.com
```

---

## 4. SSL 证书

### 方式 A: 使用 Let's Encrypt (免费，推荐)

```bash
# 1. 安装 Certbot
sudo apt update
sudo apt install -y certbot

# 2. 获取证书
sudo certbot certonly --standalone \
  -d yourdomain.com \
  -d www.yourdomain.com \
  --email your-email@example.com \
  --agree-tos

# 3. 创建 SSL 目录
mkdir -p nginx/ssl

# 4. 复制证书
sudo cp /etc/letsencrypt/live/yourdomain.com/fullchain.pem nginx/ssl/
sudo cp /etc/letsencrypt/live/yourdomain.com/privkey.pem nginx/ssl/

# 5. 设置权限
sudo chmod 644 nginx/ssl/fullchain.pem
sudo chmod 600 nginx/ssl/privkey.pem
sudo chown $USER:$USER nginx/ssl/*
```

### 方式 B: 使用自签名证书 (仅用于测试)

```bash
# 创建自签名证书
mkdir -p nginx/ssl
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout nginx/ssl/privkey.pem \
  -out nginx/ssl/fullchain.pem \
  -subj "/C=CN/ST=State/L=City/O=Organization/CN=yourdomain.com"
```

### 4.1 配置 Nginx

创建 `nginx/nginx.conf`:

```bash
mkdir -p nginx
cat > nginx/nginx.conf << 'EOF'
events {
    worker_connections 1024;
}

http {
    upstream api {
        server api:8000;
    }

    upstream frontend {
        server frontend:80;
    }

    # HTTP -> HTTPS 重定向
    server {
        listen 80;
        server_name yourdomain.com www.yourdomain.com;
        return 301 https://$server_name$request_uri;
    }

    # HTTPS
    server {
        listen 443 ssl http2;
        server_name yourdomain.com www.yourdomain.com;

        ssl_certificate /etc/nginx/ssl/fullchain.pem;
        ssl_certificate_key /etc/nginx/ssl/privkey.pem;

        # 前端
        location / {
            proxy_pass http://frontend;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
        }

        # API
        location /api/ {
            proxy_pass http://api/api/;
            proxy_set_header Host $host;
            proxy_buffering off;
            proxy_cache off;
        }
    }
}
EOF
```

**⚠️ 重要**: 将上面的 `yourdomain.com` 替换为你的实际域名！

---

## 5. 启动服务

### 5.1 构建和启动

```bash
# 使用生产环境配置启动
docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build
```

### 5.2 检查服务状态

```bash
# 查看运行状态
docker compose -f docker-compose.prod.yml ps

# 查看日志
docker compose -f docker-compose.prod.yml logs -f
```

### 5.3 配置防火墙

```bash
# Ubuntu (UFW)
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw allow 22/tcp
sudo ufw enable

# CentOS (Firewalld)
sudo firewall-cmd --permanent --add-service=http
sudo firewall-cmd --permanent --add-service=https
sudo firewall-cmd --reload
```

---

## 6. 验证部署

### 6.1 访问网站

打开浏览器访问：
- **前端**: https://yourdomain.com
- **API 文档**: https://yourdomain.com/api/docs

### 6.2 测试功能

1. ✅ 页面加载正常
2. ✅ 可以添加视频
3. ✅ 视频处理成功
4. ✅ 可以进行问答

### 6.3 查看日志

```bash
# API 日志
docker logs video-qa-api-prod -f

# Celery 日志
docker logs video-qa-celery-prod -f

# Nginx 日志
docker logs video-qa-nginx -f
```

---

## 🔧 常用命令

### 重启服务
```bash
docker compose -f docker-compose.prod.yml restart
```

### 停止服务
```bash
docker compose -f docker-compose.prod.yml down
```

### 更新代码
```bash
git pull origin main
docker compose -f docker-compose.prod.yml up -d --build
```

### 查看资源使用
```bash
docker stats
```

### 备份数据库
```bash
docker exec video-qa-postgres-prod pg_dump -U admin video_qa > backup_$(date +%Y%m%d).sql
```

---

## 🐛 故障排除

### 问题 1: 容器无法启动

```bash
# 查看具体错误
docker compose -f docker-compose.prod.yml logs <service-name>

# 检查配置
docker compose -f docker-compose.prod.yml config
```

### 问题 2: SSL 证书问题

```bash
# 检查证书文件
ls -la nginx/ssl/

# 测试 Nginx 配置
docker run --rm -v $(pwd)/nginx/nginx.conf:/etc/nginx/nginx.conf:ro nginx:alpine nginx -t
```

### 问题 3: 无法访问网站

```bash
# 检查防火墙
sudo ufw status  # Ubuntu
sudo firewall-cmd --list-all  # CentOS

# 检查端口占用
sudo netstat -tulpn | grep -E '80|443'

# 检查 DNS
nslookup yourdomain.com
```

### 问题 4: 数据库连接失败

```bash
# 检查数据库
docker exec video-qa-postgres-prod pg_isready -U admin

# 重启数据库
docker restart video-qa-postgres-prod
```

---

## 📞 获取帮助

1. 查看完整文档: [DEPLOY_TO_PRODUCTION.md](./DEPLOY_TO_PRODUCTION.md)
2. 查看常见问题: [README.md](./README.md)
3. GitHub Issues: https://github.com/QLZIX/video-qa-platform/issues

---

## ✅ 部署检查清单

部署前确认：
- [ ] 已推送代码到 GitHub
- [ ] 服务器已安装 Docker
- [ ] 已配置 `.env.production`
- [ ] 已设置 DNS 记录
- [ ] 已获取 SSL 证书
- [ ] 已配置 Nginx
- [ ] 已配置防火墙
- [ ] 已测试服务启动

部署后确认：
- [ ] 网站可以访问
- [ ] HTTPS 正常工作
- [ ] 可以添加视频
- [ ] 视频处理成功
- [ ] 问答功能正常
- [ ] 已设置备份计划

---

**恭喜！你的视频问答平台已成功部署！** 🎉
