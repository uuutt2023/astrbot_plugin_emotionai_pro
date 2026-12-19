# tests/test_collab_emotion_provider.py
"""四插件记忆/情感协作（ADR-0001）—— EmotionAI Pro 侧回归测试

锁定的五件事：

1. 情感提供者在任何异常下都降级成 ``available=False``，绝不把异常抛给
   调用方（情感上下文是旁路信息，为它带崩主对话链路得不偿失）；
2. 正常路径发布的 ``EmotionContext`` 带齐 favor / intimacy / bias /
   recall_limit / per_user_limit；
3. 协作注册表是进程内单例，登记提供者后 ``has_emotion_provider()`` 为真；
4. 情感上下文能在事件总线上往返（publish → read）；
5. **存在权威记忆源时**本插件不再召回具体记忆，但关系轨迹照旧；
   不存在时行为与改动前完全一致。
"""
import asyncio
import os
import sys
import time
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tests.astrbot_stub  # noqa: F401  (注入 astrbot stub)
import tests.bootstrap  # noqa: F401

from astrbot.api.event import AstrMessageEvent  # noqa: E402
from astrbot.api.provider import ProviderRequest  # noqa: E402

from emotionai_pro.collab.memory_collab import (  # noqa: E402
    EmotionContext,
    get_collab,
    publish_emotion_context,
    read_emotion_context,
)
from emotionai_pro.core.collab.emotion_provider import EmotionProvider  # noqa: E402

from emotionai_pro.config import PluginConfig  # noqa: E402
from emotionai_pro.global_mood import GlobalMood  # noqa: E402
from emotionai_pro.main import EmotionAIProPlugin  # noqa: E402
from emotionai_pro.models import EmotionalMetrics, EnhancedEmotionalState  # noqa: E402


def _mood_with(**dims):
    """按 8 维情绪值构造心情（自动重算强度/主导）"""
    mood = GlobalMood(emotions=EmotionalMetrics(**dims))
    mood._recompute()
    return mood


class _Cache:
    """最小缓存桩"""

    def __init__(self):
        self.store = {}

    async def get(self, key):
        return self.store.get(key)

    async def set(self, key, value, ttl=None):
        self.store[key] = value


class _MemoryStub:
    """记忆系统桩：记录「具体记忆召回」是否真的发生过"""

    def __init__(self):
        self.recall_calls = 0
        self.relationship_calls = 0
        self.recent_calls = 0

    async def build_memory_context(self, **kwargs):
        self.recall_calls += 1
        return "【具体记忆召回】\n- 对方说过：测试内容"

    def get_relationship_context(self, user_key):
        self.relationship_calls += 1
        return "【长期关系发展轨迹】\n深度互动次数: 5"

    async def build_short_term_context(self, user_key, limit=3):
        self.recent_calls += 1
        return "对方说过：最近一次互动"


def _make_plugin(state=None, mood=None, memory=None, **cfg_over):
    """构造最小插件实例：够跑 EmotionProvider / _build_memory_context"""
    cfg = {"bot_name": "小助手", "session_gap_minutes": 60, "session_based": False}
    cfg.update(cfg_over)
    plugin = EmotionAIProPlugin.__new__(EmotionAIProPlugin)
    plugin.config = PluginConfig(**cfg)
    plugin._resolved_bot_name = "小助手"
    plugin._bot_name_resolved = True
    plugin._raw_config = None
    plugin.context = types.SimpleNamespace(get_config=lambda umo=None: None)
    plugin._mood_cache = mood if mood is not None else GlobalMood.default()
    plugin._mood_cache_time = time.time()
    plugin.cache = _Cache()

    async def _get_state(key):
        return state

    plugin.user_manager = types.SimpleNamespace(get_user_state=_get_state)
    plugin.memory_system = memory if memory is not None else _MemoryStub()
    plugin.attitude_manager = types.SimpleNamespace(
        get_tone_instruction=lambda st: "语气自然"
    )
    plugin.analyzer = types.SimpleNamespace(get_dominant_emotion=lambda st: "喜悦")
    plugin._collab_emotion_provider = None
    return plugin


def _make_event():
    event = AstrMessageEvent()
    event.send_streaming = lambda generator, use_fallback=False: None
    return event


class TestEmotionProviderResilience(unittest.TestCase):
    """任务1：任何异常都降级成 available=False，绝不抛异常"""

    def setUp(self):
        get_collab().reset()

    def tearDown(self):
        get_collab().reset()

    def test_state_manager_failure_is_swallowed(self):
        """状态管理器抛异常 → 返回不可用上下文，且不把异常抛出来"""
        plugin = _make_plugin()

        async def _boom(key):
            raise RuntimeError("状态管理器炸了")

        plugin.user_manager = types.SimpleNamespace(get_user_state=_boom)
        provider = EmotionProvider(plugin)

        ctx = asyncio.run(provider(_make_event()))

        self.assertFalse(ctx.available)
        self.assertTrue(ctx.note, "降级时必须写明原因")

    def test_missing_state_is_not_available(self):
        """取不到状态（既没缓存也没有管理器）→ 同样降级"""
        plugin = _make_plugin()
        plugin.user_manager = None
        provider = EmotionProvider(plugin)

        ctx = asyncio.run(provider(_make_event()))

        self.assertFalse(ctx.available)
        self.assertTrue(ctx.note)

    def test_mood_failure_does_not_break_the_context(self):
        """心情读不出来时，情感上下文照常可用（心情留空即可）"""
        plugin = _make_plugin(
            EnhancedEmotionalState(user_key="u1", favor=10, intimacy=5)
        )
        def _boom_mood():
            raise RuntimeError("心情炸了")

        plugin.get_mood_sync = _boom_mood
        provider = EmotionProvider(plugin)

        ctx = asyncio.run(provider(_make_event()))

        self.assertTrue(ctx.available)
        self.assertEqual(ctx.mood, "")


class TestEmotionProviderPayload(unittest.TestCase):
    """任务2：正常路径发布的上下文字段齐全"""

    def setUp(self):
        get_collab().reset()

    def tearDown(self):
        get_collab().reset()

    def test_context_carries_state_and_memory_policy(self):
        state = EnhancedEmotionalState(user_key="u1", favor=70, intimacy=40)
        state.relationship_stage = "深化期"
        plugin = _make_plugin(state, mood=_mood_with(joy=80))
        provider = EmotionProvider(plugin)

        ctx = asyncio.run(provider(_make_event()))

        self.assertTrue(ctx.available)
        self.assertEqual(ctx.favor, 70)
        self.assertEqual(ctx.intimacy, 40)
        self.assertEqual(ctx.stage, "深化期")
        self.assertEqual(ctx.mood, "喜悦")
        self.assertEqual(ctx.mood_valence, 1)
        # 记忆管理三参数只是**建议值**，但必须真的被带上
        self.assertEqual(ctx.bias, "positive")
        self.assertGreater(ctx.recall_limit, 0)
        self.assertGreater(ctx.per_user_limit, 0)
        self.assertIsInstance(ctx.write_threshold_delta, int)

    def test_disabled_switch_turns_provider_off(self):
        """collab.enabled=false → 提供者自报未启用"""
        plugin = _make_plugin(
            EnhancedEmotionalState(user_key="u1", favor=10, intimacy=5),
            collab={"enabled": False},
        )
        provider = EmotionProvider(plugin)

        self.assertFalse(provider.enabled())

    def test_enabled_switch_defaults_to_true(self):
        plugin = _make_plugin()
        provider = EmotionProvider(plugin)

        self.assertTrue(provider.enabled())


class TestCollabRegistry(unittest.TestCase):
    """任务3：协作注册表是进程内单例，登记后可被查到"""

    def setUp(self):
        get_collab().reset()

    def tearDown(self):
        get_collab().reset()

    def test_get_collab_is_process_wide_singleton(self):
        self.assertIs(get_collab(), get_collab())

    def test_register_provider_is_visible_on_registry(self):
        plugin = _make_plugin()
        provider = EmotionProvider(plugin)

        self.assertFalse(get_collab().has_emotion_provider())
        get_collab().register_emotion_provider(provider)

        self.assertTrue(get_collab().has_emotion_provider())
        self.assertIs(get_collab().get_emotion_provider(), provider)


class TestEmotionContextBus(unittest.TestCase):
    """任务4：情感上下文在事件总线上往返"""

    def test_publish_and_read_round_trip(self):
        event = _make_event()
        ctx = EmotionContext(
            available=True, favor=12, intimacy=3, stage="初识期", mood="喜悦"
        )

        publish_emotion_context(event, ctx)
        got = read_emotion_context(event)

        self.assertIsNotNone(got)
        self.assertTrue(got.available)
        self.assertEqual(got.favor, 12)
        self.assertEqual(got.intimacy, 3)
        self.assertEqual(got.stage, "初识期")
        self.assertEqual(got.mood, "喜悦")

    def test_read_returns_none_without_publish(self):
        self.assertIsNone(read_emotion_context(_make_event()))

    def test_injection_hook_publishes_context(self):
        """注入钩子跑一轮后，事件总线与请求标记都要到位"""
        get_collab().reset()
        try:
            state = EnhancedEmotionalState(user_key="u1", favor=33, intimacy=8)
            plugin = _make_plugin(state, mood=_mood_with(joy=60))
            plugin._init_collab_emotion_provider()

            event = _make_event()
            req = ProviderRequest()
            asyncio.run(plugin.inject_enhanced_context(event, req))

            ctx = read_emotion_context(event)
            self.assertIsNotNone(ctx, "钩子没有发布情感上下文")
            self.assertTrue(ctx.available)
            self.assertEqual(ctx.favor, 33)
            self.assertTrue(
                getattr(req, "_collab_emotion_injected", False),
                "请求级标记没有打上",
            )
        finally:
            get_collab().reset()


class TestMemoryAuthoritySwitch(unittest.TestCase):
    """任务5：权威记忆源存在时停止自行召回具体记忆"""

    def setUp(self):
        get_collab().reset()

    def tearDown(self):
        get_collab().reset()

    @staticmethod
    def _build(plugin, state, **kwargs):
        return asyncio.run(
            plugin._build_memory_context(_make_event(), state, **kwargs)
        )

    def test_without_authority_recall_is_unchanged(self):
        """没有权威记忆源：行为与改动前完全一致（自己做记忆召回）"""
        memory = _MemoryStub()
        state = EnhancedEmotionalState(user_key="u1", favor=20, intimacy=10)
        plugin = _make_plugin(state, memory=memory)

        text = self._build(plugin, state)

        self.assertEqual(memory.recall_calls, 1, "没有权威源时应当照旧召回")
        self.assertIn("具体记忆召回", text)

    def test_with_authority_recall_is_skipped(self):
        """有权威记忆源：不再召回具体记忆，但关系轨迹照旧注入"""
        memory = _MemoryStub()
        state = EnhancedEmotionalState(user_key="u1", favor=20, intimacy=10)
        plugin = _make_plugin(state, memory=memory)
        get_collab().register_memory_service(object())

        text = self._build(plugin, state)

        self.assertEqual(memory.recall_calls, 0, "有权威源时不应再召回具体记忆")
        self.assertNotIn("具体记忆召回", text)
        self.assertIn("长期关系发展轨迹", text)
        self.assertEqual(memory.relationship_calls, 1)

    def test_with_authority_recent_trail_is_kept(self):
        """有权威源时最近互动回顾仍然注入（它属于关系轨迹）"""
        memory = _MemoryStub()
        state = EnhancedEmotionalState(user_key="u1", favor=20, intimacy=10)
        plugin = _make_plugin(state, memory=memory)
        get_collab().register_memory_service(object())

        text = self._build(plugin, state, include_recent=True)

        self.assertEqual(memory.recall_calls, 0)
        self.assertEqual(memory.recent_calls, 1)
        self.assertIn("最近互动回顾", text)
        self.assertIn("长期关系发展轨迹", text)


class TestCollabSwitchBehaviour(unittest.TestCase):
    """协作总开关：关掉后完全退回单插件行为"""

    def setUp(self):
        get_collab().reset()

    def tearDown(self):
        get_collab().reset()

    def test_disabled_plugin_keeps_its_own_recall(self):
        """collab.enabled=false → 即便记忆层在运行，EA 仍照旧自己召回"""
        memory = _MemoryStub()
        state = EnhancedEmotionalState(user_key="u1", favor=20, intimacy=10)
        plugin = _make_plugin(
            state, memory=memory, collab={"enabled": False},
        )
        get_collab().register_memory_service(object())

        text = asyncio.run(
            plugin._build_memory_context(_make_event(), state)
        )

        self.assertEqual(memory.recall_calls, 1)
        self.assertIn("具体记忆召回", text)

    def test_disabled_plugin_is_not_registered(self):
        """collab.enabled=false → 不向注册表登记情感提供者"""
        plugin = _make_plugin(
            EnhancedEmotionalState(user_key="u1", favor=20, intimacy=10),
            collab={"enabled": False},
        )
        plugin._init_collab_emotion_provider()

        self.assertIsNone(plugin._collab_emotion_provider)
        self.assertFalse(get_collab().has_emotion_provider())

    def test_publish_context_off_keeps_provider_registered(self):
        """publish_context=false → 仍可被拉取，只是不再往事件总线推送"""
        plugin = _make_plugin(
            EnhancedEmotionalState(user_key="u1", favor=20, intimacy=10),
            collab={"publish_context": False},
        )
        plugin._init_collab_emotion_provider()

        self.assertIsNotNone(plugin._collab_emotion_provider)
        self.assertTrue(get_collab().has_emotion_provider())

        event = _make_event()
        req = ProviderRequest()
        asyncio.run(plugin.inject_enhanced_context(event, req))

        self.assertIsNone(read_emotion_context(event))
        self.assertFalse(getattr(req, "_collab_emotion_injected", False))


if __name__ == "__main__":
    unittest.main()