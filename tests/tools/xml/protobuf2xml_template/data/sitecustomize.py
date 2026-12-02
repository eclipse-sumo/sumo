import sys


class UnavailableProtobuf:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "google.protobuf":
            raise ModuleNotFoundError("No module named 'google.protobuf'", name=fullname)


sys.meta_path.insert(0, UnavailableProtobuf())
