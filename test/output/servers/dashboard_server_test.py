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
import json
import unittest

from openhtf.output.servers import dashboard_server
from openhtf.output.servers import web_gui_server
from openhtf.util import configuration
import tornado.testing
import tornado.web

CONF = configuration.CONF


class StationListHandlerTest(tornado.testing.AsyncHTTPTestCase):

  def setUp(self):
    dashboard_server.DashboardPubSub.station_map = {
        'localhost:51000': dashboard_server.StationInfo(
            cell='cell1',
            host='localhost',
            port=51000,
            station_id='test_station',
            status='ONLINE',
            test_description='desc',
            test_name='test',
        )
    }
    self.addCleanup(dashboard_server.DashboardPubSub.station_map.clear)
    super().setUp()

  def get_app(self):
    dash_router = web_gui_server.create_sockjs_router(
        dashboard_server.DashboardPubSub,
        '/sub/dashboard',
        io_loop=self.io_loop,
    )
    self.addCleanup(dash_router._sessions_cleanup.stop)
    return tornado.web.Application(
        dash_router.urls
        + [('/station_list', dashboard_server.StationListHandler)],
        default_handler_class=web_gui_server.DefaultHandler,
    )

  def test_allows_loopback_originless_get(self):
    resp = self.fetch('/station_list', headers={'Host': 'localhost:12000'})
    self.assertEqual(resp.code, http.HTTPStatus.OK)
    self.assertIn('localhost:51000', json.loads(resp.body))
    self.assertNotIn('Access-Control-Allow-Origin', resp.headers)

  def test_rejects_non_loopback_host_originless_get(self):
    resp = self.fetch('/station_list', headers={'Host': 'evil.example:12000'})
    self.assertEqual(resp.code, http.HTTPStatus.FORBIDDEN)
    self.assertNotIn('Access-Control-Allow-Origin', resp.headers)

  def test_rejects_foreign_origin(self):
    resp = self.fetch(
        '/station_list',
        headers={'Host': 'localhost:12000', 'Origin': 'https://remote.example'},
    )
    self.assertEqual(resp.code, http.HTTPStatus.FORBIDDEN)
    self.assertNotIn('Access-Control-Allow-Origin', resp.headers)

  def test_allows_configured_allowed_host(self):
    with CONF.save_and_restore(allowed_hosts=('.corp.example',)):
      resp = self.fetch(
          '/station_list',
          headers={
              'Host': 'workstation.corp.example:12000',
              'Origin': 'http://workstation.corp.example:12000',
          },
      )
    self.assertEqual(resp.code, http.HTTPStatus.OK)
    self.assertEqual(
        resp.headers.get('Access-Control-Allow-Origin'),
        'http://workstation.corp.example:12000',
    )

  def test_dashboard_sockjs_unsafe_routes_disabled(self):
    headers = {'Host': 'localhost:12000'}
    for method, url, body in (
        ('GET', '/sub/dashboard/iframe.html', None),
        ('POST', '/sub/dashboard/chunking_test', b''),
        ('POST', '/sub/dashboard/000/s1/jsonp_send', b'd=[]'),
        ('GET', '/sub/dashboard/000/s1/jsonp?c=cb', None),
        ('GET', '/sub/dashboard/000/s1/htmlfile?c=cb', None),
    ):
      resp = self.fetch(url, method=method, body=body, headers=headers)
      self.assertEqual(resp.code, http.HTTPStatus.NOT_FOUND, msg=url)


class DashboardArgParserTest(unittest.TestCase):

  def test_accepts_openhtf_config_flags(self):
    args = dashboard_server._create_arg_parser().parse_args([
        '--dashboard-server-port=12345',
        '--config-value=allowed_hosts=.corp.example',
    ])
    self.assertEqual(args.dashboard_server_port, 12345)
    self.assertEqual(args.config_value, ['allowed_hosts=.corp.example'])


if __name__ == '__main__':
  unittest.main()
