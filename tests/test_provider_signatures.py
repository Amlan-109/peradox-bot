"""Guards against provider.send signature drift breaking dispatch."""

from __future__ import annotations

import inspect

import pytest

from peradox.services.messaging import (
    PlaywrightMessagingProvider,
    SandboxMessagingProvider,
    TwilioMessagingProvider,
    WebhookMessagingProvider,
)

REQUIRED = {"recipient", "body", "channel", "proxy", "locale", "locale_mode", "transport"}


@pytest.mark.parametrize(
    "cls",
    [
        SandboxMessagingProvider,
        TwilioMessagingProvider,
        WebhookMessagingProvider,
        PlaywrightMessagingProvider,
    ],
)
def test_send_accepts_dispatch_kwargs(cls):
    params = set(inspect.signature(cls.send).parameters)
    assert REQUIRED <= params, f"{cls.__name__}.send is missing {REQUIRED - params}"