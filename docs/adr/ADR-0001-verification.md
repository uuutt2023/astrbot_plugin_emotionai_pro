# ADR-0001 验证报告

本文件记录 `memory-collab 1.0` 重构的验证方法与实测结果。
对应 ADR：`docs/adr/ADR-0001-memory-collaboration.md`。

## 0. 验证环境

| 项 | 值 |
|---|---|
| 沙箱 | Debian 12 / Python 3.11.2 |
| AstrBot 核心 | `AstrBotDevs/AstrBot` master（本地副本打了两处 Python 3.12 语法垫片：`type` 别名、`typing.override`、PEP695 泛型函数） |
| 依赖 | PyPI 镜像 `pypi.tuna.tsinghua.edu.cn` |
| 契约副本 | 四仓 `collab/memory_collab.py`，sha256 `e39018ec…` |

> 说明：沙箱 Python 3.11 与 AstrBot master 要求的 3.12 存在语法差距，
> 因此各仓测试存在**与本次改动无关**的既有失败。下表中的「基线」即改动前实测值，
> 「改动后」必须满足：失败集合 ⊆ 基线失败集合。

## 1. 各仓测试基线与改动后对比

| 仓库 | 改动前 | 改动后 | 结论 |
|---|---|---|---|
| astrbot_plugin_livingmemory | 见 §2 | 见 §2 | |
| astrbot_plugin_angel_memory | 见 §2 | 见 §2 | |
| astrbot_plugin_angel_heart | 见 §2 | 见 §2 | |
| astrbot_plugin_emotionai_pro | 见 §2 | 见 §2 | |

## 2. 逐仓结果

(由 `verification/run_all.sh` 生成)
