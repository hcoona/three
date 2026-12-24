"""FED-001: update and exchange through one delayed serving edge."""

from pathlib import Path

import pytest

from repo.tests.worker_models import Action, Search, check_preset, check_sources

OWNER = Path(__file__).resolve().parents[1]
IMPORTS = (
    OWNER.parent / "cloudflare-worker-deployer",
    OWNER.parent / "r2-oidc-broker",
)
PRESETS: dict[str, tuple[str, Search | Action | str]] = {
    "DelayedRouteAfterRestore": (
        "FederationRouteWitness",
        Action("NoDispatchAfterDelayedRoute"),
    ),
    "FederatedProtocol": ("FederationProtocol", Search(15496)),
    "FederatedSystem": ("FederationContract", Search(6644)),
    "FederatedWorkers": ("WorkerFederation", Search(27192)),
    "InitialFederationWitness": ("FederationChecks", "NoInitialDelivery"),
    "LateMintAfterRestore": ("FederationChecks", "NoLateDelivery"),
    "LocalFederation": ("LocalSigningFederation", Search(29952)),
    "LocalHeld": ("LocalSigningFederation", "RollbackRevokes"),
    "LocalRestore": ("LocalSigningFederation", "NoLateDelivery"),
    "OldGrantAfterRestore": ("FederationChecks", "RollbackRevokes"),
    "PhantomBootstrap": ("FederationContractChecks", "NoPhantomBootstrap"),
    "WrongRouteLocally": ("FederationChecks", Search(30072)),
    "WrongServingPolicy": (
        "FederationChecks",
        Action("RefinesSystem", "FederationContract"),
    ),
}


def test_federation_inputs(tmp_path: Path) -> None:
    assert len(PRESETS) == 13
    assert PRESETS.keys() | {"ObservedRows", "HandoffReplay"} == {
        path.stem for path in (OWNER / "verification").glob("*.cfg")
    }
    check_sources(OWNER, tmp_path / "sources", IMPORTS)


@pytest.mark.tlc
@pytest.mark.parametrize("config", PRESETS)
def test_worker_federation(config: str, tmp_path: Path) -> None:
    model, expected = PRESETS[config]
    workers = 4 if config in {"FederatedWorkers", "LocalFederation"} else 1
    log = check_preset(
        OWNER, tmp_path, IMPORTS, model, config, expected, workers=workers
    )
    if config == "WrongServingPolicy":
        last = log.split("\nState ")[-1]
        assert 'pin |-> "r1"' in last and 'phase |-> "received"' in last
        assert 'selected |-> "v1"' in last
        assert (
            'revision |-> "base"'
            in last.split("edge = ", 1)[1].split("pendingRoutes")[0]
        )
