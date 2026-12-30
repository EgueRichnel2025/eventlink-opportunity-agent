"""Tests for the Dramatiq worker entry point and its registered actor surface."""

import sys
from importlib import import_module


def test_worker_entry_point_exports_every_declared_actor(monkeypatch) -> None:
    """Keep the worker's import surface aligned with all queue-consumed actors."""
    from opportunity_agent.messaging import actors, rabbitmq

    monkeypatch.setenv(
        "RABBITMQ_URL", "amqp://worker:placeholder@rabbit.example.test:5672/eventlink"
    )

    class FakeBroker:
        def __init__(self) -> None:
            self.declarations = []

        def declare_queue(self, queue_name: str, *, ensure: bool = False) -> None:
            self.declarations.append((queue_name, ensure))

    broker = FakeBroker()
    configured_settings = []

    def configure(settings):
        configured_settings.append(settings)
        return broker

    monkeypatch.setattr(rabbitmq, "configure_rabbitmq_broker", configure)
    sys.modules.pop("opportunity_agent.messaging.worker", None)

    worker = import_module("opportunity_agent.messaging.worker")

    assert len(configured_settings) == 1
    assert configured_settings[0].is_configured is True
    assert worker.broker is broker
    assert set(worker.__all__) == {"broker", *actors.__all__}
    for actor_name in actors.__all__:
        assert getattr(worker, actor_name) is getattr(actors, actor_name)

    actor_queues = {getattr(worker, actor_name).queue_name for actor_name in actors.__all__}
    assert actor_queues == {"source-connectors"}
    assert broker.declarations == [("source-connectors", True)]
