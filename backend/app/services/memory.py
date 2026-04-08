"""
对话记忆服务 - 替代OpenClaw/Mastra
自动管理会话历史，实现自我迭代
"""
import os
import json
from typing import List, Dict, Optional
from app.services.database import get_conversations, save_conversation


class ConversationMemory:
    """对话记忆 - 自动管理会话历史"""

    def __init__(self, max_history: int = 10):
        self.max_history = max_history  # 保留最近N轮对话

    def get_history(self, session_id: str) -> List[Dict]:
        """获取会话历史"""
        if not session_id:
            return []
        conversations = get_conversations(session_id=session_id, limit=self.max_history)
        # 按时间正序（ oldest first）
        return list(reversed(conversations))

    def build_context(self, session_id: str, current_message: str) -> str:
        """
        构建带历史上下文的prompt
        """
        history = self.get_history(session_id)

        if not history:
            return current_message

        # 构建对话历史
        history_text = "\n\n=== 对话历史 ===\n"
        for conv in history:
            history_text += f"用户: {conv.get('user_message', '')}\n"
            history_text += f"AI: {conv.get('ai_response', '')}\n"

        history_text += f"\n=== 当前对话 ===\n用户: {current_message}\nAI:"

        return history_text

    def format_for_prompt(self, session_id: str) -> str:
        """格式化历史为prompt片段"""
        history = self.get_history(session_id)

        if not history:
            return ""

        # 只保留最近几轮的摘要
        recent = history[-self.max_history:]
        lines = ["## 对话历史"]
        for conv in recent:
            lines.append(f"用户: {conv.get('user_message', '')}")
            # AI回复太长则截断
            ai_resp = conv.get('ai_response', '')
            if len(ai_resp) > 200:
                ai_resp = ai_resp[:200] + "..."
            lines.append(f"AI: {ai_resp}")
            lines.append("")

        return "\n".join(lines)


# 全局实例
memory = ConversationMemory(max_history=10)


def get_conversation_context(session_id: str, user_message: str) -> str:
    """获取带上下文的用户消息"""
    return memory.build_context(session_id, user_message)


def get_history_prompt(session_id: str) -> str:
    """获取历史片段用于prompt"""
    return memory.format_for_prompt(session_id)