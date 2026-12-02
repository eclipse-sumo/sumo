import sys


class UnavailablePandas:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "pandas":
            raise ModuleNotFoundError("No module named 'pandas'", name=fullname)


sys.meta_path.insert(0, UnavailablePandas())
