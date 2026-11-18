# Copyright 2026 Google LLC.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import threading
import unittest

from absl.testing import parameterized
from openhtf.output.servers import pub_sub
import sockjs.tornado
import tornado.httputil


class _TestPubSub(pub_sub.PubSub):
  # PubSub defines these as @classproperty descriptors, causing bad-override.
  _lock = threading.Lock()  # pyrefly: ignore[bad-override]
  subscribers = set()  # pyrefly: ignore[bad-override]

  def __init__(self, session):
    super().__init__(session)
    self.subscribed = False

  def on_subscribe(self, info):
    self.subscribed = True
    self.send('welcome')


class _FakeSession:

  def __init__(self, conn_cls):
    self.is_closed = False
    self.sent_messages = []
    self.conn = conn_cls(self)

  def send_message(self, msg, stats=True, binary=False):
    del stats  # Unused.
    self.sent_messages.append((msg, binary))

  def close(self, code=3000, message='Go away!'):
    del code, message  # Unused.
    if not self.is_closed:
      try:
        self.conn.on_close()
      finally:
        self.is_closed = True


def _make_info(origin, host='station1:51000'):
  headers = tornado.httputil.HTTPHeaders({'Host': host})
  if origin is not None:
    headers['Origin'] = origin
  return sockjs.tornado.session.ConnectionInfo(
      ip='127.0.0.1', cookies={}, arguments={}, headers=headers, path='/sub'
  )


class PubSubOriginTest(parameterized.TestCase):

  def setUp(self):
    super().setUp()
    _TestPubSub.subscribers = set()
    self.addCleanup(_TestPubSub.subscribers.clear)

  @parameterized.named_parameters(
      dict(testcase_name='foreign_origin', origin='https://remote.example'),
      dict(testcase_name='null_origin', origin='null'),
      dict(
          testcase_name='different_subdomain',
          origin='http://sub.station1:12000',
      ),
  )
  def test_rejects_disallowed_origin(self, origin):
    session = _FakeSession(_TestPubSub)
    session.conn.on_open(_make_info(origin))
    self.assertTrue(session.is_closed)
    self.assertEqual(session.sent_messages, [])
    self.assertNotIn(session.conn, _TestPubSub.subscribers)
    self.assertFalse(session.conn.subscribed)

  @parameterized.named_parameters(
      dict(
          testcase_name='same_host_cross_port',
          origin='http://station1:12000',
          host='station1:51000',
      ),
      dict(
          testcase_name='loopback_equivalent',
          origin='http://127.0.0.1:12000',
          host='localhost:51000',
      ),
      dict(
          testcase_name='missing_origin',
          origin=None,
          host='station1:51000',
      ),
  )
  def test_allows_permitted_origin(self, origin, host):
    session = _FakeSession(_TestPubSub)
    session.conn.on_open(_make_info(origin, host=host))
    self.assertFalse(session.is_closed)
    self.assertIn(session.conn, _TestPubSub.subscribers)
    self.assertTrue(session.conn.subscribed)
    self.assertEqual(session.sent_messages, [('welcome', False)])

    session.close()
    self.assertTrue(session.is_closed)
    self.assertNotIn(session.conn, _TestPubSub.subscribers)


if __name__ == '__main__':
  unittest.main()
