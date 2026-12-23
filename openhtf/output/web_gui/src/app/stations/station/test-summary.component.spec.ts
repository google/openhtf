/**
 * Copyright 2026 Google LLC
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *      http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

import {PhaseStatus} from '../../shared/models/phase.model';
import {TestState, TestStatus} from '../../shared/models/test-state.model';

import {TestSummaryComponent} from './test-summary.component';

describe('TestSummaryComponent', () => {
  function summary(status: TestStatus, ...phases: PhaseStatus[]) {
    const component = new TestSummaryComponent();
    component.test = {
      status,
      phases: phases.map(status => ({status})),
    } as TestState;
    return component;
  }

  it('counts completed phases after a failure up to the running phase', () => {
    const component = summary(
        TestStatus.running, PhaseStatus.fail, PhaseStatus.pass,
        PhaseStatus.running, PhaseStatus.waiting);
    expect(component.completedPhaseCount).toBe(2);
    expect(component.progressValue).toBe(0.5);
  });

  it('does not count waiting phases between executions', () => {
    const component = summary(
        TestStatus.running, PhaseStatus.pass, PhaseStatus.waiting);
    expect(component.completedPhaseCount).toBe(1);
  });

  it('shows full progress when all phases completed but the test failed', () => {
    const component = summary(
        TestStatus.fail, PhaseStatus.pass, PhaseStatus.fail);
    expect(component.progressValue).toBe(1);
  });
});
