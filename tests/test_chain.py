import asyncio
from types import SimpleNamespace

from gridflex.chain import snapshot


async def recorded(value):
    return value


def test_sdk_weight_mapping_is_serialized():
    graph = SimpleNamespace(block=73, name="GridFlex", neurons=[])
    client = SimpleNamespace(
        network="local",
        endpoint="ws://127.0.0.1:9944",
        subnets=SimpleNamespace(
            metagraph=lambda *args, **kwargs: recorded(graph),
            commit_reveal_enabled=lambda *args: recorded(False),
        ),
        weights=SimpleNamespace(weights=lambda *args, **kwargs: recorded({0: {1: 0.54, 2: 0.46}})),
        spec_version=lambda: recorded(501),
    )
    result = asyncio.run(snapshot(client, "localnet", 2))
    assert result["weights"] == [{"uid": 0, "weights": [[1, 0.54], [2, 0.46]]}]
