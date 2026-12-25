from hashlib import sha256
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from services.object_storage import ObjectStorage


@pytest.mark.parametrize("content,limit,expected", [
    (b"original", 20, b"original"),
    (b"tampered", 20, None),
    (b"original", 2, None),
])
def test_cloud_share_checks_bytes_and_closes_stream(content, limit, expected):
    body = BytesIO(content)
    client = Mock()
    client.get_object.return_value = {"Body": body}
    storage = SimpleNamespace(backend="s3", bucket="test", expected_owner="123", _s3=client)
    digest = sha256(b"original").hexdigest()
    if expected is None:
        with pytest.raises(ValueError):
            ObjectStorage.read_verified(storage, "key", digest, limit)
    else:
        assert ObjectStorage.read_verified(storage, "key", digest, limit) == expected
    assert body.closed
    client.get_object.assert_called_once_with(Bucket="test", Key="key", ExpectedBucketOwner="123")
