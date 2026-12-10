# ai-trending-digest

每周自动收集 GitHub 上热度较高的 AI 相关项目，生成中文摘要周报并通过邮件发送给 owner。

- 🔭 用 GitHub Search API 按主题/关键词收集 AI 网关、Agent 框架、LLM 工具链、RAG、MCP、AI 工程等方向的项目
- 📈 以「最近 7 天新增 star 数」排序（对比仓库内上周快照计算增量；首次运行按总 star 数排序）
- 📧 生成中文 Markdown / HTML 周报，通过 SMTP 发送邮件
- ⏰ GitHub Actions 每周一北京时间 09:00 自动运行，支持手动触发
- 🧩 纯 Python 标准库实现，无第三方依赖

> 仓库地址：<https://github.com/ShuaiLLi/ai-trending-digest>

---

## 工作原理

目标：**发现新兴起的 AI 项目**——包括刚开源、star 起飞的新面孔，而不只是总 star 排行榜上的常客。

1. **宽撒网**：通过 GitHub Search API 执行 50+ 条 query：
   - 22 个 AI 主题（覆盖单复数/同义变体，如 `ai-agent` 与 `ai-agents` 是不同 topic）
   - 8 组关键词（搜仓库名/描述，如 "agent framework"、"ai gateway"）
   - **按创建时间的低门槛窗口查询**（近 7 天 `stars:>5`、近 30 天 `stars:>20`、近 90 天 `stars:>100`）
     —— 专门抓“昨天才开源”的新项目；新项目往往还没打 topic，所以同时用名字/描述关键词搜
2. **趋势热词发现（发现层）**：拉取 Google Trends 官方 RSS 每日热搜（US/GB/IN/JP），
   筛出 AI 相关热词（词本身或关联新闻命中 AI 关键词），转成 GitHub 搜索 query。
   静态词表覆盖不到的新概念可能先在搜索趋势上冒头；热词命中的项目在榜单中标 🔥。
   - 热词只作发现输入，不作评分信号（搜索量≠项目质量）
   - 全链路优雅降级：拉取失败只打警告，不影响主流程
   - CI（海外节点）可直连；本地大陆网络需代理（urllib 自动读系统代理或设 `HTTPS_PROXY`）
   - **外部热词**：可设 repo variable `EXTRA_KEYWORDS`（逗号分隔）手动注入任意渠道的新词
     （如抖音热榜/微博热搜上看到的），与谷歌趋势热词走同一管道
3. **回访旧池**：上周快照中的项目（按 star 取前 500）逐个 `GET /repos` 刷新，
   即使某项目本周跌出搜索结果，它的增量数据也不会丢失。
4. **AI 相关性过滤**：topic 命中 AI 集合，或名字/描述含 AI 关键词；滤掉 `topic:ai`
   混进来的非 AI 项目（UI 组件库、面试指南等）。
5. **计算增量**：上周也在池中的项目得到精确 7 天 star 增量；新面孔无基线，
   用「动量 = 总 star ÷ 开源至今天数」排序。
6. **生成周报**（三个板块，见下）并发送邮件；未配置 SMTP 时只写文件。
7. **保存快照**：把本周数据（含 `created_at`）写入 `data/snapshots/snapshot-YYYY-MM-DD.json`
   并由工作流提交回 `main`，供下次对比。

### 周报板块

| 板块 | 收录条件 | 排序 | 回答的问题 |
| --- | --- | --- | --- |
| 🚀 七日增速榜 | 上周就在池中 | 精确 7 天 star 增量 | 谁在真金白银地涨 |
| 🌟 新上榜黑马 | 上周不在池中，star ≥ 300 | 动量（star/天） | 哪些项目突然崛起了 |
| 🐣 新开源项目 | 创建 ≤ 7 天 | 总 star（≈周增量） | 这周刚开源的新东西 |

---

## 目录结构

```
ai-trending-digest/
├── .github/workflows/weekly-digest.yml   # GitHub Actions 工作流
├── ai_trending_digest/                   # Python 包
│   ├── __main__.py                       # python -m ai_trending_digest 入口
│   ├── main.py                           # 主流程编排
│   ├── config.py                         # 主题/关键词/阈值/环境变量配置
│   ├── collector.py                      # GitHub Search API 收集
│   ├── snapshot.py                       # 快照保存/加载与增量计算
│   ├── reporter.py                       # Markdown/HTML 周报生成
│   └── mailer.py                         # SMTP 邮件发送
├── data/snapshots/                       # 每周 star 快照（提交入库）
├── output/                               # 运行产物（周报，不提交，已 gitignore）
├── requirements.txt                      # 依赖声明（当前为空依赖）
└── README.md
```

---

## 配置 Secrets

GitHub API token 使用 Actions 自动提供的 `GITHUB_TOKEN`，**无需手动设置**。若想提高 API 配额，可额外设置 `GH_TOKEN`（个人访问令牌 PAT）。

邮件发送相关配置全部通过 repo secrets 注入，**不要把真实邮箱或密码写进代码**。本仓库使用 Gmail SMTP 发件，收件人为 `你的收件邮箱`（已设置为 `TO_EMAIL`）。

### Gmail 应用专用密码（App Password）

`SMTP_PASS` 需要使用 Gmail **应用专用密码**，而不是 Gmail 登录密码：

1. 先在 Google 账号开启**两步验证**（2-Step Verification）。
2. 进入应用专用密码入口：<https://myaccount.google.com/apppasswords>
3. 生成一个应用专用密码（16 位），复制备用。

### 需要设置的 Secrets

| Secret 名 | 说明 | 示例值 |
| --- | --- | --- |
| `SMTP_HOST` | SMTP 服务器地址 | `smtp.gmail.com` |
| `SMTP_PORT` | SMTP 端口（465=SSL，587=STARTTLS） | `465` |
| `SMTP_USER` | 发件邮箱（你的 Gmail 地址） | `youremail@gmail.com` |
| `SMTP_PASS` | Gmail 应用专用密码 | `abcd efgh ijkl mnop` |
| `TO_EMAIL` | 收件邮箱（已设置） | `你的收件邮箱` |
| `GH_TOKEN`（可选） | 个人访问令牌，提高 GitHub API 配额 | `ghp_xxxxxxxxxxxx` |

### 设置命令示例

```bash
# SMTP 配置（Gmail）
gh secret set SMTP_HOST -R ShuaiLLi/ai-trending-digest -b "smtp.gmail.com"
gh secret set SMTP_PORT -R ShuaiLLi/ai-trending-digest -b "465"
gh secret set SMTP_USER -R ShuaiLLi/ai-trending-digest -b "youremail@gmail.com"
gh secret set SMTP_PASS -R ShuaiLLi/ai-trending-digest -b "你的16位应用专用密码"

# 收件人（已设置，如需更新可重新执行）
gh secret set TO_EMAIL   -R ShuaiLLi/ai-trending-digest -b "你的收件邮箱"

# 可选：提高 GitHub API 配额（需要 repo / public_repo 读权限的 PAT）
gh secret set GH_TOKEN   -R ShuaiLLi/ai-trending-digest -b "ghp_你的个人访问令牌"
```

> 提示：`gh secret set` 也可以不带 `-b`，改为交互式安全输入（推荐用于密码），例如：
> ```bash
> gh secret set SMTP_PASS -R ShuaiLLi/ai-trending-digest
> ```

查看已设置的 secrets（仅显示名称，不显示值）：

```bash
gh secret list -R ShuaiLLi/ai-trending-digest
```

---

## 如何触发

### 方式一：手动触发（workflow_dispatch）

在 Actions 页面或用命令行手动运行一次：

```bash
# 命令行触发
gh workflow run weekly-digest.yml -R ShuaiLLi/ai-trending-digest

# 查看运行状态
gh run list -R ShuaiLLi/ai-trending-digest --workflow=weekly-digest.yml --limit 3

# 查看某次运行日志
gh run watch -R ShuaiLLi/ai-trending-digest  # 跟踪最新一次
```

也可在网页打开 <https://github.com/ShuaiLLi/ai-trending-digest/actions/workflows/weekly-digest.yml> ，选择「AI Trending Weekly Digest」→「Run workflow」手动触发。

### 方式二：定时自动运行

工作流配置了 cron `0 1 * * 1`（UTC 每周一 01:00），对应**北京时间每周一 09:00**自动运行。

---

## 本地运行

```bash
# 1. 进入仓库
cd ai-trending-digest

# 2. 提供 GitHub token（提高搜索配额，建议提供）
export GITHUB_TOKEN="$(gh auth token)"   # 或 export GH_TOKEN=ghp_xxx

# 3. 运行（未设置 SMTP_* 时不发送邮件，只打印并写文件到 output/）
python -m ai_trending_digest

# 如需在本地测试邮件发送，可设置 SMTP 环境变量：
# export SMTP_HOST=smtp.gmail.com SMTP_PORT=465 \
#        SMTP_USER=youremail@gmail.com SMTP_PASS=应用专用密码 \
#        TO_EMAIL=你的收件邮箱
# python -m ai_trending_digest
```

可调参数（环境变量，均有默认值）：

| 环境变量 | 默认值 | 说明 |
| --- | --- | --- |
| `TOP_MAIN` | `25` | 增速榜条数 |
| `TOP_NEW_FACES` | `15` | 新上榜黑马条数 |
| `TOP_NEW_REPOS` | `15` | 新开源项目条数 |
| `NEW_FACE_MIN_STARS` | `300` | 新上榜黑板的最低总 star |
| `NEW_REPO_DAYS` | `7` | “新开源”板块的创建窗口（天） |
| `WEEK_DAYS` | `7` | 增量对比窗口（天） |
| `REFETCH_MAX` | `500` | 每周回访旧池项目数上限 |
| `REFETCH_MIN_STARS` | `150` | 低于此 star 的旧池项目不回访 |
| `SNAPSHOT_MAX_REPOS` | `2000` | 快照最多保留项目数 |
| `TRENDS_ENABLED` | `1` | 是否启用谷歌趋势热词发现层 |
| `TRENDS_GEOS` | `US,GB,IN,JP` | 谷歌趋势地区（不支持 CN，400） |
| `TRENDS_MAX_QUERIES` | `10` | 最多取多少个热词转成搜索 query |
| `EXTRA_KEYWORDS` | `（空）` | 外部热词，逗号分隔（也可设为 repo variable） |
| `SEARCH_PER_PAGE` | `100` | 每条搜索 query 单页返回数 |
| `MIN_STARS` | `100` | 主查询候选池最小 star 阈值 |
| `OUTPUT_DIR` | `./output` | 周报输出目录 |
| `SNAPSHOT_DIR` | `./data/snapshots` | 快照目录 |
| `REPORT_SUBJECT` | `AI 热门项目周报 - 日期` | 邮件主题 |

---

## 注意事项

- **API 限流**：Search API 鉴权后限制 30 次/分钟（脚本按 2.2s/次 节流，全程约 54 次搜索）+ 回访旧池约 500 次 `GET /repos`（Core API 5000 次/小时配额内）。全程约 5-7 分钟。若想更从容可设置 `GH_TOKEN`（PAT）。
- **首次运行**：无上周快照时增速榜为空，项目会出现在「新上榜黑马」与「新开源」板块；本次运行保存快照后，下周起即可计算精确 7 天增量。
- **快照提交**：工作流运行结束后会把当周快照提交回 `main` 分支（使用 `github-actions[bot]` 身份，依赖 `contents: write` 权限）。若你设置了分支保护规则阻止直接推送，请改为允许 bot 推送或调整为 PR 流程。
- **已知局限**：新面孔没有上周基线，增量无法精确计算，只能用动量（总star/天数）近似排序；它在池中待满一周后即转为精确增量。
- **邮件发送**：仅当 `SMTP_HOST/SMTP_PORT/SMTP_USER/SMTP_PASS/TO_EMAIL` 全部配置时才发送，否则自动跳过。Gmail 建议使用端口 `465`（SSL）。
