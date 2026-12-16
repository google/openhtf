# Copyright 2022 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#      http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Serves a list of stations found via multicast.

Run with:
    python -m openhtf.output.servers.dashboard_server
"""

import argparse
import collections
import json
import logging
import socket
import threading
import time

from openhtf.output.servers import pub_sub
from openhtf.output.servers import station_server
from openhtf.output.servers import web_gui_server
from openhtf.output.web_gui import web_launcher
from openhtf.util import configuration
from openhtf.util import data
from openhtf.util import multicast

_LOG = logging.getLogger(__name__)

DASHBOARD_SERVER_TYPE = 'dashboard'

# Upper bound on the number of stations tracked at once. Discovery replies are
# unauthenticated UDP, so without a cap a peer on the multicast segment can
# grow the station map (and every serialized copy of it) without limit.
_MAX_STATIONS = 256


class StationInfo(  # pylint: disable=missing-class-docstring
    collections.namedtuple('StationInfo', [
        'cell',
        'host',
        'port',
        'station_id',
        'status',
        'test_description',
        'test_name',
    ])):
  pass


def _discover(**kwargs):
  """Yields info about station servers announcing themselves via multicast."""
  query = station_server.MULTICAST_QUERY
  for host, response in multicast.send(query, **kwargs):
    try:
      result = json.loads(response)
    except ValueError:
      _LOG.warning(
          'Received bad JSON over multicast from %s: %s', host, response
      )
      continue
    if not isinstance(result, dict):
      _LOG.warning(
          'Received non-object JSON over multicast from %s: %s', host, response
      )
      continue
    try:
      yield StationInfo(
          result['cell'],
          host,
          result['port'],
          result['station_id'],
          'ONLINE',
          result.get('test_description'),
          result['test_name'],
      )
    except KeyError:
      if 'last_activity_time_millis' in result:
        _LOG.debug('Received old station API response on multicast. Ignoring.')
      else:
        _LOG.warning(
            'Received bad multicast response from %s: %s', host, response
        )


class StationListHandler(web_gui_server.CorsRequestHandler):
  """GET endpoint for the list of available stations.

  Sends the same message provided by DashboardPubSub.
  """

  def get(self):  # pyrefly: ignore[bad-override]
    self.write(DashboardPubSub.make_message())


class DashboardPubSub(pub_sub.PubSub):
  """WebSocket endpoint for the list of available stations."""
  _lock = threading.Lock()  # Required by pub_sub.PubSub.  # pyrefly: ignore[bad-override]
  subscribers = set()  # Required by pub_sub.PubSub.  # pyrefly: ignore[bad-override]
  last_message = None
  station_map = {}
  station_map_lock = threading.Lock()

  def on_subscribe(self, unused_info):
    """Called by the base class when a client connects."""
    if self.last_message is not None:
      self.send(self.last_message)

  @classmethod
  def update_stations(cls, station_info_list):
    """Called by the station discovery loop to update the station map."""
    with cls.station_map_lock:
      # Rebuild the map from the current discovery results rather than
      # accumulating into the existing one. Stations that stop responding are
      # dropped on the next cycle instead of being retained forever, which
      # prevents unbounded growth of the class-level map when discovery
      # replies contain many distinct host:port values.
      new_map = {}
      dropped = 0
      for station_info in station_info_list:
        host_port = '%s:%s' % (station_info.host, station_info.port)
        if host_port not in new_map and len(new_map) >= _MAX_STATIONS:
          dropped += 1
          continue
        new_map[host_port] = station_info
      if dropped:
        _LOG.warning(
            'Discovery returned %d stations exceeding cap of %d; keeping'
            ' first %d.',
            len(new_map) + dropped,
            _MAX_STATIONS,
            _MAX_STATIONS,
        )
      cls.station_map = new_map

  @classmethod
  def publish_if_new(cls):
    """If the station map has changed, publish the new information."""
    message = cls.make_message()
    if message != cls.last_message:
      super(DashboardPubSub, cls).publish(message)
      cls.last_message = message

  @classmethod
  def make_message(cls):
    with cls.station_map_lock:
      return data.convert_to_base_types(cls.station_map)


class DashboardServer(web_gui_server.WebGuiServer):
  """Serves a list of known stations and an Angular frontend."""

  def __init__(self, port):
    dash_router = web_gui_server.create_sockjs_router(
        DashboardPubSub,
        '/sub/dashboard',
    )
    routes = dash_router.urls + [
        ('/station_list', StationListHandler),
    ]
    super(DashboardServer, self).__init__(routes, port)

  def _get_config(self):
    return {
        'server_type': DASHBOARD_SERVER_TYPE,
    }

  def run(self):
    _LOG.info('Starting dashboard server at:\n'  # pylint: disable=logging-format-interpolation
              '  Local: http://localhost:{port}\n'
              '  Remote: http://{host}:{port}'.format(
                  host=socket.gethostname(), port=self.port))
    super(DashboardServer, self).run()

  def stop(self):
    _LOG.info('Stopping dashboard server.')
    super(DashboardServer, self).stop()


def _create_arg_parser():
  """Creates the CLI argument parser for the standalone dashboard server."""
  parser = argparse.ArgumentParser(
      description=(
          'Serves web GUI for interacting with multiple OpenHTF stations.'
      ),
      parents=[configuration.CONF.ARG_PARSER],
  )
  parser.add_argument(
      '--discovery-interval-s',
      type=int,
      default=1,
      help='Seconds between station discovery attempts.')
  parser.add_argument(
      '--launch-web-gui',
      default=True,
      action='store_true',
      help='Whether to automatically open web GUI.')
  parser.add_argument(
      '--no-launch-web-gui',
      dest='launch_web_gui',
      action='store_false',
      help='Whether to automatically open web GUI.')
  parser.add_argument(
      '--dashboard-server-port',
      type=int,
      default=12000,
      help='Port on which to serve the dashboard server.')

  # These have default values in openhtf.util.multicast.py.
  parser.add_argument('--station-discovery-address', type=str)
  parser.add_argument('--station-discovery-port', type=int)
  parser.add_argument('--station-discovery-ttl', type=int)
  parser.add_argument(
      '--no-local-only',
      action='store_false',
      default=True,
      dest='station_discovery_local_only',
      help=('Whether to discover only local stations.'))
  return parser


def main():
  logging.basicConfig(level=logging.INFO)

  args = _create_arg_parser().parse_args()

  with DashboardServer(args.dashboard_server_port) as server:

    if args.launch_web_gui:
      url = 'http://localhost:%s' % (server.port,)
      try:
        web_launcher.launch(url)
      except Exception:  # pylint: disable=broad-except
        _LOG.exception('Problem launching web gui')

    # Make kwargs from command line arguments.
    multicast_kwargs = {
        attr: getattr(args, 'station_discovery_%s' % attr)
        for attr in ('address', 'port', 'ttl', 'local_only')
        if getattr(args, 'station_discovery_%s' % attr) is not None
    }

    _LOG.info('Starting station discovery.')

    # Exit on CTRL+C.
    while True:
      stations = _discover(**multicast_kwargs)
      DashboardPubSub.update_stations(list(stations))
      DashboardPubSub.publish_if_new()
      time.sleep(args.discovery_interval_s)


if __name__ == '__main__':
  main()
