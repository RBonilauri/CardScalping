import pytest

from cardscalping.firebase_publisher import FirestorePublisher
from cardscalping.publisher import ConsolePublisher
from cardscalping.runner import make_publisher


def test_default_is_console():
    assert isinstance(make_publisher({}), ConsolePublisher)
    assert isinstance(make_publisher({"CARDSCALPING_PUBLISHER": "console"}), ConsolePublisher)


def test_firebase_uses_factory_with_key_path():
    seen = []

    def factory(path):
        seen.append(path)
        return object()

    pub = make_publisher(
        {"CARDSCALPING_PUBLISHER": "firebase", "CARDSCALPING_FIREBASE_KEY": "/k/key.json"},
        gateway_factory=factory,
    )
    assert isinstance(pub, FirestorePublisher)
    assert seen == ["/k/key.json"]


def test_firebase_without_key_exits():
    with pytest.raises(SystemExit) as exc:
        make_publisher({"CARDSCALPING_PUBLISHER": "firebase"})
    assert "CARDSCALPING_FIREBASE_KEY" in str(exc.value)


def test_unknown_publisher_exits():
    with pytest.raises(SystemExit):
        make_publisher({"CARDSCALPING_PUBLISHER": "mail"})
