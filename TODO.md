# Image2Poetry 项目待完成任务

## 当前状态
数据扩充完成，11365 首诗词（中文 9367 首 + 英文 1998 首）已入库。
嵌入模型使用 SentenceTransformer (gte-large-zh)，Qwen3-VL-2B 在 MPS 上 segfault，暂不可用。
项目已初始化 git 仓库，依赖使用 `uv` + `requirements.txt` 管理。

## 待完成任务

### 1. 验证搜索效果
- [ ] 使用 SentenceTransformer 重建索引后，验证语义搜索准确性
- [ ] 测试中英文混合搜索

### 2. Qwen3-VL 多模态（待解决 MPS segfault）
- [ ] 排查 Qwen3-VL-Embedding-2B 在 MPS 上的 segfault 问题
- [ ] 或迁移到 CUDA 服务器运行多模态搜索

## 已完成

### 项目工程化（2026-03-24）
- [x] 创建 `requirements.txt` 固定所有依赖版本
- [x] 使用 `uv` 重建虚拟环境（替代 pip）
- [x] 初始化 git 仓库，首次提交（80 files, 14984 insertions）
- [x] 更新 `.gitignore`：排除 `.qoder/`、`data/`、`chinese-poetry/`、`.pids/`
- [x] 修复 `routes.py` 重复路由定义（删除 L253-336 重复代码）
- [x] 发现 Qwen3-VL-2B 在 MPS 上加载时 segfault，回退使用 SentenceTransformer

### 推理加速优化（2026-03-22）
- [x] `max_length` 从 8192 降至 512（古诗短文本，减少 16 倍 padding 计算）
- [x] 启用 `attn_implementation="sdpa"`（Scaled Dot-Product Attention 加速）
- [x] `batch_size` 从 16 增至 64
- [x] 移除 `torch.compile`（MPS 上编译开销过大，不适用）
- [x] 同步更新 `model_service.py` 在线推理参数

### 升级嵌入模型至 Qwen3-VL（2026-03-21）
- [x] 下载 Qwen3-VL-Embedding-2B 和 Qwen3-VL-Reranker-2B（HF 镜像）
- [x] 编写 `scripts/rebuild_faiss_qwen3vl.py` 重建脚本
- [x] 重写 `model_service.py`：Qwen3VLEmbedder / Qwen3VLReranker 使用官方脚本封装
- [x] 更新 `SEARCH_INSTRUCTION` 适配新模型
- [x] 修复 transformers 5.x 兼容性（monkey-patch `check_model_inputs`）
- [x] 修复 faiss/transformers 加载冲突（延迟 import faiss）
- [x] 修复 float32 segfault（改用 float16）

### 关键字搜索 & 维度浏览（2026-03-21）
- [x] jieba 分词构建 FTS5 倒排索引
- [x] 后端 API：关键字搜索 + 作者/朝代维度浏览
- [x] 前端 UI：搜索模式切换 + 筛选面板 + 分页

### ~~验证搜索功能~~ ✅ 已完成（2026-03-20）
- [x] 创建缺失的 `backend/app/models/` 模块（poem.py ORM + schemas.py Pydantic）
- [x] 安装 sentence-transformers 依赖
- [x] 重建 FAISS 索引（11365 首全部入库，索引 ~44MB）
- [x] 修复 SEARCH_INSTRUCTION 英文指令导致中文查询偏向英文结果的问题
- [x] 重启后端，验证健康检查和文本搜索功能正常

### 数据扩充（2026-03-20）
- [x] 克隆 chinese-poetry 仓库，采集唐诗 3000、宋诗 3000、宋词 3000、诗经 305、楚辞 65（共 9370 首）
- [x] 从 PoetryDB 采集英文诗歌 2000 首（Shakespeare、Dickinson、Keats 等 129 位诗人）
- [x] pipeline 清洗去重后共 11365 首入库（SQLite）
- [x] 修复 FAISSVectorStore `close()` 脏标记问题（避免热重载覆盖索引）
- [x] 新增 `scripts/rebuild_faiss.py`（批量 MPS 加速重建向量索引）

### 核心修复（2026-03-19）
- [x] 修复 `config.py` 路径配置（base_dir 改为项目根目录，所有路径绝对路径）
- [x] 在 `model_service.py` 新增 `SentenceTransformerEmbedder`（gte-large-zh，MPS 优先）
- [x] 修复 `encode_text` 阻塞问题（改用 `run_in_executor` 避免卡死事件循环）
- [x] 修复 `import_with_st.py`：真正使用语义向量，导入前清空旧索引
- [x] 修复 `main.py`：Qwen3-VL → sentence-transformers → mock 加载链
- [x] 配置 `TOKENIZERS_PARALLELISM=false` 避免沙箱环境 deadlock
- [x] 启动前端 Next.js 开发服务器（http://localhost:3000）

## 快速验证命令

```bash
# 重启所有服务
bash scripts/start.sh

# 检查后端健康
curl http://localhost:8000/api/health

# 测试搜索
curl -s 'http://localhost:8000/api/search/text' \
  -H 'Content-Type: application/json' \
  -d '{"text": "月亮", "top_k": 5}'

# 重建 FAISS 索引（SentenceTransformer，当前可用）
python scripts/rebuild_faiss.py

# 重建 FAISS 索引（Qwen3-VL，需 CUDA 或修复 MPS 问题）
# python scripts/rebuild_faiss_qwen3vl.py
```

## 数据统计
| 来源 | 数量 |
|------|------|
| 唐诗（全唐诗）| 3000 |
| 宋诗 | 3000 |
| 宋词 | 3000 |
| 诗经 | 305 |
| 楚辞 | 65 |
| 英文诗（PoetryDB）| 1998 |
| **合计** | **11365** |
