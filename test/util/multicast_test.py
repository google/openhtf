# Copyright 2025 Google Inc. All Rights Reserved.

# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at

#     http://www.apache.org/licenses/LICENSE-2.0

# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import errno
import socket
import struct
import sys
import threading
import time
import unittest
from unittest import mock

from openhtf.util import multicast


class MulticastTest(unittest.TestCase):

  def test_multicast_listener_handles_unrecoverable_error(self):
    # Create a listener with a mock socket.
    with mock.patch.object(
        socket, socket.socket.__name__, autospec=True, spec_set=True
    ) as mock_sock:
      mock_sock_instance = mock_sock.return_value
      listener = multicast.MulticastListener(callback=lambda x: None)
      # Mock setsockopt to raise EAFNOSUPPORT the first time the listener runs.
      mock_sock_instance.setsockopt.side_effect = [
          OSError(
              errno.EAFNOSUPPORT, 'Address family not supported by protocol'
          ),
          None,  # Localhost membership.
          None,  # Socket reuse.
      ]
      receiving = threading.Event()
      shutdown = threading.Event()

      def receive(_size):
        receiving.set()
        shutdown.wait(timeout=5)
        raise socket.timeout()

      mock_sock_instance.recvfrom.side_effect = receive
      mock_sock_instance.shutdown.side_effect = lambda _: shutdown.set()
      listener.start()
      try:
        self.assertTrue(receiving.wait(timeout=5))
        self.assertTrue(listener.is_alive())
      finally:
        listener.stop()

    # Check that setsockopt was called on both interfaces to add them to
    # multicast.
    # Note the lack of IPv6 support currently.
    # pylint: disable=g-socket-inet-aton
    localhost_value = struct.pack(
        '!4sL',
        socket.inet_aton(multicast.DEFAULT_ADDRESS),
        multicast.LOCALHOST_ADDRESS,
    )
    default_value = struct.pack(
        '!4sL', socket.inet_aton(multicast.DEFAULT_ADDRESS), socket.INADDR_ANY
    )
    # pylint: enable=g-socket-inet-aton
    reuse_option = (
        socket.SO_REUSEPORT if sys.platform == 'darwin' else socket.SO_REUSEADDR
    )
    mock_sock_instance.setsockopt.assert_has_calls(
        [
            # Initial TTL.
            mock.call(
                socket.IPPROTO_IP,
                socket.IP_MULTICAST_TTL,
                multicast.DEFAULT_TTL,
            ),
            # Adding default interface to multicast.
            mock.call(
                socket.IPPROTO_IP,
                socket.IP_ADD_MEMBERSHIP,
                default_value,
            ),
            # Adding localhost interface to multicast.
            mock.call(
                socket.IPPROTO_IP,
                socket.IP_ADD_MEMBERSHIP,
                localhost_value,
            ),
            mock.call(socket.SOL_SOCKET, reuse_option, 1),
        ],
        any_order=True,
    )

  def test_send_enforces_max_responses_and_closes_socket(self):
    with mock.patch.object(
        socket, socket.socket.__name__, autospec=True, spec_set=True
    ) as mock_sock:
      mock_sock_instance = mock_sock.return_value
      mock_sock_instance.recvfrom.return_value = (
          b'reply',
          ('10.0.0.1', 10000),
      )

      responses = list(
          multicast.send('OPENHTF_DISCOVERY', timeout_s=5, max_responses=3)
      )

    self.assertEqual(
        responses,
        [('10.0.0.1', 'reply')] * 3,
    )
    self.assertEqual(mock_sock_instance.recvfrom.call_count, 3)
    mock_sock_instance.close.assert_called_once()

  def test_send_enforces_total_deadline(self):
    # Monotonic clock: deadline=102.0; 1st check=100.5, 2nd=101.5, 3rd=102.5.
    clock_values = iter([100.0, 100.5, 101.5, 102.5])
    with (
        mock.patch.object(
            socket, socket.socket.__name__, autospec=True, spec_set=True
        ) as mock_sock,
        mock.patch.object(
            time, 'monotonic', side_effect=lambda: next(clock_values)
        ),
    ):
      mock_sock_instance = mock_sock.return_value
      mock_sock_instance.recvfrom.return_value = (
          b'reply',
          ('10.0.0.2', 10000),
      )

      responses = list(
          multicast.send('OPENHTF_DISCOVERY', timeout_s=2, max_responses=100)
      )

    self.assertEqual(responses, [('10.0.0.2', 'reply')] * 2)
    self.assertEqual(mock_sock_instance.recvfrom.call_count, 2)
    mock_sock_instance.close.assert_called_once()

  def test_send_skips_invalid_utf8_and_closes_socket(self):
    with mock.patch.object(
        socket, socket.socket.__name__, autospec=True, spec_set=True
    ) as mock_sock:
      mock_sock_instance = mock_sock.return_value
      mock_sock_instance.recvfrom.side_effect = [
          (b'\xff\xfe', ('10.0.0.1', 10000)),
          (b'valid', ('10.0.0.2', 10000)),
          socket.timeout(),
      ]

      responses = list(multicast.send('OPENHTF_DISCOVERY', timeout_s=1))

    self.assertEqual(responses, [('10.0.0.2', 'valid')])
    mock_sock_instance.close.assert_called_once()

  def test_send_sets_local_only_socket_options_and_sends_query(self):
    with mock.patch.object(
        socket, socket.socket.__name__, autospec=True, spec_set=True
    ) as mock_sock:
      mock_sock_instance = mock_sock.return_value
      mock_sock_instance.recvfrom.side_effect = socket.timeout()

      responses = list(
          multicast.send(
              'OPENHTF_DISCOVERY',
              address='239.1.1.2',
              port=12345,
              ttl=2,
              local_only=True,
              timeout_s=3,
          )
      )

    self.assertEqual(responses, [])
    self.assertEqual(
        mock_sock_instance.setsockopt.call_args_list,
        [
            mock.call(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2),
            mock.call(
                socket.IPPROTO_IP,
                socket.IP_MULTICAST_IF,
                struct.pack('!L', multicast.LOCALHOST_ADDRESS),
            ),
        ],
    )
    self.assertEqual(
        mock_sock_instance.settimeout.call_args_list[0], mock.call(3)
    )
    mock_sock_instance.sendto.assert_called_once_with(
        b'OPENHTF_DISCOVERY', ('239.1.1.2', 12345)
    )
    mock_sock_instance.close.assert_called_once()

  def test_send_non_local_only_omits_multicast_if(self):
    with mock.patch.object(
        socket, socket.socket.__name__, autospec=True, spec_set=True
    ) as mock_sock:
      mock_sock_instance = mock_sock.return_value
      mock_sock_instance.recvfrom.side_effect = socket.timeout()

      responses = list(
          multicast.send('OPENHTF_DISCOVERY', local_only=False, timeout_s=1)
      )

    self.assertEqual(responses, [])
    mock_sock_instance.setsockopt.assert_called_once_with(
        socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, multicast.DEFAULT_TTL
    )
    mock_sock_instance.sendto.assert_called_once_with(
        b'OPENHTF_DISCOVERY',
        (multicast.DEFAULT_ADDRESS, multicast.DEFAULT_PORT),
    )
    mock_sock_instance.close.assert_called_once()

  def test_send_closes_socket_on_setup_error(self):
    for failing_method in ('setsockopt', 'sendto'):
      with self.subTest(failing_method=failing_method):
        with mock.patch.object(
            socket, socket.socket.__name__, autospec=True, spec_set=True
        ) as mock_sock:
          mock_sock_instance = mock_sock.return_value
          getattr(mock_sock_instance, failing_method).side_effect = OSError(
              errno.ENETUNREACH, 'Network is unreachable'
          )

          with self.assertRaises(OSError):
            list(
                multicast.send(
                    'OPENHTF_DISCOVERY', local_only=True, timeout_s=1
                )
            )

        mock_sock_instance.close.assert_called_once()
        mock_sock_instance.recvfrom.assert_not_called()
