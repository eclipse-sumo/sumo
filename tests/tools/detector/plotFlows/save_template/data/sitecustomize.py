import os
import sys


class UnavailableMatplotlib:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "matplotlib":
            raise ModuleNotFoundError("No module named 'matplotlib'", name=fullname)


sys.path.insert(0, os.path.join(os.environ["SUMO_HOME"], "tools"))
sys.meta_path.insert(0, UnavailableMatplotlib())
