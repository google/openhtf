# Copyright 2018 Google Inc. All Rights Reserved.

# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at

#     http://www.apache.org/licenses/LICENSE-2.0

# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Generic pub/sub implementation using SockJS connections."""

import logging

from openhtf import util as htf_util
from openhtf.output.servers import web_gui_server
import sockjs.tornado

_LOG = logging.getLogger(__name__)


class PubSub(sockjs.tornado.SockJSConnection):
  """Generic pub/sub based on SockJS connections."""

  @htf_util.classproperty
  def _lock(cls):  # pylint: disable=no-self-argument
    """Ensure subclasses don't share subscriber locks by forcing override."""
    raise AttributeError(
        'The PubSub class should not be instantiated directly. '
        'Instead, subclass it and override the _lock attribute.')

  @htf_util.classproperty
  def subscribers(cls):  # pylint: disable=no-self-argument
    """Ensure subclasses don't share subscribers by forcing override."""
    raise AttributeError(
        'The PubSub class should not be instantiated directly. '
        'Instead, subclass it and override the subscribers attribute.')

  @classmethod
  def publish(cls, message, client_filter=None):
    """Publish messages to subscribers.

    Args:
      message: The message to publish.
      client_filter: A filter function to call passing in each client. Only
        clients for whom the function returns True will have the message sent to
        them.
    """
    with cls._lock:  # pylint: disable=not-context-manager
      for client in cls.subscribers:  # pylint: disable=not-an-iterable
        if (not client_filter) or client_filter(client):
          client.send(message)

  def is_connection_allowed(self, info) -> bool:
    """Return True if an incoming SockJS connection should be accepted.

    Subclasses can override this hook to customize Origin/Host validation.

    Args:
      info: The SockJS ConnectionInfo object for the incoming request.
    """
    return web_gui_server.is_sockjs_connection_allowed(self.session, info)

  def on_open(self, info):
    if not self.is_connection_allowed(info):
      _LOG.warning(
          'Rejecting cross-origin subscriber from %s (origin %s, host %s, '
          'transport %s).',
          info.ip,
          info.get_header('Origin'),
          info.get_header('Host'),
          getattr(self.session, 'transport_name', None),
      )
      # Delay close to the next IOLoop tick so XHR-polling finishes flushing
      # its open frame before the session closes.
      self.session.delayed_close()
      return
    _LOG.debug('New subscriber from %s.', info.ip)
    with self._lock:  # pylint: disable=not-context-manager
      self.subscribers.add(self)
    self.on_subscribe(info)

  def on_close(self):
    _LOG.debug('A client unsubscribed.')
    with self._lock:  # pylint: disable=not-context-manager
      was_subscribed = self in self.subscribers
      self.subscribers.discard(self)
    if was_subscribed:
      self.on_unsubscribe()

  def on_subscribe(self, info):
    """Called when new clients subscribe. Subclasses can override."""

  def on_unsubscribe(self):
    """Called when clients unsubscribe. Subclasses can override."""
