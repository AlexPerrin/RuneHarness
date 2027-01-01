import atexit
import os
import shutil
import tempfile

os.environ["HD_SWEEP"] = os.devnull   # no test starts the machine's sweep: store.sweep runs this in its place
OWN = tempfile.mkdtemp(prefix="hd-tests-")   # nor writes in a harness's state/, nor waits in the machine's queue: this process and what it starts have their own
atexit.register(shutil.rmtree, OWN, ignore_errors=True)
os.environ.update(HD_STATE=f"{OWN}/state", HD_SLOTS=f"{OWN}/slots")
