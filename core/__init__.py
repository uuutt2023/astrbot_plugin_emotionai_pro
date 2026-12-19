# core/__init__.py
"""EmotionAI Pro 的核心协作代码。

目前只有协作（ADR-0001）相关的一层：``core.collab`` 放跨插件协作的
适配器，``collab/memory_collab.py`` 是四个插件逐字节一致的契约副本。
"""