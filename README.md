# 联想产品销售助手

内部使用的产品知识库 + AI问答 + 智能推荐工具。

## 功能

- **知识库管理**：网页抓取、文件上传（PDF/Word/Excel/PPT）、手动录入
- **AI 问答**：基于知识库的 RAG 问答，准确回答产品相关问题
- **选购推荐**：根据客户画像（身份、场景、预算等）AI 推荐合适产品

## 快速启动

### 1. 安装 Docker & Docker Compose

确保已安装 [Docker Desktop](https://www.docker.com/products/docker-desktop)。

### 2. 配置 LLM API

```bash
# 复制环境变量模板
cp .env.example .env

# 编辑 .env 文件，填入你的 API 配置
# LLM_API_URL  - API 地址（OpenAI 兼容格式）
# LLM_API_KEY  - API 密钥
# LLM_MODEL    - 模型名称
```

**支持的 API 服务商**（都兼容 OpenAI 格式）：
- DeepSeek：`https://api.deepseek.com/v1`，模型 `deepseek-chat`
- 通义千问：`https://dashscope.aliyuncs.com/compatible-mode/v1`，模型 `qwen-turbo`
- 智谱 AI：`https://open.bigmodel.cn/api/paas/v4`，模型 `glm-4`
- Kimi：`https://api.moonshot.cn/v1`，模型 `moonshot-v1-8k`
- OpenAI：`https://api.openai.com/v1`，模型 `gpt-4o`

### 3. 一键启动

```bash
docker-compose up --build
```

首次启动会自动下载 embedding 模型（约 400MB），稍等几分钟。

### 4. 打开使用

浏览器访问 **http://localhost:8000**

## 使用说明

### 知识库管理
1. **抓取网页**：粘贴联想官网或京东的产品链接，自动抓取产品信息
2. **上传文件**：拖拽或点击上传 PDF、Word、Excel、PPT 培训文件
3. **手动录入**：直接粘贴文字内容补充到知识库

### AI 问答
切换到「AI 问答」标签页，直接输入问题即可。系统会从知识库检索相关内容，结合 AI 生成准确回答。

### 选购推荐
切换到「选购推荐」标签页：
1. 选择客户的身份、性别、使用场景
2. 设置预算范围
3. 选择续航、屏幕等偏好
4. 点击「获取推荐方案」，AI 会从知识库匹配产品并给出推荐理由

## 技术栈

- **后端**：FastAPI + Python
- **向量数据库**：ChromaDB（嵌入式）
- **Embedding**：sentence-transformers（本地运行）
- **网页抓取**：Playwright + BeautifulSoup
- **前端**：纯 HTML + CSS + JavaScript（无框架依赖）
- **部署**：Docker Compose

## 数据存储

- ChromaDB 数据：`./data/chroma/`
- 上传文件：`./data/uploads/`

数据持久化在本地，迁移服务器时直接复制这两个文件夹即可。

## 常见问题

**Q: 抓取京东产品信息不完整？**
A: 京东部分数据是动态加载的，如价格等可能无法完全抓取。可以在知识库中手动补充关键信息。

**Q: 首次启动很慢？**
A: 正常现象，首次需要下载 embedding 模型（~400MB）和 Playwright 浏览器。

**Q: 如何备份知识库？**
A: 直接备份 `./data/chroma/` 文件夹即可。

**Q: 可以同时支持多个品牌吗？**
A: 可以，当前架构支持任何品牌的产品数据，只需抓取对应网站的链接即可。
