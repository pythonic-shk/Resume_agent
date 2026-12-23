# Test configuration lives in pyproject.toml (pythonpath = src).


def pytest_configure(config):
    # PyMuPDF's SWIG bindings trigger these on Python 3.9-3.11; they come from the library
    # itself, not from our code, and they are harmless.
    config.addinivalue_line(
        "filterwarnings",
        r"ignore:builtin type (SwigPyPacked|SwigPyObject|swigvarlink) has no __module__ attribute"
        r":DeprecationWarning",
    )
