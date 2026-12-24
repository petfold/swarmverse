"""The package and the three libraries it stands on, importable together."""

import tomllib
from importlib import metadata
from pathlib import Path

import swarmverse

ROOT = Path(__file__).resolve().parent.parent


def test_the_version_is_written_once_in_each_place_and_agrees() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert swarmverse.__version__ == project["version"]


def test_ucomm_recordstore_and_ontodag_import_together() -> None:
    from ontodag.eager import EagerOntoDAG
    from recordstore import MemoryBytesStore, RecordStore
    from ucomm.store import RecordStoreAuthorLog

    def empty_root() -> str:
        root: str = EagerOntoDAG(RecordStore(MemoryBytesStore())).commit()
        return root

    assert len(bytes.fromhex(empty_root())) == 32
    assert empty_root() == empty_root()
    assert RecordStoreAuthorLog is not None


def test_ucomm_signs_with_swarmfs_and_takes_one_spelling() -> None:
    """The ucomm this package needs: the one on PyPI (0.0.1) signs with
    swarm-bee and reads a signature in several spellings."""
    from swarmfs.signer import Signer, is_canonical
    from ucomm.envelope import Envelope, EventKind
    from ucomm.signing import address_of, sign_envelope, verify_envelope

    key = Signer(bytes.fromhex("11" * 32))
    env = sign_envelope(
        Envelope(channel="c", author=address_of(key), seq=1, kind=EventKind.CONTROL), key
    )
    assert verify_envelope(env)
    assert is_canonical(bytes.fromhex(env.sig))
    high_v = env.sig[:-2] + f"{int(env.sig[-2:], 16) - 27:02x}"      # v as 0 or 1
    assert not verify_envelope(Envelope(**{**env.__dict__, "sig": high_v}))


def test_the_libraries_are_new_enough() -> None:
    def at_least(name: str, floor: tuple[int, ...]) -> bool:
        parts = tuple(int(p) for p in metadata.version(name).split(".")[:3])
        return parts >= floor

    assert at_least("ontodag", (0, 35, 1))
    assert at_least("recordstore", (0, 26, 0))
    assert at_least("swarmfs", (0, 16, 0))
