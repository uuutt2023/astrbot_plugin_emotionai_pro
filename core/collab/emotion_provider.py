# core/collab/emotion_provider.py
"""情感上下文提供者（ADR-0001 / memory-collab 1.0）。

EmotionAI Pro 是好感度 / 亲密 / 关系阶段 / 心情的**唯一持有者**。
本模块把这套状态包装成契约里的 ``EmotionContext``，登记到进程内协作
注册表，供记忆层（LivingMemory / AngelMemory）与决策层（AngelHeart）读取。

职责边界（ADR-0001 §4.1）：

- 本插件**只发布**情感上下文，不再替记忆层决定召回条数 / 写入阈值 /
  保留数量 —— 那三个值以「建议值」形式放进 ``EmotionContext``，
  记忆层可以采纳，也可以忽略；
- 本插件自己的 ``InteractionRecord`` 仍是好感度演化与关系阶段的计算
  底座，与共享记忆语义无关，因此不受记忆层的保留策略影响；
- 情感上下文是**旁路**信息，任何异常都不得影响主对话链路 ——
  所有对外入口都吞掉异常并降级成 ``available=False``。
"""
from __future__ import annotations

from typing import Any

from astrbot.api import logger

from ... import relationship_style
from ...collab.memory_collab import EmotionContext, collab_enabled


class EmotionProvider:
    """把本插件的情感状态包装成 ``EmotionContext``。

    契约要求 provider 接受 ``(event)`` 并返回 ``EmotionContext``
    （可以是协程）。这里实现成 ``async def __call__``，因为取状态要走
    缓存 / 状态管理器，两者都是异步的。
    """

    def __init__(self, plugin: Any) -> None:
        self._plugin = plugin

    # ------------------------------------------------------------------
    # 配置
    # ------------------------------------------------------------------

    def enabled(self) -> bool:
        """协作模式总开关（``collab.enabled``，默认开）。

        关闭后本插件完全退回单插件行为：既不发布情感上下文，
        也不因为协作模式改变自己的记忆召回行为。
        """
        try:
            return bool(collab_enabled(getattr(self._plugin, "config", None)))
        except Exception:
            return True

    def publish_context(self) -> bool:
        """是否在请求内**推送**情感上下文（``collab.publish_context``）。

        关掉只影响「推送」这一条通道：决策层仍可按需从注册表拉取。
        """
        try:
            section = getattr(getattr(self._plugin, "config", None), "collab", None)
            if section is None:
                return True
            if isinstance(section, dict):
                return bool(section.get("publish_context", True))
            return bool(getattr(section, "publish_context", True))
        except Exception:
            return True

    # ------------------------------------------------------------------
    # 状态读取
    # ------------------------------------------------------------------

    async def _load_state(self, event: Any) -> Any:
        """取当前用户的状态（缓存优先，miss 时回落到状态管理器）。

        与 ``inject_enhanced_context`` 用的是同一套取法，保证发布出去的
        好感 / 亲密 / 阶段和本轮注入里看到的是同一份数据。
        """
        plugin = self._plugin
        user_key = plugin._get_user_key(event)
        cache = getattr(plugin, "cache", None)
        state = None
        if cache is not None:
            try:
                state = await cache.get(f"state_{user_key}")
            except Exception:
                state = None
        if state is None:
            manager = getattr(plugin, "user_manager", None)
            if manager is None:
                return None
            state = await manager.get_user_state(user_key)
            if cache is not None:
                try:
                    await cache.set(f"state_{user_key}", state)
                except Exception:
                    pass
        return state

    def _load_mood(self) -> Any:
        """读当前全局心情（读不到就当没有心情）。"""
        try:
            return self._plugin.get_mood_sync()
        except Exception:
            return None

    # ------------------------------------------------------------------
    # 对外入口
    # ------------------------------------------------------------------

    async def __call__(self, event: Any) -> EmotionContext:
        """产出本轮的情感上下文。

        绝不抛异常：任何一步失败都降级成 ``available=False`` 的上下文。
        情感上下文是旁路信息，为它把主对话链路带崩得不偿失。
        """
        try:
            state = await self._load_state(event)
            if state is None:
                return EmotionContext(
                    available=False, note="no user state available"
                )

            favor = int(getattr(state, "favor", 0) or 0)
            intimacy = int(getattr(state, "intimacy", 0) or 0)
            stage = str(getattr(state, "relationship_stage", "") or "")

            mood = self._load_mood()
            mood_name = str(getattr(mood, "dominant_emotion", "") or "")
            mood_valence = relationship_style.mood_valence(mood)

            # 记忆管理三参数在这里只是**建议值**（ADR-0001 §4.1）：
            # 记忆层可以采纳，也可以忽略；本插件不再据此改动任何记录。
            policy = relationship_style.memory_policy(favor, intimacy)

            return EmotionContext(
                available=True,
                favor=favor,
                intimacy=intimacy,
                stage=stage,
                mood=mood_name,
                mood_valence=mood_valence,
                bias=str(policy.get("bias", "neutral") or "neutral"),
                recall_limit=int(policy.get("max_items", 0) or 0),
                write_threshold_delta=int(policy.get("write_delta", 0) or 0),
                per_user_limit=int(policy.get("per_user_limit", 0) or 0),
            )
        except Exception as e:  # noqa: BLE001
            logger.warning(f"生成情感上下文失败（已降级为不可用）: {e}")
            return EmotionContext(
                available=False, note=f"emotion provider failed: {e}"
            )
