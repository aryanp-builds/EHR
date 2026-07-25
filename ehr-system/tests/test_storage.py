"""Tests for the off-chain IPFS storage and one-time URL modules.

These use a temporary local fallback store so they run without a live IPFS
daemon; when a daemon is present the same client talks to it over the RPC API.
"""
import pytest

from ehr.storage.ipfs import IpfsStore
from ehr.storage.onetime_url import OneTimeUrlService


@pytest.fixture
def store(tmp_path):
    # Force the offline fallback for deterministic tests.
    s = IpfsStore(fallback_dir=tmp_path / "ipfs")
    s._online = False
    return s


def test_add_and_cat_roundtrip(store):
    data = b"encrypted-ehr-blob-\x00\x01\x02"
    cid = store.add_bytes(data)
    assert cid and store.cat(cid) == data


def test_content_addressing_is_deterministic(store):
    a = store.add_bytes(b"same-content")
    b = store.add_bytes(b"same-content")
    assert a == b                      # identical content -> identical CID
    assert a != store.add_bytes(b"different")


def test_json_roundtrip(store):
    obj = {"cid_meta": "x", "policy": "(Doctor or Nurse) and Floor:3"}
    cid = store.add_json(obj)
    assert store.cat_json(cid) == obj


def test_missing_cid_raises(store):
    with pytest.raises(FileNotFoundError):
        store.cat("bafyl-nonexistent")


def test_one_time_url_resolves_once():
    svc = OneTimeUrlService()
    url = svc.issue("bafylCID123")
    assert svc.resolve(url) == "bafylCID123"    # first use works
    assert svc.resolve(url) is None             # second use is dead


def test_one_time_url_unknown_token():
    svc = OneTimeUrlService()
    assert svc.resolve("https://1ty.me/bogus") is None
