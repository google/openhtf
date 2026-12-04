# Core

Most test code uses the names exported from the top-level `openhtf` package, conventionally imported as `htf`.

## Tests

```{eval-rst}
.. automodule:: openhtf.core.test_descriptor
   :members: Test, TestOptions, TestApi
```

## Phases

```{eval-rst}
.. automodule:: openhtf.core.phase_descriptor
   :members: PhaseDescriptor, PhaseOptions, PhaseResult, measures, diagnose
   :exclude-members: name
.. automodule:: openhtf.core.phase_collections
   :members: PhaseSequence, Subtest
.. automodule:: openhtf.core.phase_group
   :members:
.. automodule:: openhtf.core.phase_branches
   :members: BranchSequence, DiagnosisCondition
.. automodule:: openhtf.core.phase_graph
   :members: PhaseGraph, PhaseDependency
.. automodule:: openhtf.core.monitors
   :members: monitors
.. autofunction:: openhtf.util.checkpoints.checkpoint
```

## Measurements

```{eval-rst}
.. automodule:: openhtf.core.measurements
   :members: Measurement, Dimension
```

## Test records

```{eval-rst}
.. automodule:: openhtf.core.test_record
   :members:
```

## Diagnoses

```{eval-rst}
.. automodule:: openhtf.core.diagnoses_lib
   :members:
```
