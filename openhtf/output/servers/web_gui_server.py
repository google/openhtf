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
"""Extensible HTTP server serving the OpenHTF Angular frontend."""

import asyncio
from collections.abc import Iterable
import http
import ipaddress
import logging
import os
import threading
import types
import urllib.parse

from openhtf.util import configuration
import sockjs.tornado
from sockjs.tornado import static as sockjs_static
from sockjs.tornado import transports as sockjs_transports
import tornado.httpclient
import tornado.httpserver
import tornado.ioloop
import tornado.netutil
import tornado.web

_LOG = logging.getLogger(__name__)

CONF = configuration.CONF

CONF.declare(
    'allowed_hosts',
    default_value=(),
    description=(
        'Additional Host/Origin hostnames, IPs, or leading-dot domain suffixes'
        ' (e.g. "station1.local" or ".corp.example") permitted to access web'
        ' GUI endpoints alongside loopback addresses.'
    ),
)

_LOOPBACK_HOSTNAMES = frozenset(('localhost', '127.0.0.1', '::1'))

# Legacy transports that open on GET without an Origin header.
_DISALLOWED_SOCKJS_TRANSPORTS = frozenset(('jsonp', 'htmlfile'))

# SockJS router handlers that bypass transport disablement or enable
# cross-origin iframe postMessage relay.
_DISALLOWED_SOCKJS_HANDLERS = frozenset((
    sockjs_static.IFrameHandler,
    sockjs_static.ChunkingTestHandler,
    sockjs_transports.JSONPSendHandler,
))

SOCKJS_ROUTER_SETTINGS = types.MappingProxyType({
    'disabled_transports': tuple(sorted(_DISALLOWED_SOCKJS_TRANSPORTS)),
})

_SERVER_SHUTDOWN_BUFFER_S = 0.5

# The directory containing the built Angular app.
WEB_GUI = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'web_gui')
STATIC_FILES_ROOT = os.path.join(WEB_GUI, 'dist')

INDEX_TEMPLATE = 'index.html'

STATIC_FILES = (
    r'.*\.js',
    r'.*\.js\.map',
    r'.*\.css',
    r'.*\.css\.map',
    r'3rdpartylicenses\.txt',
    r'favicon\.ico',
    r'assets/.*',
)
STATIC_FILE_ROUTES = '/(%s)' % '|'.join(STATIC_FILES)


def bind_port(requested_port):
  """Bind sockets to an available port, returning sockets and the bound port."""
  sockets = tornado.netutil.bind_sockets(requested_port)

  if requested_port != 0:
    return sockets, requested_port

  # Get the actual port number.
  for s in sockets:
    host, port = s.getsockname()[:2]
    if host == '0.0.0.0':
      return sockets, port

  raise RuntimeError('Could not determine the bound port.')


def _parse_and_validate_origin(origin: str) -> str | None:
  """Return normalized lowercase hostname for an HTTP(S) origin, or None."""
  if not origin or origin == 'null':
    return None
  try:
    parsed_url = urllib.parse.urlsplit(origin)
    _ = parsed_url.port  # Raises ValueError on invalid ports.
  except ValueError:
    return None
  if (
      parsed_url.scheme.lower() not in ('http', 'https')
      or not parsed_url.hostname
  ):
    return None
  # RFC 6454 origins have no userinfo/path/query/fragment; fail closed because
  # we echo Origin verbatim.
  if (
      parsed_url.username is not None
      or parsed_url.password is not None
      or parsed_url.path
      or parsed_url.query
      or parsed_url.fragment
  ):
    return None
  hostname = parsed_url.hostname.lower()
  try:
    return str(ipaddress.ip_address(hostname))
  except ValueError:
    return hostname


def _parse_host(host: str) -> str | None:
  """Return normalized lowercase hostname from an HTTP Host value."""
  if not host or '/' in host:
    return None
  return _parse_and_validate_origin('http://' + host)


def _normalize_allowed_host(entry: str) -> str | None:
  """Normalize an allowed_hosts entry (exact host/IP or .domain suffix)."""
  candidate = entry.strip().lower()
  if not candidate or '*' in candidate or any(ch.isspace() for ch in candidate):
    return None
  if candidate.startswith('.'):
    domain = candidate[1:]
    if not domain or domain.startswith('.') or ':' in domain:
      return None
    if _parse_host(domain) != domain:
      return None
    return '.' + domain
  ip_candidate = (
      candidate[1:-1]
      if candidate.startswith('[') and candidate.endswith(']')
      else candidate
  )
  try:
    return str(ipaddress.ip_address(ip_candidate))
  except ValueError:
    pass
  if ':' in candidate or _parse_host(candidate) != candidate:
    return None
  return candidate


def _parse_allowed_hosts(
    allowed_hosts: str | Iterable[str],
) -> tuple[frozenset[str], tuple[str, ...]]:
  """Parse allowed_hosts into (exact_hosts, leading_dot_suffixes)."""
  if not allowed_hosts:
    return frozenset(), ()
  if isinstance(allowed_hosts, str):
    raw_items = (item.strip() for item in allowed_hosts.split(','))
  else:
    raw_items = (str(item).strip() for item in allowed_hosts)
  exact_hosts = set()
  suffixes = []
  for item in raw_items:
    if not item:
      continue
    normalized = _normalize_allowed_host(item)
    if normalized is None:
      _LOG.warning('Ignoring invalid allowed_hosts entry: %r', item)
    elif normalized.startswith('.'):
      suffixes.append(normalized)
    else:
      exact_hosts.add(normalized)
  return frozenset(exact_hosts), tuple(suffixes)


def _host_matches_allowed(
    hostname: str,
    allowed_exact: frozenset[str],
    allowed_suffixes: tuple[str, ...],
) -> bool:
  """Return True if hostname matches an allowed exact host or domain suffix."""
  if hostname in allowed_exact:
    return True
  return any(
      hostname.endswith(suffix) and len(hostname) > len(suffix)
      for suffix in allowed_suffixes
  )


def is_origin_allowed(
    origin: str | None,
    host: str | None,
    *,
    allowed_hosts: str | Iterable[str] | None = None,
) -> bool:
  """Return True if a request Origin is permitted for the given Host.

  Always validates Host against loopback addresses and configured
  CONF.allowed_hosts (preventing DNS rebinding even on originless GET
  requests). When Origin is present, permits loopback-to-loopback requests and
  same-host cross-port requests matching allowed_hosts.

  Args:
    origin: The HTTP Origin header value, or None.
    host: The HTTP Host header value, or None.
    allowed_hosts: Optional override for CONF.allowed_hosts.

  Returns:
    True if the request Host and Origin are permitted, False otherwise.
  """
  request_host = _parse_host(host) if host else None
  if not request_host:
    return False
  allowed_exact, allowed_suffixes = _parse_allowed_hosts(
      CONF.allowed_hosts if allowed_hosts is None else allowed_hosts
  )
  request_is_loopback = request_host in _LOOPBACK_HOSTNAMES
  request_is_extra = _host_matches_allowed(
      request_host, allowed_exact, allowed_suffixes
  )
  if not (request_is_loopback or request_is_extra):
    return False
  if not origin:
    return True
  origin_host = _parse_and_validate_origin(origin)
  if not origin_host:
    return False
  if request_is_loopback and origin_host in _LOOPBACK_HOSTNAMES:
    return True
  return request_is_extra and origin_host == request_host


def is_sockjs_connection_allowed(
    session,
    info,
    *,
    allowed_hosts: str | Iterable[str] | None = None,
) -> bool:
  """Return True if an incoming SockJS connection should be accepted.

  Rejects legacy GET-based transports (jsonp, htmlfile) as defense-in-depth,
  blocks originless requests carrying cross-site Fetch Metadata
  (Sec-Fetch-Site), and validates Origin and Host via is_origin_allowed().

  Args:
    session: The SockJS session object for the connection.
    info: The SockJS ConnectionInfo object for the incoming request.
    allowed_hosts: Optional override for CONF.allowed_hosts.

  Returns:
    True if the SockJS connection is permitted, False otherwise.
  """
  transport_name = getattr(session, 'transport_name', None)
  if transport_name in _DISALLOWED_SOCKJS_TRANSPORTS:
    return False
  origin = info.get_header('Origin')
  if not origin:
    sec_fetch_site = info.get_header('Sec-Fetch-Site')
    if (
        sec_fetch_site is not None
        and sec_fetch_site.strip().lower() not in ('same-origin', 'none')
    ):
      return False
  return is_origin_allowed(
      origin, info.get_header('Host'), allowed_hosts=allowed_hosts
  )


def create_sockjs_router(
    connection,
    prefix: str = '',
    *,
    user_settings=None,
    io_loop=None,
) -> sockjs.tornado.SockJSRouter:
  """Creates a SockJSRouter with disallowed transports and handlers removed.

  Disables legacy GET transports (jsonp, htmlfile) and removes IFrameHandler,
  ChunkingTestHandler, and JSONPSendHandler routes so cross-origin pages cannot
  bypass Origin validation via /iframe*.html postMessage relay or unguarded
  SockJS endpoints.

  Args:
    connection: SockJSConnection subclass for the router.
    prefix: URL path prefix for SockJS routes.
    user_settings: Optional extra SockJSRouter settings (disallowed transports
      cannot be re-enabled).
    io_loop: Optional Tornado IOLoop instance.

  Returns:
    A configured sockjs.tornado.SockJSRouter instance.
  """
  settings = dict(SOCKJS_ROUTER_SETTINGS)
  if user_settings:
    disabled = set(settings['disabled_transports'])
    disabled.update(user_settings.get('disabled_transports', ()))
    settings.update(user_settings)
    settings['disabled_transports'] = tuple(sorted(disabled))
  router = sockjs.tornado.SockJSRouter(
      connection,
      prefix,
      user_settings=settings,
      io_loop=io_loop,
  )
  router._transport_urls = [  # pylint: disable=protected-access
      route
      for route in router._transport_urls  # pylint: disable=protected-access
      if route[1] not in _DISALLOWED_SOCKJS_HANDLERS
  ]
  return router


class CorsRequestHandler(tornado.web.RequestHandler):
  """Base handler for web GUI API endpoints.

  CORS response headers are only emitted when a valid Origin header is present
  and permitted. Requests from disallowed origins are rejected with HTTP 403 so
  an arbitrary web page cannot read station state or invoke station endpoints in
  an operator's browser.
  """

  def _origin_is_allowed(self) -> bool:
    return is_origin_allowed(
        self.request.headers.get('Origin'), self.request.headers.get('Host')
    )

  def set_default_headers(self):
    # Always set so caches partition no-Origin and cross-origin responses.
    self.add_header('Vary', 'Origin')
    origin = self.request.headers.get('Origin')
    if origin and self._origin_is_allowed():
      self.set_header('Access-Control-Allow-Origin', origin)
      self.set_header('Access-Control-Allow-Headers', 'Content-Type')

  def prepare(self):
    if not self._origin_is_allowed():
      raise tornado.web.HTTPError(
          http.HTTPStatus.FORBIDDEN, 'Cross-origin request refused.'
      )

  def options(self, **unused_kwargs):  # pyrefly: ignore[bad-override]
    self.set_status(http.HTTPStatus.NO_CONTENT)
    self.finish()


class DefaultHandler(CorsRequestHandler):
  """A custom default handler which allows us to enable CORS on 404s."""

  def prepare(self):
    super().prepare()
    self.set_status(http.HTTPStatus.NOT_FOUND)
    self.finish()


class IndexHandler(tornado.web.RequestHandler):
  """GET endpoint for the home page."""
  config = None  # Set via with_config().

  @classmethod
  def with_config(cls, config):
    return type(cls.__name__, (cls,), {'config': config})

  def get(self):  # pyrefly: ignore[bad-override]
    assert self.config is not None
    self.render(INDEX_TEMPLATE, config=self.config)


class StaticFileHandler(tornado.web.StaticFileHandler):
  """Serves static files using abspath validation without resolving symlinks."""

  @classmethod
  def get_absolute_path(cls, root, path):
    return os.path.abspath(os.path.join(root, path))

  def validate_absolute_path(self, root, abspath):
    root = os.path.abspath(root)
    if not abspath.startswith(root + os.sep) and abspath != root:
      raise tornado.web.HTTPError(http.HTTPStatus.FORBIDDEN)
    if not os.path.isfile(abspath):
      raise tornado.web.HTTPError(http.HTTPStatus.NOT_FOUND)
    return abspath


class TemplateLoader(tornado.template.Loader):
  """Template loader that resolves template paths by returning names as-is."""

  def resolve_path(self, name, parent_path=None):
    return name


class WebGuiServer(threading.Thread):
  """Serves the OpenHTF Angular frontend."""

  def __init__(self, additional_routes, port, sockets=None):
    super(WebGuiServer, self).__init__(name=type(self).__name__)
    self.ts_event = threading.Event()
    self._running = asyncio.Event()

    # Set up routes.
    routes = [
        ('/', IndexHandler.with_config(self._get_config())),
        (STATIC_FILE_ROUTES, StaticFileHandler, {
            'path': STATIC_FILES_ROOT
        }),
    ]
    routes.extend(additional_routes)
    self._sockets = sockets
    self.port = port
    self._loop = None

    # Configure the Tornado application.
    self.application = tornado.web.Application(
        routes,
        default_handler_class=DefaultHandler,
        template_loader=TemplateLoader(STATIC_FILES_ROOT),
        static_path=STATIC_FILES_ROOT,
    )

  def __enter__(self):
    self.start()
    return self

  def __exit__(self, *unused_args):
    self.stop()

  async def run_app(self):
    """Runs the station server application."""
    self.ts_watchdog_task = asyncio.create_task(self._stop_threadsafe())
    if self._sockets is None:
      self._sockets, self.port = bind_port(self.port)
    else:
      if not self.port:
        raise ValueError(
            'When sockets are passed to the server, port must be '
            'specified and nonzero.'
        )
    self.server = tornado.httpserver.HTTPServer(self.application)
    self.server.add_sockets(self._sockets)
    await self._running.wait()
    await self.ts_watchdog_task
    await self.server.close_all_connections()

  async def _stop_threadsafe(self):
    """Handles stopping the server in a threadsafe manner."""
    while not self.ts_event.is_set():
      await asyncio.sleep(0.1)
    self._running.set()

  def _get_config(self):
    """Override this to configure the Angular app."""
    return {}

  def run(self):
    """Runs the station server."""
    asyncio.run(self.run_app())

  def stop(self):
    """Stops the station server. Method is threadsafe."""
    self.ts_event.set()
