# 江令 · 电网检修调度口令改写

将值班员记录的停送电口语改写为带词典签发号的检修意图。

南岸调度班负责三座变电站检修交接。上游接收录音摘记与站区设备台账，下游交接负责人审核检修意图。

现场先复核口语录音和当班词典，再签发词条集。来电改写保留词典和设备修订。控制员签认前核对两份修订、否定语义和隔离挂牌；旧回执能追查保留的版本。

## 快速启动

```sh
python3 -m app seed
python3 -m app demo
python3 -m unittest -q
docker compose up -d --build --wait
```

HTTP 网关默认监听本机 `19720` 端口，`GET /health` 可检查就绪。开发演示账号分别为 viewer、operator、admin，口令为对应角色加 `-demo`。正式启动前设置 `SERVICE_SECRET` 及三个角色的独立密码。

`POST /session` 提交角色和口令，返回短期签名令牌。调用 `POST /commands/<name>` 时发送 JSON 请求和 Bearer 令牌。CLI 使用 `python3 -m app call <name> --body '{}' --role <role>` 调同一业务指令。随时可用 `python3 -m app commands --role operator` 查看操作列表。

## 业务指令

| 指令 | 最低角色 |
| --- | --- |
| `list-station` | viewer |
| `register-station` | admin |
| `register-equipment` | admin |
| `tag-isolation` | operator |
| `release-isolation` | operator |
| `record-phrase` | operator |
| `review-phrase` | admin |
| `retire-phrase` | admin |
| `phrase-inbox` | operator |
| `draft-dictionary` | operator |
| `include-phrase` | operator |
| `publish-dictionary` | admin |
| `inspect-edition` | viewer |
| `transcribe-call` | viewer |
| `call-history` | operator |
| `prepare-intent` | operator |
| `sign-intent` | admin |
| `inspect-intent` | operator |
| `review-queue` | operator |

具体字段以及故障恢复参见 [业务操作](docs/dispatch-words.md)。

## 目录结构

```text
app.py               HTTP 服务和命令行入口
domain/              业务模型、规则和版本状态
  schema.sql         初始业务表
  migrations/       按顺序安装的业务数据约束
  topology.py  线路台账
  phrasebook.py  口令词条
  editions.py  词典签发
  utterance.py  口语消歧
  clearance.py  检修意图回执
  commands.py       HTTP 与 CLI 指令映射及角色
  seed.py           样例播种和终端业务演示
runtime/            标准库 HTTP、鉴权、SQLite 连接和后台服务
fixtures/           演示场景的业务输入
tests/              独立 SQLite 测试和领域断言
docs/               业务操作、角色、恢复、持久化和接口说明
Dockerfile          Python 3.11.2 镜像
docker-compose.yml  网关、API、后台任务、快照与审计
data/               本地运行时生成的 SQLite WAL 数据
```

## 运行条件

Python 3.11.2 标准库，SQLite WAL，Docker。运行命令前无需安装依赖。容器通过命名卷共同使用 SQLite 数据库，快照任务生成单独的可恢复副本。

项目采用 MIT 许可证。
