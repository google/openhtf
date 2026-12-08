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
import types
import unittest

from absl.testing import parameterized
from openhtf.output.servers import web_gui_server
from openhtf.util import configuration
import sockjs.tornado
import tornado.httputil
import tornado.testing
import tornado.web

CONF = configuration.CONF


class _RecordingHandler(web_gui_server.CorsRequestHandler):
  # Tornado types these hooks as Callable[..., ...], causing bad-override.

  def initialize(self, calls):  # pyrefly: ignore[bad-override]
    self._calls = calls

  def get(self):  # pyrefly: ignore[bad-override]
    self._calls.append('GET')
    self.write({'ok': True})

  def post(self):  # pyrefly: ignore[bad-override]
    self._calls.append('POST')
    self.write({'ok': True})


class OriginValidationTest(parameterized.TestCase):

  @parameterized.named_parameters(
      dict(
          testcase_name='no_origin_header',
          origin=None,
          host='localhost:51000',
      ),
      dict(
          testcase_name='empty_origin_header',
          origin='',
          host='localhost:51000',
      ),
      dict(
          testcase_name='localhost_different_port',
          origin='http://localhost:12000',
          host='localhost:51000',
      ),
      dict(
          testcase_name='localhost_case_insensitive',
          origin='https://LocalHost:12000',
          host='localhost:51000',
      ),
      dict(
          testcase_name='loopback_ipv4_to_localhost',
          origin='http://127.0.0.1:12000',
          host='localhost:51000',
      ),
      dict(
          testcase_name='loopback_ipv6_to_ipv4',
          origin='http://[::1]:12000',
          host='127.0.0.1:51000',
      ),
      dict(
          testcase_name='loopback_expanded_ipv6',
          origin='http://[0:0:0:0:0:0:0:1]:12000',
          host='localhost:51000',
      ),
  )
  def test_allows_permitted_origin(self, origin, host):
    self.assertTrue(web_gui_server.is_origin_allowed(origin, host))

  @parameterized.named_parameters(
      dict(
          testcase_name='no_origin_missing_host',
          origin=None,
          host=None,
      ),
      dict(
          testcase_name='no_origin_non_loopback_host_dns_rebinding',
          origin=None,
          host='evil.example:51000',
      ),
      dict(
          testcase_name='no_origin_malformed_host',
          origin=None,
          host='localhost:notaport',
      ),
      dict(
          testcase_name='null_origin',
          origin='null',
          host='localhost:51000',
      ),
      dict(
          testcase_name='ftp_scheme',
          origin='ftp://localhost:12000',
          host='localhost:51000',
      ),
      dict(
          testcase_name='file_scheme',
          origin='file://localhost',
          host='localhost:51000',
      ),
      dict(
          testcase_name='not_a_url',
          origin='not-a-url',
          host='localhost:51000',
      ),
      dict(
          testcase_name='origin_with_trailing_slash',
          origin='http://localhost:12000/',
          host='localhost:51000',
      ),
      dict(
          testcase_name='origin_with_path',
          origin='http://localhost:12000/path',
          host='localhost:51000',
      ),
      dict(
          testcase_name='origin_with_query',
          origin='http://localhost:12000?q=1',
          host='localhost:51000',
      ),
      dict(
          testcase_name='origin_with_userinfo',
          origin='http://user@localhost:12000',
          host='localhost:51000',
      ),
      dict(
          testcase_name='origin_with_empty_userinfo',
          origin='http://@localhost:12000',
          host='localhost:51000',
      ),
      dict(
          testcase_name='loopback_origin_to_non_loopback_host',
          origin='http://localhost:12000',
          host='station1:51000',
      ),
      dict(
          testcase_name='non_loopback_same_host_dns_rebinding',
          origin='http://evil.example:12000',
          host='evil.example:51000',
      ),
      dict(
          testcase_name='foreign_host',
          origin='https://remote.example',
          host='localhost:51000',
      ),
      dict(
          testcase_name='foreign_origin_missing_host',
          origin='https://remote.example',
          host=None,
      ),
      dict(
          testcase_name='malformed_host_bad_port',
          origin='http://localhost:12000',
          host='localhost:notaport',
      ),
      dict(
          testcase_name='malformed_host_with_userinfo',
          origin='http://localhost:12000',
          host='user@localhost:51000',
      ),
      dict(
          testcase_name='malformed_host_with_empty_userinfo',
          origin='http://localhost:12000',
          host='@localhost:51000',
      ),
      dict(
          testcase_name='malformed_host_with_path',
          origin='http://localhost:12000',
          host='localhost:51000/path',
      ),
      dict(
          testcase_name='malformed_host_with_query',
          origin='http://localhost:12000',
          host='localhost:51000?q=1',
      ),
      dict(
          testcase_name='malformed_host_with_fragment',
          origin='http://localhost:12000',
          host='localhost:51000#frag',
      ),
  )
  def test_rejects_disallowed_origin(self, origin, host):
    self.assertFalse(web_gui_server.is_origin_allowed(origin, host))

  @parameterized.named_parameters(
      dict(
          testcase_name='exact_host_same_host_cross_port',
          allowed_hosts=('station1.local',),
          origin='http://station1.local:12000',
          host='station1.local:51000',
          expected=True,
      ),
      dict(
          testcase_name='exact_host_originless_get',
          allowed_hosts=('station1.local',),
          origin=None,
          host='station1.local:51000',
          expected=True,
      ),
      dict(
          testcase_name='domain_suffix_same_host_cross_port',
          allowed_hosts=('.corp.example',),
          origin='http://dev.corp.example:12000',
          host='dev.corp.example:51000',
          expected=True,
      ),
      dict(
          testcase_name='domain_suffix_originless_get',
          allowed_hosts=('.corp.example',),
          origin=None,
          host='dev.corp.example:51000',
          expected=True,
      ),
      dict(
          testcase_name='domain_suffix_comma_separated_string',
          allowed_hosts='station1.local, .corp.example',
          origin='http://dev.corp.example:12000',
          host='dev.corp.example:51000',
          expected=True,
      ),
      dict(
          testcase_name='exact_ipv4',
          allowed_hosts=('10.0.0.5',),
          origin='http://10.0.0.5:12000',
          host='10.0.0.5:51000',
          expected=True,
      ),
      dict(
          testcase_name='exact_ipv6',
          allowed_hosts=('2001:db8::1',),
          origin='http://[2001:0db8::1]:12000',
          host='[2001:db8::1]:51000',
          expected=True,
      ),
      dict(
          testcase_name='domain_suffix_rejects_different_subdomain',
          allowed_hosts=('.corp.example',),
          origin='http://other.corp.example:12000',
          host='dev.corp.example:51000',
          expected=False,
      ),
      dict(
          testcase_name='domain_suffix_rejects_bare_domain',
          allowed_hosts=('.corp.example',),
          origin='http://corp.example:12000',
          host='corp.example:51000',
          expected=False,
      ),
      dict(
          testcase_name='domain_suffix_rejects_lookalike_suffix',
          allowed_hosts=('.corp.example',),
          origin='http://evilcorp.example:12000',
          host='evilcorp.example:51000',
          expected=False,
      ),
      dict(
          testcase_name='rejects_unlisted_host_dns_rebinding',
          allowed_hosts=('.corp.example',),
          origin='http://evil.example:12000',
          host='evil.example:51000',
          expected=False,
      ),
      dict(
          testcase_name='ignores_invalid_entries',
          allowed_hosts=(
              '.',
              '..corp.example',
              '*.corp.example',
              'http://station1.local:12000',
              'station1.local:51000',
          ),
          origin='http://station1.local:12000',
          host='station1.local:51000',
          expected=False,
      ),
  )
  def test_allowed_hosts_policy(self, allowed_hosts, origin, host, expected):
    with CONF.save_and_restore(allowed_hosts=allowed_hosts):
      self.assertEqual(
          web_gui_server.is_origin_allowed(origin, host), expected
      )

  def test_sockjs_router_settings_is_immutable(self):
    self.assertIsInstance(
        web_gui_server.SOCKJS_ROUTER_SETTINGS, types.MappingProxyType
    )
    with self.assertRaises(TypeError):
      web_gui_server.SOCKJS_ROUTER_SETTINGS['disabled_transports'] = ()  # pyrefly: ignore[unsupported-operation]


class CreateSockJSRouterTest(tornado.testing.AsyncTestCase):

  def test_merges_user_settings_without_reenabling_disallowed_transports(self):
    class _DummyConn(sockjs.tornado.SockJSConnection):
      pass

    router = web_gui_server.create_sockjs_router(
        _DummyConn,
        '/sub',
        user_settings={
            'disabled_transports': ('xhr_streaming',),
            'heartbeat_delay': 10,
        },
        io_loop=self.io_loop,
    )
    self.addCleanup(router._sessions_cleanup.stop)
    self.assertEqual(router.settings['heartbeat_delay'], 10)
    self.assertEqual(
        router.settings['disabled_transports'],
        ('htmlfile', 'jsonp', 'xhr_streaming'),
    )


class SockJSConnectionValidationTest(parameterized.TestCase):

  def _make_info(self, headers):
    return sockjs.tornado.session.ConnectionInfo(
        ip='127.0.0.1',
        cookies={},
        arguments={},
        headers=tornado.httputil.HTTPHeaders(headers),
        path='/sub',
    )

  @parameterized.named_parameters(
      dict(testcase_name='jsonp', transport_name='jsonp'),
      dict(testcase_name='htmlfile', transport_name='htmlfile'),
  )
  def test_rejects_disallowed_transports_without_origin(self, transport_name):
    session = types.SimpleNamespace(transport_name=transport_name)
    info = self._make_info({'Host': 'localhost:51000'})
    self.assertFalse(
        web_gui_server.is_sockjs_connection_allowed(session, info)
    )

  @parameterized.named_parameters(
      dict(testcase_name='cross_site', sec_fetch_site='cross-site'),
      dict(testcase_name='same_site', sec_fetch_site='same-site'),
      dict(testcase_name='uppercase_cross_site', sec_fetch_site='CROSS-SITE'),
  )
  def test_rejects_originless_cross_site_fetch_metadata(self, sec_fetch_site):
    session = types.SimpleNamespace(transport_name='xhr')
    info = self._make_info(
        {'Host': 'localhost:51000', 'Sec-Fetch-Site': sec_fetch_site}
    )
    self.assertFalse(
        web_gui_server.is_sockjs_connection_allowed(session, info)
    )

  def test_rejects_originless_same_origin_eventsource_on_non_loopback_host(
      self,
  ):
    session = types.SimpleNamespace(transport_name='eventsource')
    info = self._make_info({
        'Host': 'evil.example:12000',
        'Sec-Fetch-Site': 'same-origin',
    })
    self.assertFalse(
        web_gui_server.is_sockjs_connection_allowed(session, info)
    )

  @parameterized.named_parameters(
      dict(testcase_name='absent', headers={'Host': 'localhost:51000'}),
      dict(
          testcase_name='same_origin',
          headers={
              'Host': 'localhost:51000',
              'Sec-Fetch-Site': 'same-origin',
          },
      ),
      dict(
          testcase_name='none',
          headers={'Host': 'localhost:51000', 'Sec-Fetch-Site': 'none'},
      ),
      dict(
          testcase_name='same_site_with_allowed_origin',
          headers={
              'Host': 'localhost:51000',
              'Origin': 'http://localhost:12000',
              'Sec-Fetch-Site': 'same-site',
          },
      ),
  )
  def test_allows_valid_sockjs_connections(self, headers):
    session = types.SimpleNamespace(transport_name='xhr')
    info = self._make_info(headers)
    self.assertTrue(
        web_gui_server.is_sockjs_connection_allowed(session, info)
    )


class CorsRequestHandlerTest(
    parameterized.TestCase, tornado.testing.AsyncHTTPTestCase
):

  def setUp(self):
    self.calls = []
    super().setUp()

  def get_app(self):
    return tornado.web.Application(
        [(r'/api', _RecordingHandler, {'calls': self.calls})],
        default_handler_class=web_gui_server.DefaultHandler,
    )

  def test_no_origin_allowed_without_wildcard_cors(self):
    resp = self.fetch(
        '/api',
        method='POST',
        body=b'{}',
        headers={'Host': 'localhost:51000'},
    )
    self.assertEqual(resp.code, http.HTTPStatus.OK)
    self.assertNotIn('Access-Control-Allow-Origin', resp.headers)
    self.assertIn('Origin', resp.headers.get('Vary', ''))
    self.assertEqual(self.calls, ['POST'])

  def test_no_origin_rejected_on_non_loopback_host(self):
    resp = self.fetch(
        '/api', method='GET', headers={'Host': 'evil.example:51000'}
    )
    self.assertEqual(resp.code, http.HTTPStatus.FORBIDDEN)
    self.assertNotIn('Access-Control-Allow-Origin', resp.headers)
    self.assertEqual(self.calls, [])

  def test_loopback_cross_port_preflight_allowed(self):
    origin = 'http://127.0.0.1:12000'
    resp = self.fetch(
        '/api',
        method='OPTIONS',
        headers={'Host': 'localhost:51000', 'Origin': origin},
    )
    self.assertEqual(resp.code, http.HTTPStatus.NO_CONTENT)
    self.assertEqual(resp.headers.get('Access-Control-Allow-Origin'), origin)
    self.assertEqual(
        resp.headers.get('Access-Control-Allow-Headers'), 'Content-Type'
    )
    self.assertIn('Origin', resp.headers.get('Vary', ''))

  def test_loopback_cross_port_post_allowed(self):
    origin = 'http://127.0.0.1:12000'
    resp = self.fetch(
        '/api',
        method='POST',
        body=b'{}',
        headers={
            'Host': 'localhost:51000',
            'Origin': origin,
            'Content-Type': 'application/json',
        },
    )
    self.assertEqual(resp.code, http.HTTPStatus.OK)
    self.assertEqual(resp.headers.get('Access-Control-Allow-Origin'), origin)
    self.assertEqual(self.calls, ['POST'])

  @parameterized.named_parameters(
      dict(
          testcase_name='foreign_options',
          method='OPTIONS',
          body=None,
          origin='https://remote.example',
      ),
      dict(
          testcase_name='foreign_post',
          method='POST',
          body=b'{}',
          origin='https://remote.example',
      ),
      dict(
          testcase_name='foreign_get',
          method='GET',
          body=None,
          origin='https://remote.example',
      ),
      dict(
          testcase_name='null_post',
          method='POST',
          body=b'{}',
          origin='null',
      ),
  )
  def test_disallowed_origin_rejected(self, method, body, origin):
    resp = self.fetch(
        '/api',
        method=method,
        body=body,
        headers={'Host': 'localhost:51000', 'Origin': origin},
    )
    self.assertEqual(resp.code, http.HTTPStatus.FORBIDDEN)
    self.assertNotIn('Access-Control-Allow-Origin', resp.headers)
    self.assertIn('Origin', resp.headers.get('Vary', ''))
    self.assertEqual(self.calls, [])

  @parameterized.named_parameters(
      dict(
          testcase_name='blocks_foreign_origin',
          host='localhost:51000',
          origin='https://remote.example',
          expected_status=http.HTTPStatus.FORBIDDEN,
          expected_allow_origin=None,
      ),
      dict(
          testcase_name='allows_loopback_origin',
          host='localhost:51000',
          origin='http://localhost:12000',
          expected_status=http.HTTPStatus.NOT_FOUND,
          expected_allow_origin='http://localhost:12000',
      ),
  )
  def test_default_handler(
      self, host, origin, expected_status, expected_allow_origin
  ):
    resp = self.fetch('/missing', headers={'Host': host, 'Origin': origin})
    self.assertEqual(resp.code, expected_status)
    self.assertEqual(
        resp.headers.get('Access-Control-Allow-Origin'), expected_allow_origin
    )


if __name__ == '__main__':
  unittest.main()
