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

1. **收集**：通过 GitHub Search API 执行多条 query（按 `topic` 与关键词，叠加 `stars:>` 与 `created:>` 过滤），汇总去重得到候选项目池。
2. **计算增量**：读取仓库内 `data/snapshots/` 目录下的上一次快照 JSON，计算每个项目相对上周的 `star` 增量。首次运行无快照时，按总 star 数排序。
3. **生成周报**：取增量（或总 star）最高的前 N 个项目，生成中文 Markdown 与 HTML 周报，写入 `output/`。
4. **发送邮件**：若配置了 SMTP 环境变量，则用 `smtplib` 发送 HTML 邮件；未配置时只打印到标准输出并写文件，不发送。
5. **保存快照**：把本周各项目 star 数写入 `data/snapshots/snapshot-YYYY-MM-DD.json`，由工作流提交回 `main`，供下次运行对比。

周报每个项目包含：名称、链接、7 天 star 增量、总 star、一句话描述、主要语言。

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

邮件发送相关配置全部通过 repo secrets 注入，**不要把真实邮箱或密码写进代码**。本仓库使用 Gmail SMTP 发件，收件人为 `RECIPIENT_EMAIL_PLACEHOLDER`（已设置为 `TO_EMAIL`）。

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
| `TO_EMAIL` | 收件邮箱（已设置） | `RECIPIENT_EMAIL_PLACEHOLDER` |
| `GH_TOKEN`（可选） | 个人访问令牌，提高 GitHub API 配额 | `ghp_xxxxxxxxxxxx` |

### 设置命令示例

```bash
# SMTP 配置（Gmail）
gh secret set SMTP_HOST -R ShuaiLLi/ai-trending-digest -b "smtp.gmail.com"
gh secret set SMTP_PORT -R ShuaiLLi/ai-trending-digest -b "465"
gh secret set SMTP_USER -R ShuaiLLi/ai-trending-digest -b "youremail@gmail.com"
gh secret set SMTP_PASS -R ShuaiLLi/ai-trending-digest -b "你的16位应用专用密码"

# 收件人（已设置，如需更新可重新执行）
gh secret set TO_EMAIL   -R ShuaiLLi/ai-trending-digest -b "RECIPIENT_EMAIL_PLACEHOLDER"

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
#        TO_EMAIL=RECIPIENT_EMAIL_PLACEHOLDER
# python -m ai_trending_digest
```

可调参数（环境变量，均有默认值）：

| 环境变量 | 默认值 | 说明 |
| --- | --- | --- |
| `TOP_N` | `30` | 周报展示项目数 |
| `SEARCH_PER_PAGE` | `40` | 每条搜索 query 单页返回数 |
| `MIN_STARS` | `100` | 候选池最小 star 阈值 |
| `RECENT_CREATED_DAYS` | `30` | 「近期新建」回看天数 |
| `OUTPUT_DIR` | `./output` | 周报输出目录 |
| `SNAPSHOT_DIR` | `./data/snapshots` | 快照目录 |
| `REPORT_SUBJECT` | `AI 热门项目周报 - 日期` | 邮件主题 |

---

## 注意事项

- **API 限流**：GitHub Search API 鉴权后限制为 30 次/分钟。脚本在每次请求间留有间隔并对 403/429 做指数退避重试。若候选 query 较多且配额紧张，可设置 `GH_TOKEN`（PAT）以使用更高配额。
- **首次运行**：无上周快照时按总 star 数排序，周报中「7 天 star 增量」列显示「—（首次运行）」；本次会保存快照，下次运行即可计算真实增量。
- **快照提交**：工作流运行结束后会把当周快照提交回 `main` 分支（使用 `github-actions[bot]` 身份，依赖 `contents: write` 权限）。若你设置了分支保护规则阻止直接推送，请改为允许 bot 推送或调整为 PR 流程。
- **邮件发送**：仅当 `SMTP_HOST/SMTP_PORT/SMTP_USER/SMTP_PASS/TO_EMAIL` 全部配置时才发送，否则自动跳过。Gmail 建议使用端口 `465`（SSL）。
