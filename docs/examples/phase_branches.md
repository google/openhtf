# Phase branches

A {class}`~openhtf.core.phase_branches.BranchSequence` runs its phases only when a {class}`~openhtf.core.phase_branches.DiagnosisCondition` is met. A {class}`~openhtf.core.diagnoses_lib.PhaseDiagnoser` attached to a phase turns that phase's record ({class}`~openhtf.core.test_record.PhaseRecord`) into diagnoses, and branches check for them.

The test prompts for a DUT ID, then for a branch: "prototype", "evt", or "dvt". The test run diverges on that choice. For "prototype" it also asks for an observation, and words such as "fire", "smoke", "fail", or "bad" trigger an emergency sub-branch.

The source is also on [GitHub](https://github.com/google/openhtf/blob/master/examples/phase_branches.py).

```{literalinclude} ../../examples/phase_branches.py
:caption: examples/phase_branches.py
:language: python
:lines: 15-
```
