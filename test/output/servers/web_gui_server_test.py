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
import unittest

from absl.testing import parameterized
from openhtf.output.servers import web_gui_server
from openhtf.util import configuration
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
          host='station1:51000',
      ),
      dict(
          testcase_name='empty_origin_header',
          origin='',
          host='station1:51000',
      ),
      dict(
          testcase_name='same_host_different_port',
          origin='http://station1:12000',
          host='station1:51000',
      ),
      dict(
          testcase_name='same_host_case_insensitive',
          origin='https://Station1.Corp:12000',
          host='station1.corp:51000',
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
  )
  def test_allows_permitted_origin(self, origin, host):
    self.assertTrue(web_gui_server.is_origin_allowed(origin, host))

  @parameterized.named_parameters(
      dict(
          testcase_name='null_origin',
          origin='null',
          host='station1:51000',
      ),
      dict(
          testcase_name='ftp_scheme',
          origin='ftp://station1:12000',
          host='station1:51000',
      ),
      dict(
          testcase_name='file_scheme',
          origin='file://localhost',
          host='station1:51000',
      ),
      dict(
          testcase_name='not_a_url',
          origin='not-a-url',
          host='station1:51000',
      ),
      dict(
          testcase_name='origin_with_path',
          origin='http://station1:12000/path',
          host='station1:51000',
      ),
      dict(
          testcase_name='origin_with_query',
          origin='http://station1:12000?q=1',
          host='station1:51000',
      ),
      dict(
          testcase_name='origin_with_userinfo',
          origin='http://user@station1:12000',
          host='station1:51000',
      ),
      dict(
          testcase_name='origin_with_empty_userinfo',
          origin='http://@station1:12000',
          host='station1:51000',
      ),
      dict(
          testcase_name='loopback_origin_to_non_loopback_host',
          origin='http://localhost:12000',
          host='station1:51000',
      ),
      dict(
          testcase_name='foreign_host',
          origin='https://remote.example',
          host='station1:51000',
      ),
      dict(
          testcase_name='different_subdomain',
          origin='http://sub.station1:12000',
          host='station1:51000',
      ),
      dict(
          testcase_name='foreign_origin_missing_host',
          origin='https://remote.example',
          host=None,
      ),
      dict(
          testcase_name='malformed_host_bad_port',
          origin='http://station1:12000',
          host='station1:notaport',
      ),
      dict(
          testcase_name='malformed_host_with_userinfo',
          origin='http://station1:12000',
          host='user@station1:51000',
      ),
      dict(
          testcase_name='malformed_host_with_empty_userinfo',
          origin='http://station1:12000',
          host='@station1:51000',
      ),
      dict(
          testcase_name='malformed_host_with_path',
          origin='http://station1:12000',
          host='station1:51000/path',
      ),
      dict(
          testcase_name='malformed_host_with_query',
          origin='http://station1:12000',
          host='station1:51000?q=1',
      ),
      dict(
          testcase_name='malformed_host_with_fragment',
          origin='http://station1:12000',
          host='station1:51000#frag',
      ),
  )
  def test_rejects_disallowed_origin(self, origin, host):
    self.assertFalse(web_gui_server.is_origin_allowed(origin, host))

  @parameterized.named_parameters(
      dict(
          testcase_name='tuple_exact_match',
          allowed_origins=('http://dash.corp:12000',),
          origin='http://dash.corp:12000',
          expected=True,
      ),
      dict(
          testcase_name='csv_default_http_port',
          allowed_origins='http://dash1.corp, https://dash2.corp:8443',
          origin='http://dash1.corp:80',
          expected=True,
      ),
      dict(
          testcase_name='csv_second_entry',
          allowed_origins='http://dash1.corp, https://dash2.corp:8443',
          origin='https://dash2.corp:8443',
          expected=True,
      ),
      dict(
          testcase_name='csv_ignores_blank_and_invalid_entries',
          allowed_origins=' , not-a-url, http://dash.corp:12000',
          origin='http://dash.corp:12000',
          expected=True,
      ),
      dict(
          testcase_name='tuple_wrong_port',
          allowed_origins=('http://dash.corp:12000',),
          origin='http://dash.corp:9999',
          expected=False,
      ),
      dict(
          testcase_name='tuple_wrong_scheme',
          allowed_origins=('http://dash.corp:12000',),
          origin='https://dash.corp:12000',
          expected=False,
      ),
      dict(
          testcase_name='tuple_unlisted_origin',
          allowed_origins=('http://dash.corp:12000',),
          origin='http://remote.corp:12000',
          expected=False,
      ),
      dict(
          testcase_name='csv_unlisted_origin',
          allowed_origins='http://dash1.corp, https://dash2.corp:8443',
          origin='http://remote.corp:12000',
          expected=False,
      ),
  )
  def test_explicit_allowlist(self, allowed_origins, origin, expected):
    with self.subTest('as_conf'):
      with CONF.save_and_restore(allowed_cors_origins=allowed_origins):
        self.assertEqual(
            web_gui_server.is_origin_allowed(origin, 'station1:51000'),
            expected,
        )
    with self.subTest('as_argument'):
      self.assertEqual(
          web_gui_server.is_origin_allowed(
              origin, 'station1:51000', allowed_origins=allowed_origins
          ),
          expected,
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
    resp = self.fetch('/api', method='POST', body=b'{}')
    self.assertEqual(resp.code, http.HTTPStatus.OK)
    self.assertNotIn('Access-Control-Allow-Origin', resp.headers)
    self.assertIn('Origin', resp.headers.get('Vary', ''))
    self.assertEqual(self.calls, ['POST'])

  def test_same_host_cross_port_preflight_allowed(self):
    origin = 'http://station1:12000'
    resp = self.fetch(
        '/api',
        method='OPTIONS',
        headers={'Host': 'station1:51000', 'Origin': origin},
    )
    self.assertEqual(resp.code, http.HTTPStatus.NO_CONTENT)
    self.assertEqual(resp.headers.get('Access-Control-Allow-Origin'), origin)
    self.assertEqual(
        resp.headers.get('Access-Control-Allow-Headers'), 'Content-Type'
    )
    self.assertIn('Origin', resp.headers.get('Vary', ''))

  def test_same_host_cross_port_post_allowed(self):
    origin = 'http://station1:12000'
    resp = self.fetch(
        '/api',
        method='POST',
        body=b'{}',
        headers={
            'Host': 'station1:51000',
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
          testcase_name='allows_same_host_origin',
          host='station1:51000',
          origin='http://station1:12000',
          expected_status=http.HTTPStatus.NOT_FOUND,
          expected_allow_origin='http://station1:12000',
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
