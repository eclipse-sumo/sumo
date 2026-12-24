import sys


class UnavailablePlotDependencies:
    def find_spec(self, fullname, path=None, target=None):
        if fullname in ("matplotlib", "shapely"):
            raise ModuleNotFoundError("No module named '%s'" % fullname, name=fullname)


sys.meta_path.insert(0, UnavailablePlotDependencies())
