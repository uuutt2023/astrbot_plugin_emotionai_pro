"""emotion-state 插件服务的离线回归测试。

锁定的五件事：

1. 契约声明合规：服务 ID 是小写 kebab-case，协议直接继承 Protocol 且只含
   公开 async 方法（宿主 ``provide()`` 会按这两条校验，不合规直接抛错）；
2. 实现类**不继承**协议 —— 继承会让宿主判定「没有真正实现该方法」；
3. 好感度快照的键与值正确（favor / intimacy / stage / max_affection）；
4. 心情快照的键与值正确（type / intensity / description），intensity 被钳制
   在 0 ~ 1；
5. 任何异常都降级成空快照，绝不把异常抛给调用方。
"""

import asyncio
import os
import sys
import types
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tests.astrbot_stub  # noqa: F401  (注入 astrbot stub)
import tests.bootstrap  # noqa: F401

from emotionai_pro.core.emotion_state_service import (  # noqa: E402
    EmotionStateServiceImpl,
)
from emotionai_pro.models import EnhancedEmotionalState  # noqa: E402
from emotionai_pro.service_protocol import (  # noqa: E402
    EmotionStateService,
)

ROOT = Path(__file__).resolve().parents[1]


def _run(coro):
    return asyncio.run(coro)


class _FakeCache:

    def __init__(self, data=None):
        self.data = dict(data or {})

    async def get(self, key):
        return self.data.get(key)

    async def set(self, key, value):
        self.data[key] = value


class _FakeUserManager:

    def __init__(self, states=None, index=None):
        self.states = dict(states or {})
        self.user_id_index = dict(index or {})

    async def get_user_state(self, user_key):
        state = self.states.get(user_key)
        if state is None:
            state = EnhancedEmotionalState(user_key=user_key)
        return state

    def resolve_user_key(self, user_input, session_based):
        if not session_based:
            return user_input
        if "_" in user_input:
            return user_input
        return self.user_id_index.get(user_input, user_input)


class _FakeMood:

    def __init__(self, dominant_emotion="喜悦", intensity=0.42):
        self.dominant_emotion = dominant_emotion
        self.intensity = intensity


def _make_plugin(
    states=None,
    cache_data=None,
    index=None,
    session_based=False,
    mood=None,
):
    plugin = types.SimpleNamespace(
        config=types.SimpleNamespace(session_based=session_based),
        cache=_FakeCache(cache_data),
        user_manager=_FakeUserManager(states, index),
        get_mood_sync=lambda: mood if mood is not None else _FakeMood(),
    )
    return plugin


class TestEmotionStateContract(unittest.TestCase):

    def test_service_id_is_lowercase_kebab_case(self):
        service_id = getattr(EmotionStateService, "__astrbot_service_id__", "")
        self.assertEqual(service_id, "emotion-state")
        self.assertRegex(service_id, r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")

    def test_protocol_declares_only_public_async_methods(self):
        from typing import Protocol

        self.assertIn(Protocol, EmotionStateService.__bases__)
        public = [
            name
            for name in vars(EmotionStateService)
            if not name.startswith("_")
        ]
        self.assertTrue(public, "协议必须声明至少一个公开方法")
        import inspect

        for name in public:
            self.assertTrue(
                inspect.iscoroutinefunction(vars(EmotionStateService)[name]),
                f"{name} 必须是 async 方法",
            )

    def test_implementation_does_not_inherit_protocol(self):
        """继承协议会让宿主 provide() 判定「没有真正实现该方法」。"""
        self.assertNotIn(EmotionStateService, EmotionStateServiceImpl.__mro__)

    def test_type_stub_matches_protocol(self):
        stub = (ROOT / "contract" / "emotion-state" / "__init__.pyi").read_text(
            encoding="utf-8"
        )
        self.assertIn("get_affection", stub)
        self.assertIn("get_mood", stub)
        self.assertIn("class EmotionStateService(Protocol)", stub)


class TestEmotionStateServiceImpl(unittest.TestCase):

    def test_get_affection_returns_snapshot(self):
        state = EnhancedEmotionalState(user_key="u1")
        state.favor = 42
        state.intimacy = 17
        state.relationship_stage = "深化期"
        plugin = _make_plugin(states={"u1": state})
        service = EmotionStateServiceImpl(plugin)

        result = _run(service.get_affection("u1", group_id="g1"))

        self.assertEqual(result["affection_level"], 42)
        self.assertEqual(result["intimacy"], 17)
        self.assertEqual(result["stage"], "深化期")
        self.assertEqual(result["max_affection"], 100)

    def test_get_affection_unknown_user_returns_zero_snapshot(self):
        plugin = _make_plugin()
        service = EmotionStateServiceImpl(plugin)

        result = _run(service.get_affection("unknown"))

        self.assertEqual(result["affection_level"], 0)
        self.assertEqual(result["intimacy"], 0)

    def test_get_affection_empty_user_id_returns_empty_snapshot(self):
        plugin = _make_plugin()
        service = EmotionStateServiceImpl(plugin)

        self.assertEqual(_run(service.get_affection("")), {})

    def test_cache_failure_falls_back_to_state_manager(self):
        """缓存读失败不应让整次读取失败 —— 状态管理器仍能给出数据。"""
        class _BoomCache:
            async def get(self, key):
                raise RuntimeError("缓存炸了")

            async def set(self, key, value):
                raise RuntimeError("缓存炸了")

        state = EnhancedEmotionalState(user_key="u1")
        state.favor = 30
        plugin = _make_plugin(states={"u1": state})
        plugin.cache = _BoomCache()
        service = EmotionStateServiceImpl(plugin)

        result = _run(service.get_affection("u1"))
        self.assertEqual(result["affection_level"], 30)

    def test_get_affection_never_raises(self):
        """状态也读不到时降级成空快照，绝不把异常抛给调用方。"""

        class _BoomManager:
            async def get_user_state(self, user_key):
                raise RuntimeError("状态炸了")

            def resolve_user_key(self, user_input, session_based):
                return user_input

        plugin = _make_plugin()
        plugin.user_manager = _BoomManager()
        service = EmotionStateServiceImpl(plugin)

        result = _run(service.get_affection("u1"))
        self.assertEqual(result, {})

    def test_session_based_user_key_is_resolved(self):
        state = EnhancedEmotionalState(user_key="umo_u1")
        state.favor = 66
        plugin = _make_plugin(
            states={"umo_u1": state},
            index={"u1": "umo_u1"},
            session_based=True,
        )
        service = EmotionStateServiceImpl(plugin)

        result = _run(service.get_affection("u1"))
        self.assertEqual(result["affection_level"], 66)

    def test_get_mood_returns_snapshot(self):
        plugin = _make_plugin(mood=_FakeMood("喜悦", 0.42))
        service = EmotionStateServiceImpl(plugin)

        result = _run(service.get_mood(group_id="g1"))

        self.assertEqual(result["type"], "喜悦")
        self.assertAlmostEqual(result["intensity"], 0.42, places=3)
        self.assertTrue(result["description"])

    def test_get_mood_clamps_intensity(self):
        plugin = _make_plugin(mood=_FakeMood("愤怒", 3.5))
        service = EmotionStateServiceImpl(plugin)

        result = _run(service.get_mood())
        self.assertEqual(result["intensity"], 1.0)

    def test_get_mood_never_raises(self):
        def _boom():
            raise RuntimeError("心情炸了")

        plugin = _make_plugin()
        plugin.get_mood_sync = _boom
        service = EmotionStateServiceImpl(plugin)

        self.assertEqual(_run(service.get_mood()), {})


if __name__ == "__main__":
    unittest.main()
