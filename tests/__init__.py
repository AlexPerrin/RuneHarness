import atexit
import os
import shutil
import tempfile

os.environ["HD_SWEEP"] = os.devnull   # no test starts the machine's sweep: store.sweep runs this in its place
os.environ["HD_STATE"] = tempfile.mkdtemp(prefix="hd-state-")   # nor writes in a harness's state/: this process and what it starts have their own
atexit.register(shutil.rmtree, os.environ["HD_STATE"], ignore_errors=True)
