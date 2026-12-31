# Phase groups

A {class}`~openhtf.core.phase_group.PhaseGroup` has setup, main, and teardown phases. If a phase returns a terminal result, OpenHTF skips the rest of the group, and the teardown phases still run once the group's setup phases succeed. See {doc}`../event_sequence` for the exact rules.

The source is also on [GitHub](https://github.com/google/openhtf/blob/master/examples/phase_groups.py).

```{literalinclude} ../../examples/phase_groups.py
:caption: examples/phase_groups.py
:language: python
:lines: 14-
```
