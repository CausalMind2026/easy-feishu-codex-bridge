<h1 align="center">Easy Feishu Codex Bridge</h1>

<p align="center"><strong>Message your Agent Team Lead from Lark/Feishu.</strong></p>

<p align="center">
  <a href="#快速开始">快速开始</a> ·
  <a href="#接入-agent-team">接入 Agent Team</a> ·
  <a href="#linux-部署">Linux 部署</a> ·
  <a href="README.en.md">English</a>
</p>

<p align="center">
  <img src="docs/assets/team-lead-cover.jpg" alt="在飞书发一条带截图的消息，服务器上的 Team Lead Agent 和队友接手处理" width="960">
</p>

在飞书里发任务、截图和文档，由服务器上的 Codex CLI 执行。在原话题中补充材料或继续提问，另发一条普通消息就能开始新任务。

## 在飞书里排查一次启动故障

1. **发任务。** 把启动日志发到群里，引用附件并 `@Team Lead`，发「找出第一条报错，告诉我从哪儿查起。」
2. **接着做。** 在机器人回复的话题中问「能补一个复现这个问题的回归测试吗？」
3. **切换任务。** 在话题外发起新任务。要继续旧任务，回到旧话题发消息。

私聊直接发消息。群聊首次需要 @ 机器人。在已经绑定的话题中，同一位白名单发送者可以免 @ 续聊，前提是飞书向应用投递了该消息。

## 快速开始

准备一台使用 systemd 的 Linux 服务器、Python 3.10+、`lark-cli`、`codex` 和你自己的飞书机器人应用。

```bash
git clone https://github.com/CausalMind2026/easy-feishu-codex-bridge.git
cd easy-feishu-codex-bridge
```

1. 配置[飞书消息事件](#私聊和群聊)并发布机器人应用。使用群聊时，把机器人加入目标群。
2. 按 [Linux 部署](#linux-部署) 安装服务，用服务账号登录飞书和 Codex。填写 `ALLOWED_SENDER_IDS` 后启动服务。
3. 私聊机器人发送 `ping`。收到 `pong` 后，发送一条任务或一张截图。

[环境变量](#配置) · [本地测试](#本地测试)

## 接入 Agent Team

把 `CODEX_WORKDIR` 指向 Team Lead 使用的工作区。Easy Feishu Codex Bridge 负责把飞书消息和附件交给 Codex，并将结果回复到原消息。角色、工具和任务分工由服务器端的 Agent Team 配置决定。也可以直接用它和单个 Codex CLI 会话聊天。

## 消息如何到达 Codex

```text
飞书私聊 / 群聊 @机器人
        ↓
lark-cli 接收 im.message.receive_v1
        ↓
worker.py 下载附件并调用 codex exec / resume
        ↓
lark-cli 回复原消息
```

收到有效消息后，worker 会先给原消息添加 `Typing` 表情。

## 功能说明

### 私聊和群聊

worker 默认接受：

- `p2p` 私聊消息。
- `group` 群聊中明确 @ 机器人的消息，以及已绑定话题中同一发送者的后续消息。
- `ALLOWED_SENDER_IDS` 白名单中的发送者。
- 文字、富文本，以及可下载的图片、文件、音频和视频资源。

机器人自己的消息会被忽略，避免回复循环。消息使用飞书 `message_id` 去重，不依赖可能重复变化的 `event_id`。

群聊和私聊的结果、错误提示和审批通知默认在话题中回复。用 `lark-cli im +messages-reply --help` 检查是否支持 `--reply-in-thread`。

群聊事件需要在飞书开放平台完成以下配置：

1. 开通 `im:message.group_at_msg:readonly`。
2. 订阅 `im.message.receive_v1`。
3. 发布应用版本并把机器人加入目标群。

仅开通 @ 消息权限时，每次群聊提问都需 @。免 @ 续聊需要应用具备相应的群消息读取权限（如 `im:message.group_msg`）、重新发布且收到包含 `thread_id` 的事件。请用 `ALLOWED_GROUP_IDS` 限制群范围。机器人不会主动抓取话题历史。

### 图片和文件

对于图片、文件、音频、视频和包含资源的富文本，worker 会从事件内容提取资源 key，通过 `lark-cli im +messages-resources-download --as bot` 下载到：

```text
$CODEX_WORKDIR/lark-im-resources/<message_id>/
```

- 单文件上限 20 MiB。PNG、JPEG 和 WebP 通过 `--image` 传入，单轮直接附图上限为 32 张、合计 32 MiB。额外图片保留文件路径。同一话题可分次上传，续聊时会列出之前仍保留的附件。
- 自动摘取 UTF-8 和带 BOM 的 UTF-16 文本、文字型 PDF 和 Office 文档的正文。每份最多 16,000 字符，每轮合计最多 64,000 字符。长文本保留首尾。扫描件不做 OCR。音视频保留为普通文件。
- 每条请求正文中前四个不同的飞书文档链接（docx、wiki、docs）通过 `lark-cli docs +fetch --as bot` 读取，每份最多提供 16,000 字符。引用、附件和文档仅供参考。
- 默认清理超过 7 天的附件。修改保留期请设置 `RESOURCE_RETENTION_DAYS`。

### 话题、引用和新任务

默认按聊天、发送者及飞书话题隔离 Codex 会话。机器人在话题中回复后，原发送者可以继续在该话题里提问。话题之外的普通消息独立建会话。引用自己的文字、图文或附件，或机器人给自己的回复，只带入该消息可读取的材料。群聊新任务仍需 @。

在话题里使用 `新任务：` 可以重新开始。每个聊天和发送者最多保留最近 512 条消息映射与 512 条话题映射，重启后可续接。设置 `SESSION_MODE=legacy` 可恢复按聊天和时间窗口续接、引用回到旧会话以及群里每次 @ 的旧行为。设置 `SESSION_WINDOW_SECONDS=0` 关闭续接。

### 沙箱外命令审批通知

worker 使用 `workspace-write` 沙箱和 `--approve-for-me` 自动审查。Codex 的 managed hooks 会关联两类事件：

1. `PermissionRequest`：仅登记确实需要审批的 Bash 命令。
2. `PostToolUse`：同一条命令获准并执行后，向原飞书消息发送审计回复。

通知包含时间、脱敏后的命令和审批理由。被拒绝的请求与普通沙箱内命令不会发送“已批准”通知。token、password、API key、Bearer 等常见密钥形态会被遮盖；临时关联文件只使用命令指纹，不保存命令正文。

为了避免把“申请审批”误报成“已经批准”，通知在命令执行完成后发送，因此长命令的通知会相应延迟。

### 执行与回复限制

- 单次 Codex 执行默认最多 7200 秒（2 小时）。
- 单条飞书回复默认最多 10000 个字符，超过部分会被截断。
- `ping` 或 `/ping` 不调用 Codex，直接回复 `pong`。
- 默认模式下遇到已失效的 Codex 会话，机器人会提示补充背景并重新发起任务。
- `Typing` 表情只在任务处理期间存在；回复成功、失败或超时后都会尝试移除。移除失败只记录日志，不影响最终回复。

### 服务器工作范围

随仓库提供的 systemd 配置默认使用以下工作目录，可通过 `CODEX_WORKDIR` 调整。

```text
/var/lib/codex-server-agent/workspace
```

Codex 在服务器上以专用账号 `codex-server-agent` 运行。从源码直接运行 `worker.py` 时，默认工作目录是源码旁的 `workspace/`。

## 当前限制

- worker 是单进程、同步执行；一个任务运行时，后续消息需要等待。
- 没有独立任务队列、优先级、进度查询或取消功能。
- 没有语音自动转写流水线、卡片交互或主动群历史消息读取。
- 飞书文档预读使用服务机器人的权限。访问失败时请检查链接和文档分享范围。
- 如果文档单独授权给 bot，bot 可能拥有该资源的有限权限；这不等于拥有用户个人云盘权限。

## 配置

systemd 从服务器的 `/etc/codex-server-agent.env` 读取本机配置。将本应用中获准使用机器人的飞书用户 open_id 填入 `ALLOWED_SENDER_IDS`，多个值用逗号分隔。白名单缺失或为空时，服务会在连接飞书前退出，状态码为 78。修正后用 `sudo systemctl restart codex-server-agent` 启动。服务使用 `UMask=0077`，新建的文件和目录默认仅运行账号可访问。

| 环境变量 | 默认值 | 说明 |
|---|---:|---|
| `CODEX_TIMEOUT_SECONDS` | `7200` | 单次 Codex 执行超时，单位秒 |
| `MAX_REPLY_CHARS` | `10000` | 单条飞书回复最大字符数 |
| `SESSION_MODE` | `topic` | 按话题续接，设为 `legacy` 恢复旧版续聊 |
| `SESSION_WINDOW_SECONDS` | `3600` | 旧模式的空闲窗口，设为 0 可关闭所有续接 |
| `ALLOWED_GROUP_IDS` | 空 | 可选的群 ID 白名单，多个 ID 用逗号分隔 |
| `ALLOWED_CHAT_TYPES` | `p2p,group` | 允许处理的聊天类型 |
| `ALLOWED_SENDER_IDS` | 空 | 必填，只有名单内的发送者可以派工 |
| `BOT_OPEN_ID` | 自动探测 | 用于验证群聊 mention 是否指向当前机器人 |
| `RESOURCE_DOWNLOAD_TIMEOUT_SECONDS` | `600` | 单个附件下载超时，单位秒 |
| `RESOURCE_RETENTION_DAYS` | `7` | 附件保留天数；设为 `0` 可关闭自动清理 |
| `SESSION_STATE_PATH` | 工作目录内状态文件 | Codex session 映射持久化路径 |
| `APPROVAL_AUDIT_DIR` | `/tmp/codex-server-agent-approval-audit` | 审批事件关联指纹目录 |
| `APPROVAL_AUDIT_RETENTION_SECONDS` | `3600` | 清理未完成审批关联指纹的时间 |

## 文件

- `worker.py`：事件过滤、附件下载、session 管理、Codex 执行和飞书回复。
- `codex-server-agent.service` 告诉 systemd 使用哪个账号、在哪个目录启动 `worker.py`，并配置进程退出后的自动重启。
- `requirements.toml`：安装到 `/etc/codex/requirements.toml` 的 managed hook 配置。
- `test_worker.py`：不访问飞书和 Codex 的本地单元测试。

## Linux 部署

以下命令从仓库根目录执行。程序安装到 `/opt/codex-server-agent`，服务账号的主目录是 `/var/lib/codex-server-agent`。升级旧实例时，先把原有白名单填入环境文件。要续用旧任务，请在环境文件中设置原 `CODEX_WORKDIR`，并确保运行账号能访问该目录和原 Codex 会话。沿用原账号时可通过 systemd 的 `User=` 覆盖项指定它。

文档解析使用独立 Python 环境。Debian / Ubuntu 可安装 `python3-venv`、`antiword` 和 `catdoc`，后两项用于旧版 DOC 和 PPT。

```bash
id codex-server-agent >/dev/null 2>&1 || sudo useradd --system --user-group \
  --create-home --home-dir /var/lib/codex-server-agent --shell /usr/sbin/nologin codex-server-agent
sudo install -d -o root -g root -m 0755 /opt/codex-server-agent
sudo install -o root -g root -m 0755 worker.py document_text.py /opt/codex-server-agent/
sudo python3 -m venv /opt/codex-server-agent/.venv
sudo /opt/codex-server-agent/.venv/bin/python -m pip install -r requirements-documents.txt
sudo install -o root -g root -m 0644 codex-server-agent.service /etc/systemd/system/codex-server-agent.service
sudo test -e /etc/codex-server-agent.env || sudo install -o root -g root -m 0600 .env.example /etc/codex-server-agent.env
sudoedit /etc/codex-server-agent.env
```

以运行账号配置 `lark-cli` 和 `codex` 的登录身份，并确保 systemd 的可执行文件搜索路径中有这两个命令。随仓库提供的 `requirements.toml` 用于 Codex 的系统级审批审计 hook。服务器已有 `/etc/codex/requirements.toml` 时，将本项目所需的条目合入现有策略。首次安装后可用以下命令验证并启动服务。

```bash
sudo install -d -m 0755 /etc/codex
sudo test -e /etc/codex/requirements.toml || sudo install -o root -g root -m 0644 requirements.toml /etc/codex/requirements.toml
sudo -u codex-server-agent -H lark-cli auth status --json --verify
sudo -u codex-server-agent -H codex login status
sudo systemctl daemon-reload
sudo systemctl enable codex-server-agent.service
sudo systemctl restart codex-server-agent.service
systemctl status codex-server-agent.service
journalctl -u codex-server-agent.service --no-pager -n 100
```

部署后验证私聊、群聊 @ 和同话题追问，再在话题外引用旧消息，核对是否开启独立会话。若免 @ 消息未送达，请检查飞书权限。

## 本地测试

```bash
python3 -m unittest -v test_worker test_documents
```

单元测试使用本地样本，无需登录飞书或 Codex。

## 身份与安全

检查飞书身份：

```bash
lark-cli auth status --json --verify
```

- `bot` 身份用于接收事件、添加表情、下载消息资源和回复。
- 预读文档时使用 `--as bot`。机器人无权读取时不会自动借用个人身份。
- 不要把飞书 App Secret、访问令牌、Codex 凭证或其他密钥写入仓库。
- 必须保持严格的 `ALLOWED_SENDER_IDS` 白名单。
- worker 使用 `codex exec --approve-for-me`，默认在 `workspace-write` 沙箱内运行；沙箱外命令仍由 Codex 自动审查。
- `/etc/codex/requirements.toml` 设置 `allow_managed_hooks_only = true`，只运行本仓库声明的审批审计 hook，避免自动信任 workspace 或插件中的其他 hook。

## 许可证

[MIT](LICENSE)
