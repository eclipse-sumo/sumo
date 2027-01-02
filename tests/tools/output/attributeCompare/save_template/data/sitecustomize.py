import sys


class UnavailableLxml:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "lxml":
            raise ModuleNotFoundError("No module named 'lxml'", name=fullname)


sys.meta_path.insert(0, UnavailableLxml())
