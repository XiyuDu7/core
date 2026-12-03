"""Tests for how the Transmission coordinator picks up external changes (QS1)."""

from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
import pytest
from transmission_rpc.session import Session

from homeassistant.components.transmission.const import DEFAULT_SCAN_INTERVAL
from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant

from . import setup_integration

from tests.common import MockConfigEntry, async_fire_time_changed

DOWNLOAD_SPEED_LIMIT_ENTITY_ID = "number.transmission_download_speed_limit"
LIMIT_DOWNLOAD_SPEED_ENTITY_ID = "switch.transmission_download_speed_limit_enabled"
UPLOAD_SPEED_LIMIT_ENTITY_ID = "number.transmission_upload_speed_limit"
LIMIT_UPLOAD_SPEED_ENTITY_ID = "switch.transmission_upload_speed_limit_enabled"
QS1_TOLERANCE = 2
RPC_CALLS_PER_POLL = ["session_stats", "get_torrents", "get_session", "free_space"]


@pytest.mark.parametrize(
    ("entity_id", "field", "new_value", "state_before", "state_after"),
    [
        pytest.param(
            DOWNLOAD_SPEED_LIMIT_ENTITY_ID,
            "speed-limit-down",
            500,
            "1000",
            "500",
            id="download_limit_value",
        ),
        pytest.param(
            LIMIT_DOWNLOAD_SPEED_ENTITY_ID,
            "speed-limit-down-enabled",
            True,
            STATE_OFF,
            STATE_ON,
            id="download_limit_enabled",
        ),
        pytest.param(
            UPLOAD_SPEED_LIMIT_ENTITY_ID,
            "speed-limit-up",
            200,
            "1000",
            "200",
            id="upload_limit_value",
        ),
        pytest.param(
            LIMIT_UPLOAD_SPEED_ENTITY_ID,
            "speed-limit-up-enabled",
            True,
            STATE_OFF,
            STATE_ON,
            id="upload_limit_enabled",
        ),
    ],
)
async def test_external_change_appears_after_one_poll(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_transmission_client: AsyncMock,
    mock_config_entry: MockConfigEntry,
    entity_id: str,
    field: str,
    new_value: int | bool,
    state_before: str,
    state_after: str,
) -> None:
    """Test a change made outside HA shows up after one scan interval."""
    client = mock_transmission_client.return_value
    session_fields = {
        "alt-speed-enabled": False,
        "download-dir": "/downloads",
        "speed-limit-down": 1000,
        "speed-limit-down-enabled": False,
        "speed-limit-up": 1000,
        "speed-limit-up-enabled": False,
    }
    client.get_session.side_effect = lambda: Session(fields=dict(session_fields))

    await setup_integration(hass, mock_config_entry)
    assert hass.states.get(entity_id).state == state_before

    # Simulates the user changing the setting in the Transmission Web UI.
    session_fields[field] = new_value
    client.reset_mock()

    # Polls are scheduled on a jittered second, so check 2 s either side.
    freezer.tick(DEFAULT_SCAN_INTERVAL - QS1_TOLERANCE)
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get(entity_id).state == state_before

    freezer.tick(2 * QS1_TOLERANCE)
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get(entity_id).state == state_after

    # Same RPC calls per poll as the GA2 baseline, and no writes.
    assert sorted(name for name, _, _ in client.mock_calls) == sorted(
        RPC_CALLS_PER_POLL
    )
