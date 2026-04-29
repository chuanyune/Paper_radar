# Paper Radar

按需抓取 arXiv 指定研究方向论文，筛选最值得读的候选，生成 Markdown 报告和本地 HTML 可视化页面。

当前 `config.yaml` 默认 profile 配成了机器人操作方向，例如 grasping、dexterous manipulation、bimanual manipulation、mobile manipulation、deformable object manipulation、manipulation benchmark、sim-to-real 和 visuomotor policy。你可以通过修改分类、关键词、排除词和 LLM prompt，把它切到任何其它研究方向。

## 功能

- 按指定日期抓取 arXiv 论文，日期会按 `Asia/Shanghai` 转换成 arXiv UTC 查询窗口。
- 通过 `config.yaml` 指定 arXiv 分类、关键词和排除词。
- 规则模式无需 API key，可离线评分候选论文。
- 可选 LLM 模式，让大模型作为主评审判断论文是否符合当前研究 profile。
- 自动提取 arXiv 摘要里的项目页和开源代码链接。
- 输出 Markdown 日报和 `reports/index.html` 可视化 dashboard。
- 使用 SQLite 保存抓取和运行记录。

## 项目结构

```text
paper-radar/
├── bin/paper-radar              # 免 PYTHONPATH 的启动脚本
├── config.yaml                  # 方向、关键词、排名和 LLM 配置
├── README.md
├── pyproject.toml
├── reports/                     # Markdown 报告和 HTML dashboard
└── src/paper_radar/
    ├── cli.py                   # 命令入口
    ├── arxiv_client.py          # arXiv API 抓取
    ├── ranking.py               # 规则打分
    ├── llm.py                   # 可选 LLM 评审
    ├── report.py                # Markdown 报告
    └── visualize.py             # HTML 可视化
```

## 快速开始

直接使用自带启动脚本：

```bash
cd paper-radar
./bin/paper-radar run \
  --date 2026-04-29 \
  --profile robot-manipulation \
  --config config.yaml
```

不传 `--date` 时默认使用今天：

```bash
./bin/paper-radar run --config config.yaml
```

报告会写入 `reports/<profile>/`，这样同一天跑不同方向不会互相覆盖。

## 生成可视化

先生成一份或多份 Markdown 报告，然后运行：

```bash
./bin/paper-radar visualize --config config.yaml
```

打开生成的页面：

```bash
xdg-open reports/index.html
```

可视化页面会展示报告数量、推荐论文数、代码链接数量、每篇论文的分数、入选理由、项目页、代码链接和摘要。

## 配置研究方向

核心配置在 `config.yaml` 的 `profiles` 下。每个 profile 可以有自己的分类、关键词、排除词、ranking 权重和 LLM 评审 prompt：

```yaml
default_profile: robot-manipulation

profiles:
  robot-manipulation:
    display_name: Robot Manipulation
    categories:
      - cs.RO
    keywords:
      - robot manipulation
      - dexterous manipulation
      - grasping
    exclude_keywords:
      - large language model
      - patient simulator
```

这只是当前默认的机器人操作 profile。切换方向时，主要改三处：

- `categories`: arXiv 分类范围。
- `keywords`: 检索关键词。
- `exclude_keywords`: 排除明显跑偏的主题。
- `ranking_weights`: profile 专属加权和扣分项。
- `llm_judge`: profile 专属大模型评审标准。

如果你觉得结果太少，可以加宽关键词。如果结果太杂，优先加 `exclude_keywords`。

## 规则模式与 LLM 模式

默认是规则模式：

```yaml
llm:
  enabled: false
```

规则模式完全不调用大模型，主要依据标题/摘要里的关键词、arXiv 分类、是否有代码链接、是否命中排除词打分。

打开 LLM 模式：

```bash
export OPENAI_API_KEY=你的_API_KEY
```

```yaml
llm:
  enabled: true
  provider: openai-compatible
  base_url: https://api.openai.com/v1
  model: gpt-4o-mini
  api_key_env: OPENAI_API_KEY
```

LLM 模式下，规则系统先筛出候选池，大模型再按 0-20 分评估论文与当前 profile 的相关性和阅读优先级。评审标准来自 `profiles.<name>.llm_judge`，切换方向不需要改源码。

## 常用命令

抓取指定日期：

```bash
./bin/paper-radar run \
  --date 2026-04-29 \
  --profile robot-manipulation \
  --config config.yaml
```

临时补充关键词：

```bash
./bin/paper-radar run \
  --date 2026-04-29 \
  --keyword "real robot" \
  --keyword "deformable manipulation" \
  --config config.yaml
```

生成 dashboard：

```bash
./bin/paper-radar visualize --config config.yaml
```

## 关于日期范围和成本

当前命令一次只抓一天。一个月范围建议按天运行并合并 dashboard。使用 OpenAI-compatible API 不占本机显存，因为模型在服务端；成本主要是 token、API 限速和运行时间。使用本地模型时，显存由本地模型服务决定，论文数量主要影响请求次数和耗时。