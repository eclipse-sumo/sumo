import sys


class UnavailableNumpy:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "numpy":
            raise ModuleNotFoundError("No module named 'numpy'", name=fullname)


sys.meta_path.insert(0, UnavailableNumpy())
