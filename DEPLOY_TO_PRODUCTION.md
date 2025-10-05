# 🚀 生产环境部署指南

## 概述

本指南将帮助你将视频问答平台部署到自己的服务器上，并上传代码到 GitHub。

## 📋 前置要求

### 服务器要求
- **操作系统**: Ubuntu 20.04+ / CentOS 7+ / Debian 10+
- **内存**: 最少 4GB RAM (推荐 8GB+)
- **存储**: 最少 20GB (推荐 50GB+ 用于视频缓存)
- **CPU**: 2 核心+ (推荐 4 核心+)
- **网络**: 公网 IP 或域名

### 软件要求
- Docker 20.10+
- Docker Compose 2.0+
- Git
- (可选) Nginx 作为反向代理

## 🔧 部署步骤

### 1. 服务器准备

#### 1.1 连接到服务器
```bash
ssh username@your-server-ip
```

#### 1.2 安装 Docker 和 Docker Compose

**Ubuntu/Debian:**
```bash
# 更新包索引
sudo apt update

# 安装依赖
sudo apt install -y apt-transport-https ca-certificates curl software-properties-common

# 添加 Docker 官方 GPG key
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /usr/share/keyrings/docker-archive-keyring.gpg

# 添加 Docker 仓库
echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/docker-archive-keyring.gpg] https://download.docker.com/linux/ubuntu $(lsb_release -cs) stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

# 安装 Docker
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin

# 启动 Docker
sudo systemctl start docker
sudo systemctl enable docker

# 添加当前用户到 docker 组
sudo usermod -aG docker $USER

# 重新登录使权限生效
exit
# 重新 SSH 连接
```

**CentOS/RHEL:**
```bash
# 安装 Docker
sudo yum install -y yum-utils
sudo yum-config-manager --add-repo https://download.docker.com/linux/centos/docker-ce.repo
sudo yum install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin

# 启动 Docker
sudo systemctl start docker
sudo systemctl enable docker

# 添加用户到 docker 组
sudo usermod -aG docker $USER
```

#### 1.3 验证安装
```bash
docker --version
docker compose version
```

### 2. 克隆代码到服务器

```bash
# 克隆仓库
git clone https://github.com/QLZIX/video-qa-platform.git
cd video-qa-platform

# 或者如果还没有推送到 GitHub，可以使用 scp 上传
# 在本地执行:
# scp -r G:\video-qa-project username@your-server-ip:/home/username/video-qa-platform
```

### 3. 配置生产环境

#### 3.1 创建生产环境配置文件

```bash
# 复制环境变量模板
cp .env.example .env.production

# 编辑生产环境配置
nano .env.production
```

**生产环境配置示例 (`.env.production`):**
```bash
# Database
DB_PASSWORD=your-secure-password-here  # 使用强密码
POSTGRES_PASSWORD=your-secure-password-here
DATABASE_URL=postgresql+asyncpg://admin:your-secure-password-here@postgres:5432/video_qa

# Redis
REDIS_URL=redis://redis:6379/0

# OpenAI (必需)
OPENAI_API_KEY=sk-proj-your-openai-api-key

# YouTube Data API (推荐)
YOUTUBE_API_KEY=your-youtube-api-key

# RapidAPI (推荐 - 绕过 bot 检测)
RAPIDAPI_KEY=your-rapidapi-key
RAPIDAPI_HOST=youtube-media-downloader.p.rapidapi.com

# Environment
ENVIRONMENT=production
DEBUG=False

# CORS (添加你的域名)
CORS_ORIGINS=["https://yourdomain.com", "https://www.yourdomain.com"]
```

#### 3.2 创建生产环境 Docker Compose 文件

创建 `docker-compose.prod.yml`:
```yaml
version: '3.8'

services:
  # PostgreSQL
  postgres:
    image: pgvector/pgvector:pg15
    container_name: video-qa-postgres-prod
    restart: always
    environment:
      POSTGRES_DB: video_qa
      POSTGRES_USER: admin
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./backend/db/init.sql:/docker-entrypoint-initdb.d/init.sql
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U admin -d video_qa"]
      interval: 10s
      timeout: 5s
      retries: 5
    networks:
      - app-network

  # Redis
  redis:
    image: redis:7-alpine
    container_name: video-qa-redis-prod
    restart: always
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 3s
      retries: 5
    networks:
      - app-network

  # FastAPI Backend
  api:
    build:
      context: ./backend
      dockerfile: Dockerfile
    container_name: video-qa-api-prod
    restart: always
    env_file:
      - .env.production
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
    volumes:
      - ./backend/cookies:/app/cookies
      - /tmp:/tmp
    networks:
      - app-network
    command: uvicorn app.main:app --host 0.0.0.0 --port 8000

  # Celery Worker
  celery_worker:
    build:
      context: ./backend
      dockerfile: Dockerfile
    container_name: video-qa-celery-prod
    restart: always
    env_file:
      - .env.production
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
    volumes:
      - ./backend/cookies:/app/cookies
      - /tmp:/tmp
    networks:
      - app-network
    command: celery -A app.tasks.celery_app worker --loglevel=info

  # Frontend
  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile.prod
    container_name: video-qa-frontend-prod
    restart: always
    environment:
      - VITE_API_URL=https://api.yourdomain.com  # 改为你的 API 域名
    networks:
      - app-network

  # Nginx (反向代理)
  nginx:
    image: nginx:alpine
    container_name: video-qa-nginx
    restart: always
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./nginx/ssl:/etc/nginx/ssl:ro  # SSL 证书
    depends_on:
      - api
      - frontend
    networks:
      - app-network

volumes:
  postgres_data:
  redis_data:

networks:
  app-network:
    driver: bridge
```

### 4. 配置 Nginx 反向代理

#### 4.1 创建 Nginx 配置

```bash
mkdir -p nginx
nano nginx/nginx.conf
```

**Nginx 配置示例:**
```nginx
events {
    worker_connections 1024;
}

http {
    upstream api {
        server api:8000;
    }

    upstream frontend {
        server frontend:3000;
    }

    # HTTP 重定向到 HTTPS
    server {
        listen 80;
        server_name yourdomain.com www.yourdomain.com;

        location /.well-known/acme-challenge/ {
            root /var/www/certbot;
        }

        location / {
            return 301 https://$server_name$request_uri;
        }
    }

    # HTTPS - 主站点
    server {
        listen 443 ssl http2;
        server_name yourdomain.com www.yourdomain.com;

        # SSL 证书 (使用 Let's Encrypt)
        ssl_certificate /etc/nginx/ssl/fullchain.pem;
        ssl_certificate_key /etc/nginx/ssl/privkey.pem;

        # SSL 配置
        ssl_protocols TLSv1.2 TLSv1.3;
        ssl_ciphers HIGH:!aNULL:!MD5;
        ssl_prefer_server_ciphers on;

        # 前端
        location / {
            proxy_pass http://frontend;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
        }

        # API
        location /api/ {
            proxy_pass http://api/api/;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            # SSE 支持
            proxy_buffering off;
            proxy_cache off;
            proxy_set_header Connection '';
            proxy_http_version 1.1;
            chunked_transfer_encoding off;
        }

        # 静态文件缓存
        location ~* \.(js|css|png|jpg|jpeg|gif|ico|svg)$ {
            proxy_pass http://frontend;
            expires 1y;
            add_header Cache-Control "public, immutable";
        }
    }
}
```

#### 4.2 获取 SSL 证书 (Let's Encrypt)

```bash
# 安装 Certbot
sudo apt install -y certbot

# 获取证书
sudo certbot certonly --standalone -d yourdomain.com -d www.yourdomain.com

# 复制证书到 nginx 目录
sudo mkdir -p nginx/ssl
sudo cp /etc/letsencrypt/live/yourdomain.com/fullchain.pem nginx/ssl/
sudo cp /etc/letsencrypt/live/yourdomain.com/privkey.pem nginx/ssl/

# 设置权限
sudo chmod 644 nginx/ssl/fullchain.pem
sudo chmod 600 nginx/ssl/privkey.pem
```

### 5. 创建前端生产环境 Dockerfile

创建 `frontend/Dockerfile.prod`:
```dockerfile
# Build stage
FROM node:20-alpine AS builder

WORKDIR /app

# Copy package files
COPY package*.json ./

# Install dependencies
RUN npm ci

# Copy source code
COPY . .

# Build for production
RUN npm run build

# Production stage
FROM nginx:alpine

# Copy built files
COPY --from=builder /app/dist /usr/share/nginx/html

# Copy nginx config
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Expose port
EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
```

创建 `frontend/nginx.conf`:
```nginx
server {
    listen 80;
    server_name _;

    root /usr/share/nginx/html;
    index index.html;

    # Gzip
    gzip on;
    gzip_vary on;
    gzip_min_length 1024;
    gzip_types text/plain text/css text/xml text/javascript application/x-javascript application/xml+rss application/json;

    # SPA routing
    location / {
        try_files $uri $uri/ /index.html;
    }

    # Cache static assets
    location ~* \.(js|css|png|jpg|jpeg|gif|ico|svg)$ {
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
}
```

### 6. 启动服务

```bash
# 使用生产环境配置启动
docker compose -f docker-compose.prod.yml --env-file .env.production up -d

# 查看服务状态
docker compose -f docker-compose.prod.yml ps

# 查看日志
docker compose -f docker-compose.prod.yml logs -f
```

### 7. 配置防火墙

```bash
# Ubuntu UFW
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw allow 22/tcp  # SSH
sudo ufw enable

# CentOS Firewalld
sudo firewall-cmd --permanent --add-service=http
sudo firewall-cmd --permanent --add-service=https
sudo firewall-cmd --permanent --add-service=ssh
sudo firewall-cmd --reload
```

### 8. 设置自动更新 SSL 证书

```bash
# 添加 cron job
sudo crontab -e

# 添加以下行 (每天检查并更新证书)
0 3 * * * certbot renew --quiet && cp /etc/letsencrypt/live/yourdomain.com/fullchain.pem /path/to/nginx/ssl/ && cp /etc/letsencrypt/live/yourdomain.com/privkey.pem /path/to/nginx/ssl/ && docker compose -f /path/to/docker-compose.prod.yml restart nginx
```

## 📤 上传到 GitHub

### 1. 创建 .gitignore

在项目根目录创建 `.gitignore`:
```gitignore
# Environment variables
.env
.env.local
.env.production
.env.*.local

# Passwords and secrets
**/cookies/*.txt
**/cookies/*.json

# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
venv/
env/
ENV/
.venv

# Node
node_modules/
dist/
build/
*.log
npm-debug.log*

# Docker
*.log

# Database
*.db
*.sqlite
postgres_data/
redis_data/

# IDE
.vscode/
.idea/
*.swp
*.swo
*~

# OS
.DS_Store
Thumbs.db

# Temporary files
/tmp/
*.tmp

# SSL certificates (don't commit private keys!)
nginx/ssl/*.pem
nginx/ssl/*.key

# Test files
rapidapi_response.json
test_*.py
```

### 2. 初始化 Git 仓库 (如果还没有)

```bash
cd G:\video-qa-project

# 初始化 Git
git init

# 添加所有文件
git add .

# 首次提交
git commit -m "Initial commit: Video QA Platform with RapidAPI integration"
```

### 3. 连接到 GitHub

```bash
# 添加远程仓库
git remote add origin https://github.com/QLZIX/video-qa-platform.git

# 查看远程仓库
git remote -v

# 推送到 GitHub (首次)
git branch -M main
git push -u origin main
```

### 4. 后续更新

```bash
# 添加更改
git add .

# 提交更改
git commit -m "描述你的更改"

# 推送到 GitHub
git push origin main
```

## 🔒 安全建议

### 1. 环境变量安全
- ✅ **不要**将 `.env` 文件提交到 Git
- ✅ 使用 `.env.example` 作为模板
- ✅ 在服务器上创建 `.env.production`
- ✅ 使用强密码 (至少 16 位，包含大小写字母、数字、符号)

### 2. API 密钥管理
- ✅ 定期轮换 API 密钥
- ✅ 使用只读权限的 API 密钥 (如果可能)
- ✅ 监控 API 使用量

### 3. 服务器安全
- ✅ 启用防火墙
- ✅ 使用 SSH 密钥认证，禁用密码登录
- ✅ 定期更新系统和软件包
- ✅ 配置自动安全更新

```bash
# Ubuntu 自动安全更新
sudo apt install unattended-upgrades
sudo dpkg-reconfigure --priority=low unattended-upgrades
```

### 4. Docker 安全
- ✅ 定期更新镜像
- ✅ 扫描镜像漏洞
- ✅ 限制容器资源

### 5. 备份策略
```bash
# 备份数据库
docker exec video-qa-postgres-prod pg_dump -U admin video_qa > backup_$(date +%Y%m%d).sql

# 备份环境配置
cp .env.production .env.production.backup
```

## 📊 监控和维护

### 1. 查看日志
```bash
# 所有服务
docker compose -f docker-compose.prod.yml logs -f

# 特定服务
docker compose -f docker-compose.prod.yml logs -f api
docker compose -f docker-compose.prod.yml logs -f celery_worker
```

### 2. 监控资源使用
```bash
# Docker 容器资源使用
docker stats

# 系统资源
htop
df -h
free -h
```

### 3. 更新应用
```bash
# 拉取最新代码
git pull origin main

# 重新构建并启动
docker compose -f docker-compose.prod.yml build
docker compose -f docker-compose.prod.yml up -d

# 或使用一条命令
docker compose -f docker-compose.prod.yml up -d --build
```

## 🐛 故障排除

### 问题 1: 容器无法启动
```bash
# 查看容器日志
docker compose -f docker-compose.prod.yml logs <service-name>

# 检查容器状态
docker compose -f docker-compose.prod.yml ps -a
```

### 问题 2: 数据库连接失败
```bash
# 检查数据库是否健康
docker exec video-qa-postgres-prod pg_isready -U admin

# 查看数据库日志
docker logs video-qa-postgres-prod
```

### 问题 3: API 无法访问
```bash
# 检查 Nginx 配置
docker exec video-qa-nginx nginx -t

# 重启 Nginx
docker restart video-qa-nginx
```

### 问题 4: SSL 证书问题
```bash
# 检查证书有效期
sudo certbot certificates

# 手动更新证书
sudo certbot renew
```

## 📝 部署检查清单

部署前确认：
- [ ] 已配置所有环境变量
- [ ] 已设置强密码
- [ ] 已获取 SSL 证书
- [ ] 已配置域名 DNS
- [ ] 已配置防火墙
- [ ] 已创建 .gitignore
- [ ] 已测试服务启动
- [ ] 已配置备份策略
- [ ] 已设置监控

## 🎉 完成

访问你的域名，应该能看到运行的应用：
- **前端**: https://yourdomain.com
- **API 文档**: https://yourdomain.com/api/docs

恭喜！你的视频问答平台已成功部署到生产环境！

## 📞 获取帮助

如遇到问题：
1. 查看本文档的故障排除部分
2. 查看 GitHub Issues: https://github.com/QLZIX/video-qa-platform/issues
3. 查看服务日志获取详细错误信息
