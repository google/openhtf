"""Tests for the web browser launcher."""

import os
import sys
from unittest import mock

from absl.testing import absltest
from absl.testing import parameterized
from openhtf.output.web_gui import web_launcher


class WebLauncherTest(parameterized.TestCase):
  """Checks when launching a browser is appropriate."""

  @parameterized.named_parameters(
      ('windows_without_display', 'win32', {}, True),
      ('linux_with_display', 'linux', {'DISPLAY': ':0'}, True),
      ('headless_linux', 'linux', {}, False),
  )
  def test_launch(self, platform, environment, should_open):
    """Only require DISPLAY outside Windows."""
    url = 'http://localhost:4444'
    with (
        mock.patch.dict(os.environ, environment, clear=True),
        mock.patch.object(sys, 'platform', platform),
        mock.patch.object(web_launcher.webbrowser, 'open') as open_browser,
    ):
      web_launcher.launch(url)

    if should_open:
      open_browser.assert_called_once_with(url)
    else:
      open_browser.assert_not_called()


if __name__ == '__main__':
  absltest.main()
