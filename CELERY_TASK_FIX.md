# Celery Task Coordination Fix

## Problem

批量采集任务失败，错误信息: `"Never call result.get() within a task!"`

## Root Cause

在 `backend/app/tasks/collection.py` 的 `batch_collection_task` 中，使用了阻塞式的 `result.get(timeout=1800)` 来等待子任务完成:

```python
result = index_video_task.apply_async(args=[str(video.id)])
result.get(timeout=1800)  # ❌ 错误: Celery任务中不能同步等待子任务!
```

这违反了Celery的设计原则，导致任务死锁。

## Solution

重构为非阻塞式异步模式:

### 1. 主任务 (`batch_collection_task`)
- 触发所有视频的索引任务（非阻塞）
- 不等待结果，立即返回
- 启动监控任务

### 2. 监控任务 (`monitor_collection_task`)
- 定期检查所有视频的处理状态
- 更新采集任务的统计信息
- 如果还有处理中的视频，30秒后再次检查
- 全部完成后，标记采集任务为"completed"

## Changes

### `backend/app/tasks/collection.py`

**主要改动:**

1. **移除阻塞式等待** (lines 91-116):
```python
# OLD - 阻塞式
result = index_video_task.apply_async(args=[str(video.id)])
result.get(timeout=1800)  # ❌

# NEW - 非阻塞式
index_video_task.delay(str(video.id))  # ✅
```

2. **启动监控任务** (line 111):
```python
monitor_collection_task.apply_async(args=[collection_id], countdown=10)
```

3. **新增监控任务** (lines 139-238):
```python
@celery_app.task(bind=True)
def monitor_collection_task(self, collection_id: str):
    # 检查所有视频状态
    # 更新统计信息
    # 递归调度直到全部完成
```

## Benefits

✅ **非阻塞**: 视频可以并行处理
✅ **可靠**: 避免Celery任务死锁
✅ **可扩展**: 支持大批量采集
✅ **实时更新**: 前端可以轮询查看进度

## Testing

1. 重启Celery worker: `docker restart video-qa-celery`
2. 检查任务注册:
```bash
docker logs video-qa-celery 2>&1 | grep "\[tasks\]"
```

应该看到:
```
[tasks]
  . app.tasks.collection.batch_collection_task
  . app.tasks.collection.monitor_collection_task  ← 新增
  . app.tasks.indexing.index_video_task
  . app.tasks.indexing.index_video_with_client_subtitles_task
```

3. 前端进行批量采集测试

## Status

✅ 已修复
✅ Celery worker 已重启
✅ 任务已注册
🔄 等待用户测试

---

**修复日期**: 2025-10-05
**相关文件**: `backend/app/tasks/collection.py`
