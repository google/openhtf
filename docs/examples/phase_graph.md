# Concurrent phases

A {class}`~openhtf.core.phase_graph.PhaseGraph` runs phases concurrently. After a `power_on` phase the test forks into two lanes: a {class}`~openhtf.core.phase_collections.PhaseSequence` (`download_config`, then `calibrate_sensors`) and a {class}`~openhtf.core.phase_group.PhaseGroup` (`run_self_test`, with a `cleanup_self_test` teardown). Both lanes join before `final_report`. {class}`~openhtf.core.phase_graph.PhaseDependency` declares the dependencies.

Phases in different lanes run on different threads, so a plug they share must protect its own state. The example's `ThreadSafePlug` does this.

Parallel phases are a beta feature, and the API may change. Run the script with `--dump-mermaid` to print the graph as a Mermaid flowchart without running the test.

The source is also on [GitHub](https://github.com/google/openhtf/blob/master/examples/phase_graph.py).

```{literalinclude} ../../examples/phase_graph.py
:caption: examples/phase_graph.py
:language: python
:lines: 15-
```
