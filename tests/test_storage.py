from unittest.mock import Mock, patch
from uuid import uuid4
from django.db import connection
from django.test import SimpleTestCase
from redis import ConnectionError
from ai_core.cache import cached_text


class Storage(SimpleTestCase):
    def test_storage_and_cache_hit(self):
        self.assertEqual(connection.vendor, "postgresql")
        generate = Mock(return_value="Example")
        context = {"version": uuid4().hex, "level": 1}
        for _ in range(2):
            self.assertEqual(cached_text(context, generate), "Example")
        generate.assert_called_once()
        cached_text(dict(context, level=2), generate)
        self.assertEqual(generate.call_count, 2)

    @patch("ai_core.cache.client")
    def test_cache_outage(self, client):
        client.get.side_effect = client.setex.side_effect = ConnectionError()
        self.assertEqual(cached_text({}, lambda: "Still available"), "Still available")
