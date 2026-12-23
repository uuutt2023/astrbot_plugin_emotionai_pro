from typing import Protocol, TypedDict

class AffectionSnapshot(TypedDict, total=False):
    """某个用户的好感度快照。"""

    affection_level: int
    """好感度分值（取值范围由本插件的好感度上下界决定，默认 -100 ~ 100）。"""

    max_affection: int
    """好感度上限（默认 100）。"""

    intimacy: int
    """亲密度（默认 0 ~ 100）。"""

    stage: str
    """关系阶段显示名，例如「深化期」。"""


class MoodSnapshot(TypedDict, total=False):
    """Bot 当前心情快照。"""

    type: str
    """主导情绪名称，例如「中立」「喜悦」。"""

    intensity: float
    """情绪强度，0 ~ 1。"""

    description: str
    """心情描述文案，与本插件 /心情 命令展示的是同一套措辞。"""


class EmotionStateService(Protocol):
    """本插件对外提供的情绪 / 好感度只读服务。"""

    async def get_affection(
        self, user_id: str, *, group_id: str = ""
    ) -> AffectionSnapshot:
        """返回该用户当前的好感度快照。

        user_id 为发送者 ID；group_id 为会话 ID（群聊时为群 ID，私聊时留空），
        开启「会话独立情感」时用它定位会话。返回的键都是 JSON 兼容数据。
        用户不存在时返回好感度为 0 的初始快照。
        """
        ...

    async def get_mood(self, *, group_id: str = "") -> MoodSnapshot:
        """返回 Bot 当前的心情快照。

        心情是全局状态，group_id 仅用于调用方标注来源，不参与筛选。
        """
        ...
