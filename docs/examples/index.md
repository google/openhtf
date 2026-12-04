# Examples

Each example is a runnable script from the [`examples/`](https://github.com/google/openhtf/tree/master/examples) directory. Every page shows the full source. The [examples README](https://github.com/google/openhtf/blob/master/examples/README.md) explains how to run them. Some examples need extra packages, which `pip install "openhtf[examples]"` installs.

For a guided walk-through, see the {doc}`../tutorial`.

## Basics

::::{grid} 1 2 2 3
:gutter: 3

:::{grid-item-card} Hello world
:link: hello_world
:link-type: doc

A test with one phase.
:::

:::{grid-item-card} Measurements
:link: measurements
:link-type: doc

Declare measurements on a phase and set them through `test.measurements`.
:::

:::{grid-item-card} Plugs
:link: with_plugs
:link-type: doc

Plugs give phases access to devices and services.
:::

:::{grid-item-card} Everything together
:link: all_the_things
:link-type: doc

One test that combines plugs, measurements, attachments, and `PhaseOptions`, plus a monitor (`monitors`).
:::

::::

## Controlling execution

::::{grid} 1 2 2 3
:gutter: 3

:::{grid-item-card} Phase groups
:link: phase_groups
:link-type: doc

A `PhaseGroup` has setup, main, and teardown phases.
:::

:::{grid-item-card} Phase branches
:link: phase_branches
:link-type: doc

A `BranchSequence` runs its phases only when a `DiagnosisCondition` is met.
:::

:::{grid-item-card} Concurrent phases
:link: phase_graph
:link-type: doc

A `PhaseGraph` runs phases concurrently.
:::

:::{grid-item-card} Checkpoints
:link: checkpoints
:link-type: doc

A `checkpoint` stops the test if any earlier phase had a failed measurement.
:::

:::{grid-item-card} Repeating a phase
:link: repeat
:link-type: doc

Return `REPEAT` from a phase to run it again, for example after a temporary error.
:::

:::{grid-item-card} Stop on first failure
:link: stop_on_first_failure
:link-type: doc

Stop the test at the first failed phase.
:::

::::

## Output and interface

::::{grid} 1 2 2 3
:gutter: 3

:::{grid-item-card} Skipping canceled test records
:link: ignore_early_canceled_tests
:link-type: doc

Exclude test records from the output callbacks when the test was aborted before a DUT ID was set.
:::

:::{grid-item-card} Web frontend
:link: frontend_example
:link-type: doc

Run a test with the web frontend.
:::

::::

```{toctree}
:hidden:

hello_world
measurements
with_plugs
all_the_things
phase_groups
phase_branches
phase_graph
checkpoints
repeat
stop_on_first_failure
ignore_early_canceled_tests
frontend_example
```
