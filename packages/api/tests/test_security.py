import uuid
from datetime import timedelta

import jwt
import pytest

from shared.security import (
    create_token,
    decode_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)

SECRET = "test-secret-not-for-production-padded-to-32-bytes"


class TestPasswordHashing:
    def test_hash_then_verify_succeeds(self) -> None:
        hashed = hash_password("s3cure-pw")
        assert verify_password("s3cure-pw", hashed) is True

    def test_verify_wrong_password_fails(self) -> None:
        hashed = hash_password("s3cure-pw")
        assert verify_password("wrong", hashed) is False

    def test_same_password_hashes_differently(self) -> None:
        # Argon2 salts each hash, so two hashes of the same input differ.
        assert hash_password("same") != hash_password("same")

    def test_hash_is_argon2(self) -> None:
        assert hash_password("x").startswith("$argon2")


class TestTokens:
    def test_round_trip_access(self) -> None:
        uid = uuid.uuid4()
        token = create_token(uid, "access", timedelta(minutes=15), SECRET)
        assert decode_token(token, "access", SECRET) == uid

    def test_round_trip_refresh(self) -> None:
        uid = uuid.uuid4()
        token = create_token(uid, "refresh", timedelta(days=7), SECRET)
        assert decode_token(token, "refresh", SECRET) == uid

    def test_access_token_rejected_as_refresh(self) -> None:
        uid = uuid.uuid4()
        token = create_token(uid, "access", timedelta(minutes=15), SECRET)
        with pytest.raises(jwt.InvalidTokenError):
            decode_token(token, "refresh", SECRET)

    def test_refresh_token_rejected_as_access(self) -> None:
        uid = uuid.uuid4()
        token = create_token(uid, "refresh", timedelta(days=7), SECRET)
        with pytest.raises(jwt.InvalidTokenError):
            decode_token(token, "access", SECRET)

    def test_expired_token_rejected(self) -> None:
        uid = uuid.uuid4()
        token = create_token(uid, "access", timedelta(seconds=-1), SECRET)
        with pytest.raises(jwt.ExpiredSignatureError):
            decode_token(token, "access", SECRET)

    def test_tampered_token_rejected(self) -> None:
        uid = uuid.uuid4()
        token = create_token(uid, "access", timedelta(minutes=15), SECRET)
        with pytest.raises(jwt.InvalidTokenError):
            decode_token(token + "tampered", "access", SECRET)

    def test_wrong_secret_rejected(self) -> None:
        uid = uuid.uuid4()
        token = create_token(uid, "access", timedelta(minutes=15), SECRET)
        with pytest.raises(jwt.InvalidTokenError):
            decode_token(token, "access", "different-secret")


class TestRefreshTokenHashing:
    def test_deterministic(self) -> None:
        assert hash_refresh_token("abc") == hash_refresh_token("abc")

    def test_different_inputs_differ(self) -> None:
        assert hash_refresh_token("abc") != hash_refresh_token("xyz")

    def test_sha256_length(self) -> None:
        assert len(hash_refresh_token("abc")) == 64
