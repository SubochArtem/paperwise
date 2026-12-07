from typing import ClassVar

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.events import Consumer, Event, EventRegistry


class Pinged(Event):
    event_type: ClassVar[str] = "test.Pinged"


class PingedAgain(Event):
    event_type: ClassVar[str] = "test.Pinged"


async def noop(_: AsyncSession, __: Event) -> None:
    pass


def test_registry_returns_consumers_for_event_type() -> None:
    first = Consumer("a.on_pinged", Pinged, noop)
    second = Consumer("b.on_pinged", Pinged, noop)
    registry = EventRegistry([first, second])

    assert registry.consumers_for("test.Pinged") == [first, second]
    assert registry.consumers_for("test.Unknown") == []
    assert registry.get("b.on_pinged") is second


def test_registry_rejects_duplicate_consumer_name() -> None:
    registry = EventRegistry([Consumer("a.on_pinged", Pinged, noop)])

    with pytest.raises(ValueError, match="already registered"):
        registry.register(Consumer("a.on_pinged", Pinged, noop))


def test_registry_rejects_two_classes_with_same_event_type() -> None:
    registry = EventRegistry([Consumer("a.on_pinged", Pinged, noop)])

    with pytest.raises(ValueError, match=r"test\.Pinged"):
        registry.register(Consumer("b.on_pinged", PingedAgain, noop))


def test_event_round_trips_through_json() -> None:
    event = Pinged()

    assert Pinged.model_validate(event.model_dump(mode="json")) == event
