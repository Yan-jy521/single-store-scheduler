import pytest

from app.core.security import generate_token, hash_secret, hash_token, verify_secret


@pytest.mark.parametrize("password", ["alpha-123", "汉字密码!", "x" * 128])
def test_hash_round_trip_and_wrong_secret(password):
    digest = hash_secret(password)
    assert digest != password
    assert verify_secret(password, digest)
    assert not verify_secret("wrong", digest)


def test_tokens_are_random_and_only_their_digest_is_stored():
    first = generate_token()
    second = generate_token()
    assert first != second
    assert len(first) >= 43
    assert len(hash_token(first)) == 64
    assert hash_token(first) != first
    assert hash_token(first) == hash_token(first)
