"""Bounded multi-turn session context for follow-up questions (Task N)."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class SessionContext:
    """Stores strictly non-PII active analytical scope for conversational follow-ups."""

    last_city: str | None = None
    last_day_night: str | None = None
    last_tool_id: str | None = None
    last_metric: str | None = None
    history: list[dict[str, str]] = field(default_factory=list)
    max_turns: int = 8

    def record_turn(self, question: str, tool_id: str | None, city: str | None, day_night: str | None, metric: str | None = None) -> None:
        if city:
            self.last_city = city
        if day_night:
            self.last_day_night = day_night
        if tool_id:
            self.last_tool_id = tool_id
        if metric:
            self.last_metric = metric
        self.history.append({"q": question[:200], "tool": tool_id or "none", "city": city or ""})
        if len(self.history) > self.max_turns:
            self.history = self.history[-self.max_turns :]

    def reset(self) -> None:
        self.last_city = None
        self.last_day_night = None
        self.last_tool_id = None
        self.last_metric = None
        self.history.clear()
