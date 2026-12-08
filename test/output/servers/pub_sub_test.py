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

import http
import threading
import unittest

from openhtf.output.servers import pub_sub
from openhtf.output.servers import web_gui_server
import tornado.testing
import tornado.web


class _TestPubSub(pub_sub.PubSub):
  # PubSub defines these as @classproperty descriptors, causing bad-override.
  _lock = threading.Lock()  # pyrefly: ignore[bad-override]
  subscribers = set()  # pyrefly: ignore[bad-override]
  unsubscribed_count = 0

  def on_subscribe(self, info):
    self.send('welcome')

  def on_unsubscribe(self):
    type(self).unsubscribed_count += 1


class PubSubSockJSRouterTest(tornado.testing.AsyncHTTPTestCase):

  def setUp(self):
    _TestPubSub.subscribers = set()
    _TestPubSub.unsubscribed_count = 0
    self.addCleanup(_TestPubSub.subscribers.clear)
    super().setUp()

  def get_app(self):
    router = web_gui_server.create_sockjs_router(
        _TestPubSub,
        '/sub',
        io_loop=self.io_loop,
    )
    self.addCleanup(router._sessions_cleanup.stop)
    return tornado.web.Application(router.urls)

  def test_xhr_rejects_foreign_origin_cleanly(self):
    headers = {'Host': 'localhost:51000', 'Origin': 'https://remote.example'}
    open_resp = self.fetch(
        '/sub/000/foreign_sess/xhr', method='POST', body=b'', headers=headers
    )
    self.assertEqual(open_resp.code, http.HTTPStatus.OK)
    self.assertEqual(open_resp.body, b'o\n')

    poll_resp = self.fetch(
        '/sub/000/foreign_sess/xhr', method='POST', body=b'', headers=headers
    )
    self.assertEqual(poll_resp.code, http.HTTPStatus.OK)
    self.assertEqual(poll_resp.body, b'c[3000,"Go away!"]\n')
    self.assertEqual(_TestPubSub.subscribers, set())
    self.assertEqual(_TestPubSub.unsubscribed_count, 0)

  def test_xhr_allows_loopback_origin_and_unsubscribes_on_close(self):
    headers = {'Host': 'localhost:51000', 'Origin': 'http://localhost:12000'}
    with self.subTest('open_session'):
      open_resp = self.fetch(
          '/sub/000/allowed_sess/xhr', method='POST', body=b'', headers=headers
      )
      self.assertEqual(open_resp.code, http.HTTPStatus.OK)
      self.assertEqual(open_resp.body, b'o\n')

    with self.subTest('receive_welcome_and_subscribe'):
      poll_resp = self.fetch(
          '/sub/000/allowed_sess/xhr', method='POST', body=b'', headers=headers
      )
      self.assertEqual(poll_resp.code, http.HTTPStatus.OK)
      self.assertEqual(poll_resp.body, b'a["welcome"]\n')
      self.assertEqual(len(_TestPubSub.subscribers), 1)

    with self.subTest('close_unsubscribes'):
      next(iter(_TestPubSub.subscribers)).close()
      self.assertEqual(_TestPubSub.subscribers, set())
      self.assertEqual(_TestPubSub.unsubscribed_count, 1)

  def test_legacy_get_transports_and_unsafe_handlers_disabled(self):
    for method, url, body in (
        ('GET', '/sub/000/jsonp_sess/jsonp?c=cb', None),
        ('GET', '/sub/000/htmlfile_sess/htmlfile?c=cb', None),
        ('GET', '/sub/iframe.html', None),
        ('GET', '/sub/iframe-0.3.html', None),
        ('POST', '/sub/chunking_test', b''),
        ('POST', '/sub/000/jsonp_sess/jsonp_send', b'd=[]'),
    ):
      resp = self.fetch(url, method=method, body=body)
      self.assertEqual(resp.code, http.HTTPStatus.NOT_FOUND, msg=url)


class _CustomPolicyPubSub(_TestPubSub):
  _lock = threading.Lock()  # pyrefly: ignore[bad-override]
  subscribers = set()  # pyrefly: ignore[bad-override]
  unsubscribed_count = 0

  def is_connection_allowed(self, info) -> bool:
    return web_gui_server.is_sockjs_connection_allowed(
        self.session, info, allowed_hosts=('.corp.example',)
    )


class PubSubCustomPolicyTest(tornado.testing.AsyncHTTPTestCase):

  def setUp(self):
    _CustomPolicyPubSub.subscribers = set()
    _CustomPolicyPubSub.unsubscribed_count = 0
    self.addCleanup(_CustomPolicyPubSub.subscribers.clear)
    super().setUp()

  def get_app(self):
    router = web_gui_server.create_sockjs_router(
        _CustomPolicyPubSub,
        '/sub',
        io_loop=self.io_loop,
    )
    self.addCleanup(router._sessions_cleanup.stop)
    return tornado.web.Application(router.urls)

  def test_subclass_policy_hook_allows_configured_domain(self):
    headers = {
        'Host': 'workstation.corp.example:51000',
        'Origin': 'http://workstation.corp.example:12000',
    }
    open_resp = self.fetch(
        '/sub/000/custom_sess/xhr', method='POST', body=b'', headers=headers
    )
    self.assertEqual(open_resp.code, http.HTTPStatus.OK)
    poll_resp = self.fetch(
        '/sub/000/custom_sess/xhr', method='POST', body=b'', headers=headers
    )
    self.assertEqual(poll_resp.code, http.HTTPStatus.OK)
    self.assertEqual(poll_resp.body, b'a["welcome"]\n')
    self.assertEqual(len(_CustomPolicyPubSub.subscribers), 1)


if __name__ == '__main__':
  unittest.main()
