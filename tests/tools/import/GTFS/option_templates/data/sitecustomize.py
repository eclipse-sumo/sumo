import sys


class UnavailableGTFSDependencies:
    def find_spec(self, fullname, path=None, target=None):
        if fullname in ("pandas", "rtree"):
            raise ModuleNotFoundError("No module named '%s'" % fullname, name=fullname)


sys.meta_path.insert(0, UnavailableGTFSDependencies())
