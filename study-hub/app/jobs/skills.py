"""技能词表: JD 趋势分析用。
每个技能类目 -> (关键词列表, 关联的学习模块号)。
模块号对应 agent-learning/02-notes/ 讲义编号, 用来回答
「市场要这个 -> 哪篇讲义教我 -> 我学到哪了」。
"""

SKILLS = {
    "Agent/智能体": (
        ["agent", "智能体", "agentic", "tool call", "function call", "工具调用",
         "react", "规划能力", "自主决策"],
        [1, 4, 5],
),
    "LangChain/LangGraph": (
        ["langchain", "langgraph", "llamaindex", "semantic kernel"],
        [9, 10, 11, 12],
),
    "RAG/检索": (
        ["rag", "检索增强", "向量数据库", "embedding", "向量检索", "milvus",
         "chroma", "faiss", "pgvector", "rerank", "召回", "bm25", "知识库"],
        [14, 15, 16],
),
    "MCP": (
        ["mcp", "model context protocol"],
        [6],
),
    "多Agent/编排": (
        ["multi-agent", "multiagent", "multi agent", "多智能体", "多agent",
         "autogen", "crewai", "swarm", "编排", "orchestrat", "supervisor"],
        [18],
),
    "Prompt/上下文工程": (
        ["prompt", "提示词", "上下文工程", "context engineering", "cot",
         "思维链", "few-shot", "system prompt"],
        [7, 13, 17],
),
    "评估/幻觉治理": (
        ["eval", "评估", "ragas", "幻觉", "benchmark", "评测", "aithfulness",
         "准确率", "召回率", "效果验证"],
        [19],
),
    "Python": (
        ["python"],
        [21],
),
    "FastAPI/后端工程": (
        ["fastapi", "flask", "django", "微服务", "spring", "高并发", "分布式",
         "restful", "grpc", "异步"],
        [22, 23],
),
    "LLM原理/微调": (
        ["大模型", "llm", "gpt", "transformer", "微调", "fine-tun", "sft",
         "lora", "rlhf", "预训练", "推理优化", "vllm", "量化", "蒸馏"],
        [2, 3],
),
    "工作流平台": (
        ["dify", "coze", "扣子", "n8n", "flowise", "workflow", "工作流",
         "低代码", "fastgpt"],
        [],
),
    "多模态": (
        ["多模态", "multimodal", "视觉", "语音", "asr", "tts", "ocr",
         "文生图", "视频理解"],
        [3],
),
    "部署/算力": (
        ["docker", "k8s", "kubernetes", "redis", "kafka", "gpu", "cuda",
         "onnx", "tensorrt", "国产化"],
        [22],
),
    "搜索/推荐": (
        ["搜索引擎", "推荐系统", "召回", "排序", "elasticsearch", "es"],
        [15],
),
    "数据工程": (
        ["数据清洗", "数据标注", "etl", "数据管道", "爬虫", "数据集构建",
         "语料", "spark", "flink"],
        [],
),
    "记忆/Memory": (
        ["memory", "记忆", "会话管理", "长短期记忆", "mem0", "zep"],
        [8, 11],
),
    "安全/合规": (
        ["安全", "合规", "隐私", "越狱", "注入", "护栏", "guardrail", "内容安全"],
        [],
),

    # ---------- 通用研发 (track=backend/frontend/test/devops/data) ----------
    ".NET/C#": (
        [".net", "c#", "csharp", "dotnet", "asp.net", "wpf", "winform",
         "linq", "entity framework", "ef core", "clr"],
        ["g1"],
),
    "Java/Spring": (
        ["java", "spring", "springboot", "spring boot", "springcloud",
         "spring cloud", "mybatis", "jvm", "maven"],
        [],
),
    "Go": (
        ["golang", "go语言", "go开发", "gin框架", "go-zero", "kratos"],
        [],
),
    "C/C++": (
        ["c++", "c/c++", "qt开发", "qt工程师", "嵌入式"],
        [],
),
    "前端框架": (
        ["react", "vue", "angular", "typescript", "javascript", "前端",
         "next.js", "nextjs", "vite", "webpack", "小程序", "node.js", "nodejs"],
        ["g2"],
),
    "移动端": (
        ["android", "安卓", "ios", "flutter", "react native", "rn开发",
         "kotlin", "swift", "鸿蒙", "harmonyos", "移动端", "跨端"],
        ["g2"],
),
    "数据库": (
        ["mysql", "postgresql", "postgres", "sqlserver", "sql server", "oracle",
         "mongodb", "tidb", "clickhouse", "达梦", "数据库", "慢查询", "sql优化"],
        ["g3"],
),
    "缓存/消息队列": (
        ["redis", "kafka", "rabbitmq", "rocketmq", "消息队列", "memcached",
         "缓存", "elasticsearch", "es集群", "pulsar"],
        ["g3"],
),
    "微服务/分布式": (
        ["微服务", "分布式", "microservice", "dubbo", "grpc", "服务治理",
         "注册中心", "负载均衡", "高并发", "高可用", "限流", "熔断"],
        [],
),
    "云原生/DevOps": (
        ["docker", "kubernetes", "k8s", "devops", "ci/cd", "cicd", "jenkins",
         "sre", "运维", "prometheus", "istio", "云原生", "aws", "azure",
         "阿里云", "腾讯云", "华为云"],
        [],
),
    "系统设计/架构": (
        ["架构", "系统设计", "ddd", "领域驱动", "重构", "技术方案",
         "容量规划", "性能优化", "中台"],
        ["g4"],
),
    "测试/质量": (
        ["自动化测试", "单元测试", "测试开发", "qa", "selenium", "pytest",
         "jmeter", "压测", "性能测试", "测试用例"],
        [],
),
    "大数据": (
        ["hadoop", "spark", "flink", "hive", "数据仓库", "数仓", "etl",
         "数据湖", "doris", "离线计算", "实时计算", "数据分析"],
        [],
),
}

# 趋势页分组展示: {组名: [技能桶名...]}
GROUPS = {
    "Agent/AI": ["Agent/智能体", "LangChain/LangGraph", "RAG/检索", "MCP",
                 "多Agent/编排", "Prompt/上下文工程", "评估/幻觉治理",
                 "LLM原理/微调", "记忆/Memory", "多模态", "工作流平台"],
    "通用研发": [".NET/C#", "Java/Spring", "Go", "C/C++", "Python",
                 "前端框架", "移动端", "数据库", "缓存/消息队列",
                 "微服务/分布式", "云原生/DevOps", "系统设计/架构",
                 "测试/质量", "大数据", "部署/算力", "搜索/推荐",
                 "数据工程", "安全/合规"],
}

MODULE_NAMES = {
    1: "Agent 整体认知", 2: "大模型入门", 3: "大模型进阶", 4: "Nano Agent",
    5: "Agent 推理范式", 6: "MCP", 7: "上下文与提示词", 8: "记忆",
    9: "LangChain", 10: "LangGraph", 11: "LangGraph 记忆",
    12: "LangGraph 项目", 13: "上下文工程", 14: "RAG 基础", 15: "RAG 技术栈",
    16: "RAG 进阶", 17: "Skills", 18: "多 Agent", 19: "评估",
    20: "前沿跟进", 21: "Python", 22: "FastAPI", 23: "Spring AI", 24: "面试题库",
    "g1": "C#/.NET 复习", "g2": "React/RN 复习", "g3": "数据库/缓存/MQ",
    "g4": "系统设计",
}
