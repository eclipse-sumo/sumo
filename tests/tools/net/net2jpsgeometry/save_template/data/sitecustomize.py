import sys


class UnavailableEzdxf:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "ezdxf":
            raise ModuleNotFoundError("No module named 'ezdxf'", name=fullname)


sys.meta_path.insert(0, UnavailableEzdxf())
