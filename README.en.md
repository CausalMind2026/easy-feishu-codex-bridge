<h1 align="center">Easy Feishu Codex Bridge</h1>

<p align="center"><strong>Message your Agent Team Lead from Lark/Feishu.</strong></p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#connect-an-agent-team">Connect an Agent Team</a> ·
  <a href="#linux-deployment">Linux deployment</a> ·
  <a href="README.md">简体中文</a>
</p>

<p align="center">
  <img src="docs/assets/team-lead-cover.jpg" alt="A Lark message with a screenshot reaches a Team Lead Agent and its teammates on a server" width="960">
</p>

Send tasks, screenshots and documents to Codex CLI on your server. Continue in the same Lark topic, or start an independent task outside the topic.

## Debug a startup failure in Lark

1. **Send the task.** Upload a startup log, quote it, and mention `@Team Lead`. “Find the first error and tell me where to start.”
2. **Follow up.** In the bot’s reply thread, ask “Can you add a regression test that reproduces it?”
3. **Switch tasks.** Send a new message outside the thread. Return to the original thread to continue the first task.

Direct messages work without a mention. In groups, an allowed sender must mention the bot to start a task. Later messages in that sender’s bound topic can continue without a mention if Lark delivers them.

## Quick start

You’ll need a Linux server with systemd, Python 3.10+, `lark-cli`, `codex`, and your own Lark/Feishu bot app.

```bash
git clone https://github.com/CausalMind2026/easy-feishu-codex-bridge.git
cd easy-feishu-codex-bridge
```

1. Configure the [Lark message event](#direct-messages-and-group-mentions) and publish your bot app. For group mentions, add the bot to the target group.
2. Follow [Linux deployment](#linux-deployment) to install the service and authenticate Lark and Codex as the service account. Fill in `ALLOWED_SENDER_IDS` before starting the service.
3. Send `ping` to the bot in a direct message. Once it replies `pong`, send a task or a screenshot.

[Configuration](#configuration) · [Local tests](#local-tests)

## Connect an Agent Team

Point `CODEX_WORKDIR` at the workspace used by your Team Lead. Easy Feishu Codex Bridge passes messages and attachments from Lark to Codex and sends the results back. The Agent Team configuration on your server defines the roles, tools, and task assignments. You can also use the bridge to chat with a single Codex CLI session.

## How messages reach Codex

```text
Lark direct message or group mention
         ↓
lark-cli receives im.message.receive_v1
         ↓
worker.py downloads attachments and runs codex exec or resume
         ↓
lark-cli replies to the original message
```

When the worker accepts a message, it adds a `Typing` reaction to it.

## Features

### Direct messages and group mentions

Senders in `ALLOWED_SENDER_IDS` can use the bot in direct messages (`p2p`) or mention it in a group (`group`). The bot accepts text, rich text, and downloadable images, files, audio, and video.

The worker filters out messages from the bot itself to avoid reply loops. It deduplicates messages by their Lark `message_id`.

Results, errors and approval notices use threaded replies in direct messages and groups. Check that `lark-cli im +messages-reply --help` lists `--reply-in-thread`.

Set up group mentions in the Lark/Feishu developer console.

1. Grant the `im:message.group_at_msg:readonly` permission.
2. Subscribe to `im.message.receive_v1`.
3. Publish an app version and add the bot to the target group.

With mention-only permissions, mention the bot on every group turn. Mention-free follow-ups require appropriate group message permissions (such as `im:message.group_msg`), a published app version and events with a `thread_id`. Use `ALLOWED_GROUP_IDS` to restrict the groups. The bridge does not poll thread history.

### Images and files

The worker reads resource keys from message events and downloads attachments with `lark-cli im +messages-resources-download --as bot` into:

```text
$CODEX_WORKDIR/lark-im-resources/<message_id>/
```

- Each file can be up to 20 MiB. Codex receives PNG, JPEG and WebP via `--image` up to 32 images and 32 MiB combined per turn. Other files, including audio and video, retain their paths. Later turns list retained files uploaded earlier in the same session.
- The worker extracts text from UTF-8 and BOM-marked UTF-16 files, text PDFs and Office documents. It includes up to 16,000 characters per file and 64,000 per turn, keeping the beginning and end of long files. Scans require separate OCR.
- The first four distinct Feishu or Lark document links (docx, wiki, docs) in the sender’s message are fetched with `lark-cli docs +fetch --as bot`, up to 16,000 characters each. Quotes, attachments and documents serve as reference material.
- Files expire after seven days by default. Set `RESOURCE_RETENTION_DAYS` to change this.

### Topics, quotes and new tasks

By default, a Codex session belongs to a Lark topic, chat and sender. Send a follow-up inside that topic to resume. A flat message starts an independent task. Quoting your own text, post or attachment, or the bot’s reply to you, carries only the cited material into the new task. Group tasks outside a topic still require a mention.

Use `新任务：` to start over inside a topic. The last 512 message mappings and 512 topic mappings per chat and sender survive restarts. Set `SESSION_MODE=legacy` to restore rolling chat sessions, quote-based resumption and a mention on each group turn. Set `SESSION_WINDOW_SECONDS=0` to disable resumption altogether.

### Approval notifications for commands outside the sandbox

The worker runs Codex with a `workspace-write` sandbox and `--approve-for-me` review. Codex managed hooks correlate two events.

1. `PermissionRequest` records Bash commands that need approval.
2. `PostToolUse` sends an audit reply to the original Lark message after an approved command runs.

The reply includes the time, a redacted command, and the approval reason. The worker sends it for approved and executed commands that required review. Common credential formats, including passwords, API keys, and Bearer tokens, are redacted. Temporary correlation records store a command fingerprint.

The notification arrives after execution, so long-running commands produce later notifications.

### Execution and reply limits

- A Codex invocation has a two-hour timeout by default.
- The worker limits a Lark reply to 10,000 characters by default.
- `ping` and `/ping` return `pong` directly.
- In topic mode, a missing Codex session prompts the sender to start again with context.
- The worker attempts to remove the `Typing` reaction when a task succeeds, fails, or times out. It logs any error removing the reaction and still sends the reply.

### Server workspace

The bundled systemd service uses `/var/lib/codex-server-agent/workspace` by default. Set `CODEX_WORKDIR` to select another directory.

The service runs Codex as a dedicated `codex-server-agent` account. When you run `worker.py` directly, the default workspace is the `workspace/` directory next to it.

## Current limitations

- The worker handles one task at a time in a single process. Later messages wait for the current task to finish.
- A separate task queue, priorities, progress queries, and cancellation are outside the current feature set.
- Automatic voice transcription, interactive cards, and proactive group history retrieval are outside the current feature set.
- The bot needs read access to preview a linked document.

## Configuration

systemd reads local settings from `/etc/codex-server-agent.env`. Fill `ALLOWED_SENDER_IDS` with the allowed Lark user open IDs for this app, separated by commas. An empty or missing allowlist causes the service to exit with status 78 before connecting to Lark. After configuring it, run `sudo systemctl restart codex-server-agent`. The service uses `UMask=0077` for files and directories it creates.

| Environment variable | Default | Purpose |
|---|---:|---|
| `CODEX_TIMEOUT_SECONDS` | `7200` | Timeout per Codex invocation, in seconds |
| `MAX_REPLY_CHARS` | `10000` | Character limit per Lark reply |
| `SESSION_MODE` | `topic` | Use `legacy` for the previous rolling session behavior |
| `SESSION_WINDOW_SECONDS` | `3600` | Legacy idle window. Set to 0 to disable all resumption |
| `ALLOWED_GROUP_IDS` | Empty | Optional comma-separated group chat IDs |
| `ALLOWED_CHAT_TYPES` | `p2p,group` | Chat types the worker accepts |
| `ALLOWED_SENDER_IDS` | Empty | Required list of senders allowed to start tasks |
| `BOT_OPEN_ID` | Auto-detected | Identifies which group mentions address this bot |
| `RESOURCE_DOWNLOAD_TIMEOUT_SECONDS` | `600` | Timeout per attachment download |
| `RESOURCE_RETENTION_DAYS` | `7` | Number of days to retain attachments. Set `0` to disable cleanup |
| `SESSION_STATE_PATH` | State file in the workspace | Persistent Codex session mappings |
| `APPROVAL_AUDIT_DIR` | `/tmp/codex-server-agent-approval-audit` | Directory for approval correlation fingerprints |
| `APPROVAL_AUDIT_RETENTION_SECONDS` | `3600` | Retention period for unmatched approval fingerprints |

## Repository files

- `worker.py` filters Lark events, downloads attachments, manages sessions, runs Codex, and sends replies.
- `codex-server-agent.service` defines the systemd account, working directory, and restart policy.
- `requirements.toml` contains managed hook settings for `/etc/codex/requirements.toml`.
- `test_worker.py` contains offline unit tests.

## Linux deployment

Run the commands below from the repository root. Install the worker in `/opt/codex-server-agent` and use `/var/lib/codex-server-agent` as the service account's home directory.

If you are upgrading, move your existing allowlist into the environment file first. To retain previous sessions, set `CODEX_WORKDIR` to the existing workspace and give the service account access to that directory and the existing Codex session files. You can keep using a previous service account with a systemd `User=` override.

Document parsing uses a separate virtual environment. On Debian or Ubuntu install `python3-venv`, plus `antiword` and `catdoc` for legacy DOC and PPT files.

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

Configure and authenticate `lark-cli` and `codex` as the service account and make both commands available to systemd. The bundled `requirements.toml` configures Codex's system-level approval audit hooks. If your server already has `/etc/codex/requirements.toml`, merge the required entries into that policy. Then check authentication and start the service.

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

After deployment, check a direct message, a group mention, a follow-up in the same topic and a quote outside the topic. Only the in-topic follow-up should resume the first session.

## Local tests

```bash
python3 -m unittest -v test_worker test_documents
```

The tests run against local fixtures without Lark or Codex accounts.

## Identity and security

Check your Lark identity with:

```bash
lark-cli auth status --json --verify
```

- The `bot` identity receives events, adds reactions, downloads message attachments, and replies.
- Document previews use `--as bot`. The bridge does not retry with personal credentials.
- Keep your Lark App Secret, access tokens, and Codex credentials in private configuration. Restrict `ALLOWED_SENDER_IDS` to trusted senders.
- The worker invokes `codex exec --approve-for-me` with the `workspace-write` sandbox. Codex reviews commands that request execution outside it.
- The bundled `/etc/codex/requirements.toml` policy uses `allow_managed_hooks_only = true` to run the declared approval audit hooks.

## License

[MIT](LICENSE)
