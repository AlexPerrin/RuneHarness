import os

os.environ["HD_SWEEP"] = os.devnull   # no test starts the machine's sweep: store.sweep runs this in its place
