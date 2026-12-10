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

"""Unit tests for test_record module."""

import sys
import unittest

from openhtf.core import measurements
from openhtf.core import test_record


def _get_obj_size(obj):
  size = 0
  for attr in obj.__slots__:
    size += sys.getsizeof(attr)
    size += sys.getsizeof(getattr(obj, attr))
  return size


class TestRecordTest(unittest.TestCase):

  def test_attachment_data(self):
    expected_data = b'test attachment data'
    attachment = test_record.Attachment(expected_data, 'text')
    data = attachment.data
    self.assertEqual(data, expected_data)

  def test_attachment_size(self):
    expected_size = 10
    data = b't' * expected_size
    attachment = test_record.Attachment(data, 'text')
    self.assertEqual(attachment.size, expected_size)

  def test_attachment_memory_safety(self):
    small_data = b' '  # Use non-empty so Attachment.size (ints) are equal size.
    empty_attachment = test_record.Attachment(small_data, 'text')
    expected_obj_size = _get_obj_size(empty_attachment)
    large_data = b'test attachment data' * 1000
    attachment = test_record.Attachment(large_data, 'text')
    obj_size = _get_obj_size(attachment)
    self.assertEqual(obj_size, expected_obj_size)

  def test_collect_outcome_details_filters_and_preserves_record(self):
    explicit = test_record.OutcomeDetails('EXPLICIT', 'explicit reason')
    fail_phase = test_record.PhaseRecord(
        descriptor_id=1,
        name='fail_phase',
        codeinfo=test_record.CodeInfo.uncaptured(),
        outcome=test_record.PhaseOutcome.FAIL,
        measurements={
            'pass_meas': measurements.Measurement(
                'pass_meas', outcome=measurements.Outcome.PASS
            ),
            'skipped_meas': measurements.Measurement(
                'skipped_meas', outcome=measurements.Outcome.SKIPPED
            ),
            'allow_fail_meas': measurements.Measurement(
                'allow_fail_meas',
                outcome=measurements.Outcome.FAIL,
                allow_fail=True,
            ).in_range(0, 10),
            'fail_meas': measurements.Measurement(
                'fail_meas', outcome=measurements.Outcome.FAIL
            ).in_range(0, 10),
            'unset_meas': measurements.Measurement(
                'unset_meas', outcome=measurements.Outcome.UNSET
            ).in_range(1, 5),
            'partial_meas': measurements.Measurement(
                'partial_meas', outcome=measurements.Outcome.PARTIALLY_SET
            ),
            'multidim_fail': measurements.Measurement(
                'multidim_fail', outcome=measurements.Outcome.FAIL
            ).with_dimensions('ms'),
        },
    )
    skipped_phase = test_record.PhaseRecord(
        descriptor_id=2,
        name='skipped_phase',
        codeinfo=test_record.CodeInfo.uncaptured(),
        outcome=test_record.PhaseOutcome.SKIP,
        measurements={
            'skipped_phase_fail': measurements.Measurement(
                'skipped_phase_fail', outcome=measurements.Outcome.FAIL
            ),
        },
    )
    empty_phase = test_record.PhaseRecord(
        descriptor_id=3,
        name='empty_phase',
        codeinfo=test_record.CodeInfo.uncaptured(),
        outcome=test_record.PhaseOutcome.PASS,
    )
    record = test_record.TestRecord(
        dut_id='dut',
        station_id='station',
        outcome=test_record.Outcome.FAIL,
        outcome_details=[explicit],
        phases=[fail_phase, skipped_phase, empty_phase],
    )

    collected = test_record.collect_outcome_details(record)

    self.assertEqual(
        collected,
        [
            explicit,
            test_record.OutcomeDetails('fail_meas', '0 <= x <= 10'),
            test_record.OutcomeDetails('partial_meas', ''),
            test_record.OutcomeDetails('unset_meas', '1 <= x <= 5'),
        ],
    )
    self.assertEqual(record.outcome_details, [explicit])

  def test_as_base_types_includes_failed_measurements_when_finished(self):
    explicit = test_record.OutcomeDetails('EXPLICIT', 'explicit reason')
    phase = test_record.PhaseRecord(
        descriptor_id=1,
        name='phase',
        codeinfo=test_record.CodeInfo.uncaptured(),
        outcome=test_record.PhaseOutcome.FAIL,
        measurements={
            'fail_meas': measurements.Measurement(
                'fail_meas', outcome=measurements.Outcome.FAIL
            ).in_range(0, 10),
            'allow_fail_meas': measurements.Measurement(
                'allow_fail_meas',
                outcome=measurements.Outcome.FAIL,
                allow_fail=True,
            ).in_range(0, 10),
        },
    )
    record = test_record.TestRecord(
        dut_id='dut',
        station_id='station',
        outcome=None,
        outcome_details=[explicit],
    )
    record.add_phase_record(phase)

    running_details = record.as_base_types()['outcome_details']
    self.assertEqual(
        running_details,
        [{'code': 'EXPLICIT', 'description': 'explicit reason'}],
    )

    record.outcome = test_record.Outcome.FAIL
    finished_details = record.as_base_types()['outcome_details']
    self.assertEqual(
        finished_details,
        [
            {'code': 'EXPLICIT', 'description': 'explicit reason'},
            {'code': 'fail_meas', 'description': '0 <= x <= 10'},
        ],
    )
    self.assertEqual(record.outcome_details, [explicit])
