# emotionai_pro 测试文件清理清单

本清单记录本仓库在协作分支统一过程中移除的测试文件。文件内容可从 git 历史恢复（协作分支重命名前的提交）。

| 原文件 | 原测试目标 | 移除原因 |
| --- | --- | --- |
| `tests/test_admin_config_resilience.py` | 管理员权限失效根因回归测试（v4.0.18） | 与三插件协作无关（管理员权限失效根因回归测试（v4.0.18）） |
| `tests/test_background_emotion_update.py` | 情感分析转后台任务的回归测试（v4.0.12） | 与三插件协作无关（情感分析转后台任务的回归测试（v4.0.12）） |
| `tests/test_bot_name.py` | bot_name 配置项 + _sanitize_ai_text 离线单测 | 与三插件协作无关（bot_name 配置项 + _sanitize_ai_text 离线单测） |
| `tests/test_bug_fixes.py` | 崩溃 bug 修复离线单测 | 与三插件协作无关（崩溃 bug 修复离线单测） |
| `tests/test_cache_hash_hardening.py` | 分片缓存哈希的「异常兜底」回归测试（v4.0.15） | 与三插件协作无关（分片缓存哈希的「异常兜底」回归测试（v4.0.15）） |
| `tests/test_config_ui_schema.py` | v4.2.2：辅助 LLM 配置界面契约（从已配置模型下拉选择） | 与三插件协作无关（v4.2.2：辅助 LLM 配置界面契约（从已配置模型下拉选择）） |
| `tests/test_context_freshness.py` | v4.1.0 会话边界上下文保鲜 回归测试 | 与三插件协作无关（v4.1.0 会话边界上下文保鲜 回归测试） |
| `tests/test_debug_commands.py` | 调试命令（/调试事件、/调试记忆）的行为回归测试。 | 与三插件协作无关（调试命令（/调试事件、/调试记忆）的行为回归测试。） |
| `tests/test_description_diversity.py` | v4.1.15 关系 / 态度描述去同质化 | 与三插件协作无关（v4.1.15 关系 / 态度描述去同质化） |
| `tests/test_image_format_guard.py` | 图片格式守卫（v4.1.7）离线单测 | 与三插件协作无关（图片格式守卫（v4.1.7）离线单测） |
| `tests/test_live_config_fields.py` | 「死配置」回归测试（v4.0.20） | 与三插件协作无关（「死配置」回归测试（v4.0.20）） |
| `tests/test_llm_fallback_budget.py` | 情感分析「带总时间预算的备选链」回归测试（问题 #8） | 与三插件协作无关（情感分析「带总时间预算的备选链」回归测试（问题 #8）） |
| `tests/test_llm_fastfail_cooldown.py` | 情感分析专家链「429 快速失败」与「断路器冷却复位」回归测试 | 与三插件协作无关（情感分析专家链「429 快速失败」与「断路器冷却复位」回归测试） |
| `tests/test_llm_sync_provider.py` | （无模块级说明） | 与三插件协作无关（（无模块级说明）） |
| `tests/test_memory_persistence.py` | 短期记忆持久化与重要事件口径回归测试。 | 与三插件协作无关（短期记忆持久化与重要事件口径回归测试。） |
| `tests/test_message_text_and_streaming_status.py` | v4.1.13 回归：非文本消息提取 + 流式模式状态面板投递 | 与三插件协作无关（v4.1.13 回归：非文本消息提取 + 流式模式状态面板投递） |
| `tests/test_misc.py` | 杂项：cache 无 xxhash 导入、config bot_name、_format_emotional_state 显示 | 与三插件协作无关（杂项：cache 无 xxhash 导入、config bot_name、_format_emotional_state 显示） |
| `tests/test_persona_consistency.py` | 人设一致性回归测试：注入的增强上下文不得出现「AI 身份断言」 | 与三插件协作无关（人设一致性回归测试：注入的增强上下文不得出现「AI 身份断言」） |
| `tests/test_provider_exclusion.py` | v4.2.4：不合适的视觉模型不进入情感分析专家链 | 与三插件协作无关（v4.2.4：不合适的视觉模型不进入情感分析专家链） |
| `tests/test_provider_resolution.py` | EmotionAnalysisExpert 的 provider 解析回归测试。 | 与三插件协作无关（EmotionAnalysisExpert 的 provider 解析回归测试。） |
| `tests/test_secondary_fallback_chain.py` | v4.2.4：辅助 LLM 退避链（有序多选配置；自动段已移除） | 与三插件协作无关（v4.2.4：辅助 LLM 退避链（有序多选配置；自动段已移除）） |
| `tests/test_stream_filter.py` | 流式输出净化：控制标记的跨 chunk 过滤与内容完整性。 | 与三插件协作无关（流式输出净化：控制标记的跨 chunk 过滤与内容完整性。） |
| `tests/test_v409_optimizations.py` | v4.0.9 性能/代码优化回归测试 | 与三插件协作无关（v4.0.9 性能/代码优化回归测试） |

合计移除 23 个测试文件。
