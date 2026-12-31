# Getting started

An OpenHTF test is a Python program that creates a {class}`~openhtf.core.test_descriptor.Test` from a list of phases and calls `execute()`.

## Concepts

DUT
: The device under test. Each test run needs a DUT ID, which you can set in code or prompt the operator for.

Test
: A series of phases performed on a DUT. A test run is one execution of a test.

Phase
: A callable that takes the `test` object as its first argument. It records measurements, logs, and attachments through that object.

Measurement
: A named value a phase records. A measurement can have validators, such as a range. If a measurement fails validation, the test run fails.

Attachment
: Binary data linked to the test record, with an optional MIME type.

Plug
: A class that gives phases access to a device or service, such as a power supply. OpenHTF creates plugs before the phases run and tears them down afterward.

Station
: A test, identified by name, that runs repeatedly. The web frontend lists tests as stations.

## Your first test

The `hello_world.py` example defines one phase with one measurement, writes the result to a JSON file, and prompts for a DUT ID:

```{literalinclude} ../examples/hello_world.py
:language: python
:start-at: import os.path
```

Run it, then open the JSON file it writes to see the test record:

```shell
python examples/hello_world.py
```

## Next steps

- {doc}`tutorial` walks through testing a resistor.
- {doc}`examples/index` has runnable scripts for measurements, plugs, phase groups and more.
- {doc}`event_sequence` lists what runs, in order, during a test.
- {doc}`api/index` documents the classes and functions.
