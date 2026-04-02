from __future__ import annotations

from app.core.models import ChatExtractionResult, MentionResult


class ChatExtractor:
    def extract(
        self,
        lines: list[str],
        mention_result: MentionResult,
        max_context_lines: int,
    ) -> ChatExtractionResult:
        if not lines:
            return ChatExtractionResult(trigger_message=None, context_lines=[])

        context_count = max(5, min(max_context_lines, 8))
        context_lines = lines[-context_count:]

        if not mention_result.matched or not mention_result.trigger_line:
            return ChatExtractionResult(trigger_message=None, context_lines=context_lines)

        trigger_line = mention_result.trigger_line
        if trigger_line in context_lines:
            return ChatExtractionResult(
                trigger_message=trigger_line,
                context_lines=context_lines,
            )

        extended_context = lines[-(context_count + 1) :]
        return ChatExtractionResult(
            trigger_message=trigger_line,
            context_lines=extended_context,
        )
