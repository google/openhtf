# Repeating a phase

Return {attr}`PhaseResult.REPEAT <openhtf.core.phase_descriptor.PhaseResult.REPEAT>` from a phase to run it again, for example after a temporary error. Set {attr}`PhaseOptions.repeat_limit <openhtf.core.phase_descriptor.PhaseOptions.repeat_limit>` on {class}`~openhtf.core.phase_descriptor.PhaseOptions` to limit the number of repeats.

The source is also on [GitHub](https://github.com/google/openhtf/blob/master/examples/repeat.py).

```{literalinclude} ../../examples/repeat.py
:caption: examples/repeat.py
:language: python
:lines: 14-
```
