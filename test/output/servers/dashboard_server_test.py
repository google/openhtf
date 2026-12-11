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
from unittest import mock

from openhtf.output.servers import dashboard_server
from openhtf.output.servers import web_gui_server
from openhtf.util import configuration
from openhtf.util import multicast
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


class DashboardPubSubTest(unittest.TestCase):

  def setUp(self):
    super().setUp()
    orig_station_map = dashboard_server.DashboardPubSub.station_map
    orig_last_message = dashboard_server.DashboardPubSub.last_message
    dashboard_server.DashboardPubSub.station_map = {}
    dashboard_server.DashboardPubSub.last_message = None

    def _restore():
      dashboard_server.DashboardPubSub.station_map = orig_station_map
      dashboard_server.DashboardPubSub.last_message = orig_last_message

    self.addCleanup(_restore)

  @staticmethod
  def _make_station(port, host='10.0.0.1', station_id=None, status='ONLINE'):
    return dashboard_server.StationInfo(
        cell='cell1',
        host=host,
        port=port,
        station_id=station_id or f'station_{port}',
        status=status,
        test_description='desc',
        test_name='test',
    )

  def test_update_stations_evicts_stale_entries(self):
    s1 = self._make_station(50001)
    s2 = self._make_station(50002)
    s3 = self._make_station(50003)

    dashboard_server.DashboardPubSub.update_stations([s1, s2])
    self.assertEqual(
        set(dashboard_server.DashboardPubSub.station_map.keys()),
        {'10.0.0.1:50001', '10.0.0.1:50002'},
    )

    dashboard_server.DashboardPubSub.update_stations([s2, s3])
    self.assertEqual(
        set(dashboard_server.DashboardPubSub.station_map.keys()),
        {'10.0.0.1:50002', '10.0.0.1:50003'},
    )
    self.assertNotIn(
        '10.0.0.1:50001', dashboard_server.DashboardPubSub.station_map
    )

    dashboard_server.DashboardPubSub.update_stations([])
    self.assertEqual(dashboard_server.DashboardPubSub.station_map, {})

  def test_update_stations_caps_station_count(self):
    cap = dashboard_server._MAX_STATIONS
    stations = [self._make_station(10000 + i) for i in range(cap + 50)]

    with self.assertLogs(dashboard_server._LOG, level='WARNING') as logs:
      dashboard_server.DashboardPubSub.update_stations(stations)

    self.assertEqual(len(dashboard_server.DashboardPubSub.station_map), cap)
    self.assertIn(
        '10.0.0.1:10000', dashboard_server.DashboardPubSub.station_map
    )
    self.assertIn(
        f'10.0.0.1:{10000 + cap - 1}',
        dashboard_server.DashboardPubSub.station_map,
    )
    self.assertNotIn(
        f'10.0.0.1:{10000 + cap}',
        dashboard_server.DashboardPubSub.station_map,
    )
    self.assertTrue(
        any('exceeding cap' in entry for entry in logs.output),
        msg=logs.output,
    )

  def test_update_stations_bounded_across_repeated_flood_cycles(self):
    cap = dashboard_server._MAX_STATIONS
    for cycle in range(5):
      base_port = 20000 + cycle * 400
      stations = [self._make_station(base_port + i) for i in range(cap + 100)]
      dashboard_server.DashboardPubSub.update_stations(stations)
      self.assertEqual(len(dashboard_server.DashboardPubSub.station_map), cap)

  def test_update_stations_updates_existing_key_at_cap(self):
    cap = dashboard_server._MAX_STATIONS
    stations = [self._make_station(30000 + i) for i in range(cap)]
    updated_first = self._make_station(30000, station_id='updated_station')
    stations.append(updated_first)

    dashboard_server.DashboardPubSub.update_stations(stations)
    self.assertEqual(len(dashboard_server.DashboardPubSub.station_map), cap)
    self.assertEqual(
        dashboard_server.DashboardPubSub.station_map[
            '10.0.0.1:30000'
        ].station_id,
        'updated_station',
    )


class DiscoverTest(unittest.TestCase):

  def test_discover_skips_malformed_and_non_dict_json(self):
    valid_1 = json.dumps({
        'cell': 'c1',
        'port': 51001,
        'station_id': 's1',
        'test_description': 'd1',
        'test_name': 't1',
    })
    valid_2 = json.dumps({
        'cell': 'c2',
        'port': 51002,
        'station_id': 's2',
        'test_name': 't2',
    })
    responses = [
        ('10.0.0.1', 'not valid json'),
        ('10.0.0.2', '[1, 2, 3]'),
        ('10.0.0.3', valid_1),
        ('10.0.0.4', '{bad json'),
        ('10.0.0.5', valid_2),
    ]
    with mock.patch.object(multicast, 'send', return_value=iter(responses)):
      discovered = list(dashboard_server._discover())

    self.assertEqual(len(discovered), 2)
    self.assertEqual(discovered[0].host, '10.0.0.3')
    self.assertEqual(discovered[0].station_id, 's1')
    self.assertEqual(discovered[1].host, '10.0.0.5')
    self.assertEqual(discovered[1].station_id, 's2')


if __name__ == '__main__':
  unittest.main()
