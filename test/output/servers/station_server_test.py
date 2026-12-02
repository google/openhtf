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

import json
import threading
import unittest

from absl.testing import parameterized
import openhtf as htf
from openhtf.output.servers import station_server
from openhtf.plugs import user_input
from openhtf.util import configuration
import sockjs.tornado
import tornado.httputil
import tornado.testing
import tornado.web

CONF = configuration.CONF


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


class PlugsHandlerTest(
    parameterized.TestCase, tornado.testing.AsyncHTTPTestCase
):

  def get_app(self):
    return tornado.web.Application([
        (
            r'/tests/(?P<test_uid>[\w\d:]+)/plugs/(?P<plug_name>.+)',
            station_server.PlugsHandler,
        ),
    ])

  def _start_executing_prompt_test(self):
    """Starts a live OpenHTF test with an active UserInput prompt.

    Runs the test in a background thread and starts a prompt via start_prompt()
    (paused on an event released in addCleanup) so callers can send PlugsHandler
    POST requests (e.g., invoking UserInput.respond) and inspect
    plug.last_response without blocking teardown when a POST is rejected.

    Returns:
      Tuple of (test_uid, user_input_plug, prompt_id).
    """
    prompt_ready = threading.Event()
    release_phase = threading.Event()
    prompt_info = {}

    @htf.plug(prompts=user_input.UserInput)
    def prompt_phase(test, prompts):
      del test  # Unused.
      prompt_info['plug'] = prompts
      prompt_info['prompt_id'] = prompts.start_prompt('Continue?')
      prompt_ready.set()
      release_phase.wait(timeout=5)

    htf_test = htf.Test(prompt_phase)
    thread = threading.Thread(
        target=htf_test.execute,
        kwargs={'test_start': lambda: 'test_dut'},
        daemon=True,
    )

    def _stop_test():
      release_phase.set()
      thread.join(timeout=5)

    self.addCleanup(_stop_test)
    thread.start()
    self.assertTrue(
        prompt_ready.wait(timeout=5),
        msg='Timed out waiting for OpenHTF test phase to start prompt.',
    )
    return htf_test.uid, prompt_info['plug'], prompt_info['prompt_id']

  def _post_prompt_response(
      self, test_uid, prompt_id, response, origin, host='localhost:51000'
  ):
    """POSTs a UserInput.respond call to PlugsHandler for an active prompt."""
    payload = json.dumps(
        {'method': 'respond', 'args': [prompt_id, response]}
    ).encode('utf-8')
    url = f'/tests/{test_uid}/plugs/openhtf.plugs.user_input.UserInput'
    return self.fetch(
        url,
        method='POST',
        body=payload,
        headers={
            'Host': host,
            'Origin': origin,
            'Content-Type': 'application/json',
        },
    )

  @parameterized.named_parameters(
      dict(testcase_name='foreign_origin', origin='https://remote.example'),
      dict(testcase_name='null_origin', origin='null'),
  )
  def test_blocks_disallowed_origin_post(self, origin):
    test_uid, plug, prompt_id = self._start_executing_prompt_test()
    resp = self._post_prompt_response(
        test_uid, prompt_id, 'injected_response', origin
    )
    self.assertEqual(resp.code, 403)
    self.assertNotIn('Access-Control-Allow-Origin', resp.headers)
    self.assertIsNone(plug.last_response)

  @parameterized.named_parameters(
      dict(
          testcase_name='loopback_equivalent',
          origin='http://127.0.0.1:12000',
      ),
      dict(
          testcase_name='same_host_cross_port',
          origin='http://localhost:12000',
      ),
  )
  def test_allows_permitted_origin_post(self, origin):
    test_uid, plug, prompt_id = self._start_executing_prompt_test()
    resp = self._post_prompt_response(
        test_uid, prompt_id, 'prompt_response', origin
    )
    self.assertEqual(resp.code, 200)
    self.assertEqual(resp.headers.get('Access-Control-Allow-Origin'), origin)
    self.assertEqual(plug.last_response, (prompt_id, 'prompt_response'))


class DashboardPubSubTest(parameterized.TestCase):

  @parameterized.named_parameters(
      dict(testcase_name='foreign_origin', origin='https://remote.example'),
      dict(testcase_name='null_origin', origin='null'),
  )
  def test_rejects_disallowed_origin(self, origin):
    dashboard_cls = station_server.DashboardPubSub.for_port(51000)
    session = _FakeSession(dashboard_cls)
    session.conn.on_open(_make_info(origin))
    self.assertTrue(session.is_closed)
    self.assertEqual(session.sent_messages, [])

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
    dashboard_cls = station_server.DashboardPubSub.for_port(51000)
    session = _FakeSession(dashboard_cls)
    with CONF.save_and_restore(station_id='test_station'):
      session.conn.on_open(_make_info(origin, host=host))
    self.assertFalse(session.is_closed)
    self.assertEqual(
        session.sent_messages,
        [(
            {
                'localhost:51000': {
                    'station_id': 'test_station',
                    'host': 'localhost',
                    'port': 51000,
                    'status': 'ONLINE',
                }
            },
            False,
        )],
    )


if __name__ == '__main__':
  unittest.main()
