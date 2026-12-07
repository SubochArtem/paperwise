from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, ClassVar
from uuid import UUID, uuid7

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession


class Event(BaseModel):
    model_config = ConfigDict(frozen=True)

    # Stored in the outbox; must stay stable across renames of the class.
    event_type: ClassVar[str]

    event_id: UUID = Field(default_factory=uuid7)
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


type EventHandler[E: Event] = Callable[[AsyncSession, E], Awaitable[None]]
type GiveUpHandler[E: Event] = Callable[[AsyncSession, E, Exception], Awaitable[None]]


@dataclass(frozen=True)
class Consumer[E: Event]:
    name: str
    event: type[E]
    handler: EventHandler[E]
    # Runs in a fresh transaction once all retries of `handler` have failed.
    on_give_up: GiveUpHandler[E] | None = None


class EventRegistry:
    def __init__(self, consumers: Iterable[Consumer[Any]] = ()) -> None:
        self._by_name: dict[str, Consumer[Any]] = {}
        self._by_event_type: dict[str, list[Consumer[Any]]] = {}
        self._event_classes: dict[str, type[Event]] = {}
        for consumer in consumers:
            self.register(consumer)

    def register(self, consumer: Consumer[Any]) -> None:
        if consumer.name in self._by_name:
            raise ValueError(f"Consumer {consumer.name!r} is already registered")
        event_type = consumer.event.event_type
        known = self._event_classes.setdefault(event_type, consumer.event)
        if known is not consumer.event:
            raise ValueError(f"Event type {event_type!r} is used by {known} and {consumer.event}")
        self._by_name[consumer.name] = consumer
        self._by_event_type.setdefault(event_type, []).append(consumer)

    def get(self, name: str) -> Consumer[Any]:
        return self._by_name[name]

    def consumers_for(self, event_type: str) -> list[Consumer[Any]]:
        return list(self._by_event_type.get(event_type, []))
