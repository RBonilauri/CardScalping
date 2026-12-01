from cardscalping.models import ProductSnapshot


def test_snapshot_key():
    assert ProductSnapshot("fnac", "123", "t", "u", None, True).key == "fnac__123"
