"""Ensure importing main during test discovery cannot open a configured deployment DB."""

import os
import tempfile

_root = tempfile.TemporaryDirectory(prefix="factnest-tests-")
os.environ.update(
    FACT_HOME=_root.name,
    DATABASE_URL="sqlite:///" + _root.name + "/bootstrap.db",
    GENERATOR="extractive",
)
