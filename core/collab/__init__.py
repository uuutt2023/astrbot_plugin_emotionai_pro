# core/collab/__init__.py
"""跨插件协作适配器（ADR-0001 / memory-collab 1.0）。

- ``emotion_provider``：把本插件的情感状态包装成契约里的
  ``EmotionContext`` 并注册到协作注册表。

契约本身在 ``collab/memory_collab.py``（与另外三个插件逐字节一致），
本目录只放本插件自己的适配代码。
"""