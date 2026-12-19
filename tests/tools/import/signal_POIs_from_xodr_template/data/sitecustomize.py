import sys


class UnavailableDependencies:
    def find_spec(self, fullname, path=None, target=None):
        if fullname in ("numpy", "lxml"):
            raise ModuleNotFoundError("No module named '%s'" % fullname, name=fullname)


sys.meta_path.insert(0, UnavailableDependencies())
