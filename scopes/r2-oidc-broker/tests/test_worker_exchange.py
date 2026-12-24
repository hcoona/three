"""BRK-001/002/004: initial version state, exchange baseline and local signing."""

from pathlib import Path

import pytest

from repo.tests.worker_models import Action, Search, check_preset, check_sources

OWNER = Path(__file__).resolve().parents[1]
IMPORTS = (OWNER.parent / "cloudflare-worker-deployer",)
PRESETS: dict[str, tuple[str, Search | Action | str]] = {
    "ExactActionAtL0": ("ExchangeContract", "NeverIssued"),
    "ExactActionAtPort": ("BrokerExchangeProtocol", Search(4, 1)),
    "Exchange": ("BrokerExchangeProtocol", Search(7326)),
    "ExchangeCompletion": ("BrokerExchangeProtocol", Search(49, 1)),
    "ExchangeMixed": ("BrokerExchangeProtocol", Search(1708)),
    "ExchangeSystem": ("ExchangeContract", Search(5472)),
    "ExpandedScope": ("ExchangeControlChecks", "ScopedIssuance"),
    "HeldSessionExpiry": ("ExchangeControlChecks", "NoHeldExpiry"),
    "LocalBroaden": ("ExchangeLocalChecks", "LocalAuthority"),
    "LocalClock": (
        "ExchangeLocalChecks",
        Action("RefinesExchange", "ExchangeContract"),
    ),
    "LocalCompletion": ("ExchangeLocalSigning", Search(64, 1)),
    "LocalExpired": ("ExchangeLocalChecks", "NoExpiredLoss"),
    "LocalLate": ("ExchangeLocalChecks", "NoLateFinishDelivered"),
    "LocalOverlap": ("ExchangeLocalSigning", Search(3708)),
    "LocalRebase": ("ExchangeLocalChecks", "LocalAuthority"),
    "LocalRestricted": ("ExchangeLocalSigning", Search(4, 1)),
    "LocalSigning": ("ExchangeLocalSigning", Search(1180)),
    "LocalStale": ("ExchangeLocalChecks", "ScopedIssuance"),
    "LocalUnsigned": ("ExchangeLocalChecks", "LocalAuthority"),
    "MintAfterTokenExpiry": ("ExchangeControlChecks", "NoLateMint"),
    "ParentExposure": ("ExchangeControlChecks", "PrivateParent"),
    "ParentPresets": ("ExchangePolicyChecks", Search(1024)),
    "PermissionPresets": ("ExchangePolicyChecks", Search(1024)),
    "PublisherAdmission": ("ExchangePolicyChecks", Search(768)),
    "RestrictedParent": ("BrokerExchangeProtocol", Search(2440)),
    "StaleIdentity": ("ExchangeControlChecks", "ScopedIssuance"),
}


def test_exchange_inputs(tmp_path: Path) -> None:
    assert len(PRESETS) == 26
    assert PRESETS.keys() | {"Broker"} == {
        path.stem for path in (OWNER / "verification").glob("*.cfg")
    }
    check_sources(OWNER, tmp_path / "sources", IMPORTS)


@pytest.mark.tlc
@pytest.mark.parametrize("config", PRESETS)
def test_worker_exchange(config: str, tmp_path: Path) -> None:
    model, expected = PRESETS[config]
    check_preset(OWNER, tmp_path, (), model, config, expected)


@pytest.mark.tlc
def test_version_port(tmp_path: Path) -> None:
    check_preset(OWNER, tmp_path, IMPORTS, "BrokerVersions", "Broker", Search(770))
