# Phase 4: 优质视频库自动构建

## 📋 功能概述

允许用户输入关键词，系统自动从YouTube搜索并采集100+优质视频，批量添加到视频库。

## 🎯 核心功能

### 1. 关键词视频搜索
- 用户输入多个关键词（支持中英文）
- 每个关键词搜索指定数量的视频（默认50个）
- 支持过滤条件：
  - 最短视频时长（默认5分钟）
  - 最长视频时长（默认60分钟）
  - 视频质量排序（相关性/观看次数/评分）
  - 上传时间筛选（最近一年/最近三年/全部）

### 2. 视频质量筛选
自动过滤低质量视频：
- 必须有字幕（自动或手动）
- 最低观看次数（可配置，默认10000）
- 排除直播、短视频、音乐MV
- 优先选择教育/TED/知名频道内容

### 3. 批量处理机制
- 后台异步批量添加视频
- 队列管理，避免重复添加
- 进度追踪和状态更新
- 失败重试机制

### 4. 采集进度监控
- 实时显示采集进度
- 成功/失败/跳过统计
- 详细日志查看
- 取消采集功能

## 🏗️ 技术架构

### 后端 API 设计

#### 1. 搜索视频 API
```python
POST /api/collection/search
{
  "keywords": ["machine learning", "deep learning"],
  "videos_per_keyword": 50,
  "min_duration": 300,        # 5分钟
  "max_duration": 3600,       # 60分钟
  "order": "relevance",       # relevance/viewCount/rating
  "published_after": "2023-01-01"
}

Response:
{
  "videos_found": 85,
  "videos": [
    {
      "video_id": "...",
      "title": "...",
      "duration": 1200,
      "view_count": 50000,
      "has_captions": true
    }
  ]
}
```

#### 2. 批量添加 API
```python
POST /api/collection/batch-add
{
  "video_ids": ["abc123", "def456", ...],
  "auto_skip_existing": true
}

Response:
{
  "collection_id": "uuid-...",
  "total_videos": 100,
  "status": "processing"
}
```

#### 3. 采集进度 API
```python
GET /api/collection/{collection_id}/status

Response:
{
  "collection_id": "...",
  "status": "processing",  # processing/completed/cancelled
  "total": 100,
  "processed": 45,
  "succeeded": 40,
  "failed": 3,
  "skipped": 2,
  "current_video": {
    "title": "...",
    "progress": 70
  }
}
```

### 数据库 Schema

新增 Collection 表：
```sql
CREATE TABLE collections (
    id UUID PRIMARY KEY,
    name VARCHAR(255),
    keywords TEXT[],
    status VARCHAR(20),  -- processing/completed/cancelled/failed
    total_videos INTEGER,
    processed_count INTEGER DEFAULT 0,
    success_count INTEGER DEFAULT 0,
    failed_count INTEGER DEFAULT 0,
    skipped_count INTEGER DEFAULT 0,
    created_at TIMESTAMP,
    completed_at TIMESTAMP,
    user_id UUID  -- 预留多用户支持
);

CREATE TABLE collection_videos (
    id UUID PRIMARY KEY,
    collection_id UUID REFERENCES collections(id),
    video_id UUID REFERENCES videos(id),
    youtube_video_id VARCHAR(20),
    status VARCHAR(20),  -- pending/processing/success/failed/skipped
    error_message TEXT,
    added_at TIMESTAMP
);
```

### Celery 任务设计

#### 1. 批量采集任务
```python
@celery_app.task
def batch_collection_task(collection_id: str):
    """主采集任务，协调整个批量添加流程"""
    # 1. 获取采集任务信息
    # 2. 遍历每个视频
    # 3. 调用 index_video_task 处理
    # 4. 更新采集进度
    # 5. 完成后更新状态
```

#### 2. YouTube 搜索服务
```python
class YouTubeSearchService:
    def search_videos(self, keywords, max_results=50, filters=None):
        """使用 YouTube Data API v3 搜索视频"""
        # 1. 构建搜索查询
        # 2. 应用过滤条件
        # 3. 获取视频详情（时长、字幕、统计）
        # 4. 质量筛选
        # 5. 返回符合条件的视频列表
```

## 🎨 前端界面设计

### 1. 采集配置页面
```
┌─────────────────────────────────────────────┐
│ 📚 智能视频库构建                              │
├─────────────────────────────────────────────┤
│                                              │
│ 关键词设置                                    │
│ ┌─────────────────────────────────────────┐ │
│ │ machine learning                         │ │
│ │ deep learning                            │ │
│ │ neural networks                          │ │
│ └─────────────────────────────────────────┘ │
│ 提示：每行一个关键词，支持中英文              │
│                                              │
│ 采集设置                                      │
│ 每个关键词视频数: [50    ] ▼                │
│ 最短时长(分钟):   [5     ] ▼                │
│ 最长时长(分钟):   [60    ] ▼                │
│ 排序方式:         [相关性  ] ▼              │
│                                              │
│ 质量筛选                                      │
│ ☑ 必须有字幕                                 │
│ ☑ 跳过已存在视频                             │
│ ☑ 只采集教育类内容                           │
│                                              │
│ [开始采集]  [预览搜索结果]                   │
└─────────────────────────────────────────────┘
```

### 2. 采集进度页面
```
┌─────────────────────────────────────────────┐
│ 采集进度                                      │
├─────────────────────────────────────────────┤
│                                              │
│ 总进度: [████████░░] 45/100 (45%)           │
│                                              │
│ 统计信息                                      │
│ ✅ 成功: 40    ❌ 失败: 3    ⏭️ 跳过: 2       │
│                                              │
│ 当前处理                                      │
│ 视频: Introduction to Machine Learning       │
│ 进度: [██████░░░░] 70%                      │
│ 步骤: Generating embeddings                  │
│                                              │
│ 最近日志                                      │
│ ┌─────────────────────────────────────────┐ │
│ │ [14:23:45] ✅ "Neural Networks" 处理成功  │ │
│ │ [14:23:30] ⏭️ "Intro to AI" 已存在跳过    │ │
│ │ [14:23:15] ❌ "ML Tutorial" 无字幕        │ │
│ └─────────────────────────────────────────┘ │
│                                              │
│ [取消采集]  [查看详细日志]                   │
└─────────────────────────────────────────────┘
```

## 📝 实现步骤

### Step 1: 后端基础设施
- [ ] 创建数据库迁移（Collection 和 CollectionVideo 表）
- [ ] 创建 ORM 模型
- [ ] 创建 Pydantic schemas

### Step 2: YouTube 搜索服务
- [ ] 实现 YouTubeSearchService
- [ ] 视频质量筛选逻辑
- [ ] 字幕检测

### Step 3: 批量采集 API
- [ ] POST /api/collection/search - 搜索预览
- [ ] POST /api/collection/batch-add - 启动采集
- [ ] GET /api/collection/{id}/status - 进度查询
- [ ] DELETE /api/collection/{id} - 取消采集

### Step 4: Celery 批量任务
- [ ] batch_collection_task - 主协调任务
- [ ] 进度更新机制
- [ ] 错误处理和重试

### Step 5: 前端页面
- [ ] CollectionPage.tsx - 采集配置页面
- [ ] CollectionProgressPage.tsx - 进度监控
- [ ] API 客户端函数

### Step 6: 测试和优化
- [ ] 单元测试
- [ ] 集成测试
- [ ] 性能优化（并发控制）

## ⚠️ 注意事项

### YouTube API 配额限制
- YouTube Data API v3 每日配额：10,000 units
- 搜索操作：100 units/request
- 视频详情：1 unit/video
- 建议：每次采集控制在100个视频以内

### 并发控制
- 避免同时处理过多视频导致资源耗尽
- 使用 Celery 速率限制
- 建议：同时处理 3-5 个视频

### 错误处理
- Bot 检测：提示更新 cookies
- 配额超限：延迟处理或次日重试
- 网络错误：自动重试 3 次

## 🎯 预期效果

用户输入 3 个关键词，每个关键词 50 个视频：
- 搜索阶段：30 秒
- 质量筛选：筛选出 100 个优质视频
- 批量处理：30-60 分钟（取决于视频时长和字幕获取）
- 最终成功率：70-80%（排除无字幕、地区限制等）

**文档版本**：1.0
**创建日期**：2025-10-05
**状态**：设计中
