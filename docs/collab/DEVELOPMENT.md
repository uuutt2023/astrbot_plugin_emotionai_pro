# EmotionAI Pro · 协作开发文档（DEVELOPMENT）

> 适用分支：`feat/collab-phase1`（由原 `feat/collab-phase1-analysis` 统一而来）。
> 本文档只描述**真实存在**的代码；每条结论都标注文件路径与符号名。
> 状态标记：**已实现** / **待实现** / **未验证** / **未发现**。

## 1. 仓库定位与职责

EmotionAI Pro 在三插件协作里是**情绪 / 好感度的唯一持有者**，同时扮演两个角色：

| 角色 | 协作机制 | 状态 |
| --- | --- | --- |
| 服务提供方（AstrBot 进程内插件服务） | `@service_contract("emotion-state")` | **已实现** |
| 情感上下文发布方（ADR-0001 事件总线协作） | `collab/memory_collab.py` + `core/collab/emotion_provider.py` | **已实现** |

**本仓库提供的能力**

- 好感度（favor）、亲密度（intimacy）、关系阶段（relationship stage）的持久化与更新。
- 全局心情（`global_mood.py`）的维护与描述文案生成。
- 上述状态的**只读快照**对外暴露：`get_affection()` / `get_mood()`。
- 通过事件总线发布 `EmotionContext`，供记忆层 / 决策层按需拉取。

**本仓库不做的事**（接手者不要在这里加）

- 不负责「是否回复」判断 —— 那是 angel_heart 的职责。
- 不负责长期记忆的写入与召回条数 —— ADR-0001 里由记忆层（LivingMemory / AngelMemory）决定。
- 不负责学习表达风格 / 黑话 —— 那是 self_learning 的职责。
- 不负责在其它插件内部注入上下文；本插件只发布上下文，是否消费由对方决定。

## 2. 分支与上游关系

| 项目 | 值 |
| --- | --- |
| 当前协作分支 | `feat/collab-phase1` |
| 分支起点 | 原 `feat/collab-phase1-analysis`（重命名而来，提交历史未改写） |
| fork 默认分支 | `main`（`022d9512`） |
| 上游 remote | **未配置**（本 fork 只有 `origin`；需要比对上游时自行添加 `foorgange/astrbot_plugin_emotionai_pro`） |
| 相对 `main` 的差异 | 领先 8 个提交，全部属于协作范围 |

协作分支独有提交（全部属于协作范围）：

| commit | 说明 |
| --- | --- |
| `5d7a765` | docs(collab): 引入 ADR-0001 与四插件协作契约 memory-collab 1.0 |
| `be7faf0` | feat(collab): EmotionAI Pro 接入四插件协作层（ADR-0001 Phase 1-2） |
| `1373d5a` | chore: 版本号递增至 v4.5.0（ADR-0001 协作层） |
| `35fe597` | docs(collab): 补充 ADR 修订、验证报告与可复现验证脚本 |
| `2f56d91` | fix(collab): 验证脚本排除自扫描目录 |
| `9fd260a` | feat(service): 提供进程内插件服务 emotion-state（好感度与心情只读快照） |
| `eee8985` | chore(tests): 清理与三插件协作无关的测试文件，只保留协作必需用例 |
| `966a124` | docs(collab): 记录统一协作分支 feat/collab-phase1 与协作方锚点 |

未混入非协作改动。`main` 未被改动，也不要 force push。

## 3. 架构与关键目录

```text
main.py                     插件入口：initialize() / _provide_plugin_services() / _init_collab_emotion_provider()
service_protocol.py         @service_contract("emotion-state") 契约声明
contract/emotion-state/__init__.pyi   契约类型存根（宿主据此发现服务名）
core/emotion_state_service.py          EmotionStateServiceImpl（服务实现，不继承协议）
core/collab/emotion_provider.py        EmotionProvider（事件总线侧的情感提供者）
collab/memory_collab.py                ADR-0001 事件总线契约（四仓逐字节一致）
global_mood.py                         全局心情与 describe_mood()
relationship_manager.py                 关系阶段推进 / 亲密度门槛
models.py                              EnhancedEmotionalState 等状态模型
storage.py / cache.py                  状态持久化与缓存
_conf_schema.json / config.py          配置（协作组 collab、CollabConfig）
verification/                           四仓协作的可复现验证脚本
tests/                                  保留的协作相关单测 + _removed_tests.md
docs/adr/                               ADR-0001 原文与验证报告
```

**两条协作链路（不要混淆）**

1. **AstrBot 插件服务链路**（跨插件、跨仓库）
   `main.py:225 initialize()` → `main.py:233 _provide_plugin_services()` →
   `main.py:252 service.provide((EmotionStateService, EmotionStateServiceImpl(self)))`。
   消费方通过 `ctx.service.require(plugin_id, service_id)` 取句柄。
2. **ADR-0001 事件总线链路**（同一 AstrBot 实例内的四插件协作）
   `main.py:215 _init_collab_emotion_provider()` → `EmotionProvider.enabled()` 为真时
   `get_collab().register_emotion_provider(provider)`（`core/collab/emotion_provider.py`）；
   情绪上下文在 `main.py:1299 publish_emotion_context(event, ctx)` 发布到事件总线。
   契约文件 `collab/memory_collab.py` 由 livingmemory / angel_memory / angel_heart /
   emotionai_pro **四仓逐字节一致**（`verification/check_contract.py` 校验）。

## 4. 三插件协作数据流与时序

```mermaid
sequenceDiagram
    participant SL as self_learning
    participant EA as emotionai_pro
    participant AH as angel_heart
    SL->>EA: ctx.service.require("foorgange/astrbot_plugin_emotionai_pro", "emotion-state")
    EA-->>SL: 句柄（EmotionStateServiceImpl）
    SL->>EA: get_affection(user_id, group_id=...)
    EA-->>SL: {"affection_level", "max_affection", "intimacy", "stage"}
    SL->>EA: get_mood(group_id=...)
    EA-->>SL: {"type", "intensity", "description"}
    AH-->>SL: reply-judge 判定（由 angel_heart 自行提供）
```

| 调用 | 服务 ID | 方法 | 参数 | 返回 | 错误处理 |
| --- | --- | --- | --- | --- | --- |
| 消费方读取好感度 | `emotion-state` | `get_affection` | `user_id: str`、`group_id: str = ""`（仅关键字） | dict，键 `affection_level` / `max_affection` / `intimacy` / `stage`（`stage` 可缺省） | 内部异常 → 记 warning 并返回 `{}`（`core/emotion_state_service.py`） |
| 消费方读取心情 | `emotion-state` | `get_mood` | `group_id: str = ""`（仅关键字） | dict，键 `type` / `intensity`（0~1 钳制）/ `description` | 内部异常 → 记 warning 并返回 `{}` |
| 记忆层 / 决策层拉情感上下文 | 事件总线（非插件服务） | `read_emotion_context(event)` | event | `EmotionContext` | 未发布时返回 `None` |

> 注意：`get_mood()` 的心情是**全局状态**，`group_id` 只用于调用方标注来源，不参与筛选。

## 5. 服务契约

### 5.1 作为提供方：`emotion-state`（已实现）

- 契约声明：`service_protocol.py:54` `@service_contract("emotion-state")`，类 `EmotionStateService(Protocol)`。
- 实现：`core/emotion_state_service.py:25` `EmotionStateServiceImpl`（**不继承**协议类，否则宿主 `provide()` 会判定未实现）。
- 注册：`main.py:252`。宿主在 `Star.initialize()` 外层打开 `service._lifecycle(...)` 作用域，**`provide()` 只能在 `initialize()` 期间调用**。
- 类型存根：`contract/emotion-state/__init__.pyi`。宿主 `discover_service_names(root)` 只扫插件根目录的 `contract/<service-id>/__init__.pyi`。
- 返回值必须 JSON 兼容；复杂对象需转成纯数据。
- 旧版宿主没有 `service_contract` / `ctx.service` 时，`main.py:239-247` 的 `hasattr` 守卫会跳过注册，插件照常运行。

### 5.2 作为消费方

- **未发现**本仓库消费其它插件的 AstrBot 插件服务。
- 事件总线侧会读取记忆层发布的 `MemoryContext`（`collab/memory_collab.py` 的 `read_memory_context`），
  但那不是插件服务契约，宿主版本要求不适用。

## 6. 配置项

协作相关配置组：`collab`（`_conf_schema.json`，对应 `config.py:11 CollabConfig`）。

| 配置键 | 类型 | 默认值 | 作用 |
| --- | --- | --- | --- |
| `collab.enabled` | bool | `true` | 是否启用 ADR-0001 协作模式；关闭后本插件完全退回单插件行为（不发布情感上下文，也不因协作改变记忆召回行为） |
| `collab.publish_context` | bool | `true` | 是否把情感上下文写进本轮请求的事件总线；关闭后其它插件仍可从协作注册表按需拉取 |

> 这两个开关与 AstrBot 插件服务 `emotion-state` 的注册**无关**：
> `emotion-state` 只要宿主支持 `ctx.service` 就会注册，消费方是否启用由消费方自己的配置决定。

## 7. 开发环境与运行

- AstrBot 版本：`@service_contract` / `ctx.service` 需要 **AstrBot ≥ 4.30.4**；旧宿主上插件照常运行，只是不注册服务。
- 安装：把仓库放进 AstrBot 的 `data/plugins/` 目录后由宿主导入；
  `metadata.yaml` 的 `author` / `name` 决定宿主插件 ID（`foorgange/astrbot_plugin_emotionai_pro`）。
- 本地跑测试不需要 AstrBot 本体：`tests/astrbot_stub.py` 注入宿主桩，`tests/bootstrap.py` 把
  目录名注册成合法包名 `emotionai_pro`。
- 需要协作方同时安装才能验证端到端：self_learning（消费 `emotion-state`）、angel_heart（提供 `reply-judge`）。

## 8. 测试

保留的测试文件（17 个 .py，其中 4 个是基础设施）：

| 文件 | 覆盖场景 |
| --- | --- |
| `tests/test_emotion_state_service.py` | `emotion-state` 服务契约与快照内容 |
| `tests/test_collab_emotion_provider.py` | ADR-0001 情感提供者（异常吞掉、状态缺失处理） |
| `tests/test_global_mood.py` | 全局心情更新（`emotion-state` 的心情数据源） |
| `tests/test_mood_v416.py` / `test_mood_v418.py` | 心情描述文案与变化原因 |
| `tests/test_relationship_stage.py` / `test_stage_names.py` / `test_stage_baseline_recovery.py` / `test_stage_key_persistence.py` | 关系阶段字段（`get_affection` 的 `stage` 来源） |
| `tests/test_intimacy_gate.py` / `test_negative_favor_intimacy_lock.py` | 亲密度门槛（`intimacy` 来源） |
| `tests/test_numeric_bounds.py` | 好感度 / 亲密度数值上下限（`max_affection` 来源） |
| `tests/test_memory_attitude_v420.py` | 好感度驱动的关系基线与心情增强 |
| `tests/astrbot_stub.py` / `bootstrap.py` / `run_all.py` / `__init__.py` | 测试基础设施 |

运行命令：

```bash
python3 tests/run_all.py          # 必须用这个入口
```

> 不要用 `pytest` 直跑：仓库目录名带连字符，pytest 会导入真实根 `__init__.py` 并触发 pydantic 依赖错误。

跨仓验证（可选，需要四个插件目录同级）：

```bash
COLLAB_REPOS=/path/livingmemory:/path/angel_memory:/path/angel_heart:/path/emotionai_pro bash verification/run_all.sh
```

**未验证项**：本仓库的 `emotion-state` 服务尚未在真实 AstrBot 实例中被消费方调用过（沙箱无 AstrBot、无 docker）。
单测只覆盖了服务实现本身，跨插件调用链属于**未验证**。

已删除的无关测试清单与理由见 `tests/_removed_tests.md`（23 个文件，内容可从 git 历史恢复）。

## 9. 已知限制与待办

| 事项 | 状态 | 说明 |
| --- | --- | --- |
| `emotion-state` 跨插件真实调用 | **未验证** | 缺少 AstrBot 运行环境；需同时安装 self_learning 并在其 `Collaboration_Settings` 填入 provider |
| `collab.enabled=false` 时服务仍注册 | **已实现** | 属预期：服务注册与协作模式开关解耦，避免消费方拿不到快照 |
| 上游同步 | **待办** | 本 fork 未配置 upstream remote；需要跟进上游时先加 remote 再评估差异，不要在协作分支上直接 rebase |
| `verification/` 需要四仓同级目录 | **未验证** | 脚本按同级目录解析仓库位置，可用 `COLLAB_REPOS` 显式指定 |

风险提示：

- 服务 ID 必须是小写 kebab-case；`echo_me` / `EchoMe` 会被宿主拒绝。
- `provide()` 只能在 `initialize()` 期间调用；挪到别处宿主会抛 RuntimeError。
- 实现类不能继承协议类，否则宿主判定「没有真正实现该方法」。
- 协议类体只允许公开 async 方法，类级 `__annotations__` 的键也要以 `_` 开头。
