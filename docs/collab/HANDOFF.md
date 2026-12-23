# EmotionAI Pro · 协作交接文档（HANDOFF）

> 面向下一个接手三插件协作开发的开发者。分支：`feat/collab-phase1`。

## 1. 当前状态摘要

| 项目 | 值 |
| --- | --- |
| 仓库 | `uuutt2023/astrbot_plugin_emotionai_pro` |
| 当前分支 | `feat/collab-phase1`（原 `feat/collab-phase1-analysis`） |
| 最近关键 commit | `9fd260a` feat(service): 提供进程内插件服务 emotion-state（好感度与心情只读快照） |
| fork 默认分支 | `main`（`022d9512`，未改动） |
| 协作功能完成度 | `emotion-state` 服务提供：**已实现**；ADR-0001 事件总线情感发布：**已实现**；跨插件真实调用：**未验证**（缺 AstrBot 运行环境） |

**一句话**：现在本插件能把好感度与心情以只读快照的形式提供给同实例的其它插件；
但这条链路还没在真实 AstrBot 里跑通过一次端到端验证。

## 2. 已完成事项

| 事项 | 涉及文件 | 状态 |
| --- | --- | --- |
| 声明 `emotion-state` 服务契约 | `service_protocol.py` | 已实现 |
| 实现只读快照服务 | `core/emotion_state_service.py`（`EmotionStateServiceImpl`） | 已实现 |
| 在 `initialize()` 内注册服务 | `main.py`（`initialize()` → `_provide_plugin_services()`） | 已实现 |
| 提供契约类型存根 | `contract/emotion-state/__init__.pyi` | 已实现 |
| 接入 ADR-0001 四插件事件总线协作 | `collab/memory_collab.py`、`core/collab/emotion_provider.py`、`main.py` | 已实现 |
| 协作配置组 | `_conf_schema.json` 的 `collab`、`config.py` 的 `CollabConfig` | 已实现 |
| 协作相关单测 | `tests/test_emotion_state_service.py`、`tests/test_collab_emotion_provider.py` 等 13 个用例文件 | 已实现 |
| 可复现跨仓验证脚本 | `verification/`（`run_all.sh` + 5 个检查点） | 已实现（**未在四仓同级目录下跑过**） |
| ADR 文档 | `docs/adr/ADR-0001-memory-collaboration.md`、`docs/adr/ADR-0001-verification.md` | 已实现 |

**已通过的验证**：

- `python3 tests/run_all.py` → 120 个用例被加载执行；其中 9 个因沙箱缺 `pydantic` 报错，
  其余通过。`test_emotion_state_service.py` 全部通过。
- 本次交接前用 GitHub API 核验远端 ref：`feat/collab-phase1` 指向文档提交，`main` 未变。

## 3. 未完成事项与优先级

| 优先级 | 事项 | 涉及仓库 | 依赖 | 验收标准 |
| --- | --- | --- | --- | --- |
| **P0** | 在真实 AstrBot（≥ 4.30.4）里跑通 `emotion-state` 的跨插件调用 | emotionai_pro + self_learning | self_learning 的 `Collaboration_Settings.enable_emotion_delegation=true` 且 provider 填 `foorgange/astrbot_plugin_emotionai_pro` | self_learning 的提示词注入里出现协作方的好感度数值，日志出现 `[服务委托] 情绪/好感度已委托给 ...` |
| **P0** | 补齐 ADR-0001 四元组（livingmemory / angel_memory / angel_heart / emotionai_pro）的同级目录后跑 `verification/run_all.sh` | 四个仓库 | 四仓 `collab/memory_collab.py` 逐字节一致 | 五个检查点全绿 |
| **P1** | 把 `verification/` 纳入 CI 或写明固定路径约定 | emotionai_pro | 无 | 脚本能在 CI 中非交互执行 |
| **P1** | 补 `emotion-state` 的集成测试（用真实宿主替身模拟 `ctx.service.require`） | emotionai_pro | 宿主 ≥ 4.30.4 | 有用例覆盖「服务未注册时返回 `{}`」 |
| **P2** | 评估是否需要向上游 `foorgange/astrbot_plugin_emotionai_pro` 开 PR | emotionai_pro | 沙箱 token 对上游只有 pull 权限 | 由仓库 owner 手动开 PR |
| **P2** | `emotion-state` 是否需要 `get_user_emotion` 这类批量接口 | emotionai_pro + self_learning | 消费方需求 | 契约变更需三仓同步（见第 6 节） |

> **跨仓库契约缺口现状**：self_learning 需要的两个服务（`emotion-state`、`reply-judge`）**都已有**，
> 没有「某协作方尚未提供接口」的缺口。唯一缺口是**端到端未验证**。

## 4. 交接前必须知道的坑

1. **分支命名历史**：原协作分支是 `feat/collab-phase1-analysis`，已重命名为 `feat/collab-phase1`；
   旧远端分支已删除，历史提交没有改写，用 `git log feat/collab-phase1` 仍能看到全部 6 条协作提交。
2. **两条协作链路别搞混**：
   - `emotion-state` 是 **AstrBot 进程内插件服务**（跨插件、跨仓库，宿主 ≥ 4.30.4）；
   - `collab/memory_collab.py` 是 **ADR-0001 事件总线契约**（同实例四插件协作，不依赖宿主版本）。
   改代码前先确认自己在哪条链路上。
3. **`provide()` 只能在 `initialize()` 里调用**：宿主在 `star_manager.py` 用
   `with plugin_scope(...), service._lifecycle(metadata):` 包住 `initialize()`，
   挪到别处会抛 RuntimeError。
4. **实现类不能继承协议类**：宿主 `provide()` 用「方法是否是自己的协程」判断是否真的实现，
   继承协议会抛 ValueError。
5. **服务 ID 规范**：必须小写 kebab-case（`emotion-state`），`echo_me` / `EchoMe` 会被拒绝。
6. **类型存根位置**：宿主 `discover_service_names(root)` 只扫插件根目录的
   `contract/<service-id>/__init__.pyi`；放别处消费方发现不了服务名。
7. **测试必须用 `python3 tests/run_all.py`**：仓库目录名带连字符，pytest 直跑会导入真实根
   `__init__.py` 触发 pydantic 依赖错误，看起来像测试坏了，其实是用错入口。
8. **测试环境缺依赖**：沙箱无 `pydantic` / `aiofiles` / AstrBot 本体；
   `test_collab_emotion_provider.py` 等 9 个用例会因 `ModuleNotFoundError: pydantic` 报错。
   这不是代码问题，装上依赖即可。
9. **已删除的测试是有意为之**：`tests/_removed_tests.md` 记录了 23 个被移除的、与协作无关的
   单测（LLM 专家链、图像守卫、调试命令等）。它们不是「丢了」，是为了让协作分支只保留
   协作必需用例。需要时按清单从 git 历史取回。
10. **provider 填 GitHub 账号名是错的**：宿主插件 ID 取自 `metadata.yaml` 的 `author/name`，
    本 fork 保留上游署名，所以是 `foorgange/astrbot_plugin_emotionai_pro`。

## 5. 验证清单

按顺序执行：

| # | 命令 / 操作 | 预期结果 | 失败排查 |
| --- | --- | --- | --- |
| 1 | `git checkout feat/collab-phase1 && git pull` | 分支存在且与远端一致 | 检查远端是否被改名 |
| 2 | `pip install -r requirements.txt` | 依赖安装成功（含 pydantic / aiofiles） | 沙箱 pip 源不可达时改用本机环境 |
| 3 | `python3 tests/run_all.py` | 用例加载 120 个、无 ERROR | `ModuleNotFoundError: pydantic` → 依赖没装 |
| 4 | 把插件目录放进 AstrBot `data/plugins/`，重启 AstrBot | 启动日志无异常 | 旧宿主（<4.30.4）会跳过注册，属正常 |
| 5 | 在 self_learning 开启 `Collaboration_Settings.enable_emotion_delegation=true`，provider 填 `foorgange/astrbot_plugin_emotionai_pro` | self_learning 日志出现 `[服务委托] 情绪/好感度已委托给 foorgange/astrbot_plugin_emotionai_pro:emotion-state` | provider 拼写错误 → 插件 ID 必须是 `author/name` |
| 6 | 在群里 @ 机器人触发一次 LLM 请求 | 提示词注入里的好感度数值与本插件一致 | 服务未注册 → 宿主版本 <4.30.4 |
| 7 | 服务不可用演练：临时改错 service ID | self_learning 回退本地数据，日志有 `[服务委托] 服务不可用` | 若直接报错说明降级路径被破坏 |
| 8 | （可选）`COLLAB_REPOS=... bash verification/run_all.sh` | 五个检查点全绿 | 四仓目录需同级 |

> 涉及 AstrBot 的第 4-7 步需要在**真实 AstrBot 实例**中执行；
> 若该仓库按上游规范要求容器内测试，先 `docker ps` 探查环境再决定执行位置。

## 6. 跨仓库协作信息

| 仓库 | 地址 | 分支 | 当前状态 | 与本仓库的关系 |
| --- | --- | --- | --- | --- |
| emotionai_pro（本仓库） | `uuutt2023/astrbot_plugin_emotionai_pro` | `feat/collab-phase1` | 提供 `emotion-state` | — |
| self_learning | `uuutt2023/astrbot_plugin_self_learning` | `feat/collab-phase1` | 消费 `emotion-state` 与 `reply-judge`；提供 `learning-context` | 依赖本仓库的好感度/心情快照 |
| angel_heart | `uuutt2023/astrbot_plugin_angel_heart` | `feat/collab-phase1` | 提供 `reply-judge`；参与 ADR-0001 四元组 | 通过事件总线互读情感上下文 |

**契约变更同步要求**

- 修改 `emotion-state` 的方法签名或返回键 → 必须同步改 self_learning 的
  `collab/emotion_state.py`（消费端契约 + 归一化）与 self_learning 的
  `collab/contracts/emotion-state/__init__.pyi`，
  并在两个仓库的 `docs/collab/` 里更新契约段落。
- 修改 `collab/memory_collab.py` → 四个仓库的该文件必须**逐字节一致**，
  由 `verification/check_contract.py` 校验；改动要一次推四个仓库。
- 服务 ID 一旦发布不要改：消费方配置里写的是字符串，改 ID 等于静默断链。
- 插件 ID（`author/name`）改动同理，会让所有消费方的 provider 配置失效。

## 7. 变更记录

| 日期 | 变更 | commit |
| --- | --- | --- |
| 2026-12-23 | 分支统一为 `feat/collab-phase1`；清理 23 个与协作无关的测试；新增协作开发文档与交接文档 | `966a124`（docs）、`eee8985`（tests） |
| 2026-12-23（更早） | 提供 `emotion-state` 插件服务 | `9fd260a` |

> 后续重大改动（契约变更、验证脚本调整、协作链路扩展）请在本表追加一行。
