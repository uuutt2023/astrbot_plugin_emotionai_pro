"""emotion-state 服务的实现：只读暴露好感度与心情快照。

实现约定：

- **只读**：本模块不写任何状态，好感度与心情的更新仍只发生在本插件自己的
  业务链路里；
- **不抛异常**：任何一步失败都降级成空快照（``{}``），由调用方回退到自己的
  数据源。情绪状态是旁路信息，为它把调用方的链路带崩得不偿失；
- **数据同源**：取数走的是与 ``inject_enhanced_context`` 相同的缓存 / 状态
  管理器，保证服务读到的和本轮注入看到的是同一份数据。
"""

from __future__ import annotations

from typing import Any

from astrbot.api import logger

from ..constants import EmotionConstants
from ..service_protocol import AffectionSnapshot, MoodSnapshot

__all__ = ["EmotionStateServiceImpl"]


class EmotionStateServiceImpl:
    """``emotion-state`` 服务的实现类。

    注意：这里**不能**继承 ``EmotionStateService``（Protocol）——宿主要求
    实现类提供自己的方法实现，继承协议会让 ``provide()`` 校验失败。
    """

    def __init__(self, plugin: Any) -> None:
        self._plugin = plugin

    # ------------------------------------------------------------------
    # 内部工具
    # ------------------------------------------------------------------

    def _resolve_user_key(self, user_id: str) -> str:
        """把调用方给的用户 ID 解析成本插件内部使用的 user_key。

        默认（``session_based=false``）时 user_key 就是 user_id；开启会话独立
        情感时内部 key 形如 ``<umo>_<user_id>``，通过状态管理器的反向索引还原，
        索引缺失时退回原值（此时会读到该用户的初始状态）。
        """
        raw = str(user_id or "").strip()
        if not raw:
            return ""
        manager = getattr(self._plugin, "user_manager", None)
        session_based = bool(
            getattr(getattr(self._plugin, "config", None), "session_based", False)
        )
        if manager is not None and session_based:
            try:
                resolved = manager.resolve_user_key(raw, True)
                if resolved:
                    return str(resolved)
            except Exception:  # noqa: BLE001
                pass
        return raw

    async def _load_state(self, user_key: str) -> Any:
        """取用户状态（缓存优先，miss 时回落到状态管理器）。"""
        plugin = self._plugin
        cache = getattr(plugin, "cache", None)
        state = None
        if cache is not None:
            try:
                state = await cache.get(f"state_{user_key}")
            except Exception:  # noqa: BLE001
                state = None
        if state is None:
            manager = getattr(plugin, "user_manager", None)
            if manager is None:
                return None
            state = await manager.get_user_state(user_key)
        return state

    def _max_affection(self) -> int:
        """好感度上限（用户可配置，默认 100）。"""
        try:
            return int(EmotionConstants.MAX_FAVOR)
        except Exception:  # noqa: BLE001
            return 100

    # ------------------------------------------------------------------
    # 服务方法
    # ------------------------------------------------------------------

    async def get_affection(
        self, user_id: str, *, group_id: str = ""
    ) -> AffectionSnapshot:
        """返回该用户的好感度快照（只读）。"""
        try:
            user_key = self._resolve_user_key(user_id)
            if not user_key:
                return {}
            state = await self._load_state(user_key)
            if state is None:
                return {}
            snapshot: AffectionSnapshot = {
                "affection_level": int(getattr(state, "favor", 0) or 0),
                "max_affection": self._max_affection(),
                "intimacy": int(getattr(state, "intimacy", 0) or 0),
            }
            stage = str(getattr(state, "relationship_stage", "") or "").strip()
            if stage:
                snapshot["stage"] = stage
            return snapshot
        except Exception as e:  # noqa: BLE001
            logger.warning(f"emotion-state: 读取好感度失败（已降级为空快照）: {e}")
            return {}

    async def get_mood(self, *, group_id: str = "") -> MoodSnapshot:
        """返回 Bot 当前的心情快照（只读）。"""
        try:
            getter = getattr(self._plugin, "get_mood_sync", None)
            mood = getter() if callable(getter) else None
            if mood is None:
                return {}
            mood_type = str(getattr(mood, "dominant_emotion", "") or "").strip()
            try:
                intensity = float(getattr(mood, "intensity", 0.0) or 0.0)
            except (TypeError, ValueError):
                intensity = 0.0
            intensity = max(0.0, min(1.0, intensity))
            snapshot: MoodSnapshot = {}
            if mood_type:
                snapshot["type"] = mood_type
            snapshot["intensity"] = intensity
            try:
                # 局部 import：global_mood 会连带拉起 storage（aiofiles），
                # 而本服务模块只用到它的一个纯函数，没必要背这个依赖。
                from ..global_mood import describe_mood

                description = describe_mood(mood_type, intensity)
            except Exception:  # noqa: BLE001
                description = ""
            if description:
                snapshot["description"] = description
            return snapshot
        except Exception as e:  # noqa: BLE001
            logger.warning(f"emotion-state: 读取心情失败（已降级为空快照）: {e}")
            return {}
