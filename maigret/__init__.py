"""Maigret"""

__title__ = 'Maigret'
__package__ = 'maigret'
__author__ = 'Soxoj'
__author_email__ = 'soxoj@protonmail.com'


from .__version__ import __version__
try:
    from .checking import maigret as search
except ImportError as e:
    # Name the module that is actually missing: a distribution build has no
    # pip, and "pip install -U maigret" does not tell anyone which library to
    # install (https://bugs.kali.org/view.php?id=9841).
    missing = getattr(e, 'name', None) or str(e)
    raise ImportError(
        f"Maigret cannot start: the Python module {missing} is not installed.\n\n"
        "If installed from a distribution package, install the package that "
        "provides it.\n\n"
        "If installed from PyPI:\n"
        "    pip install -U maigret\n\n"
        "If running from a cloned repository:\n"
        "    pip install -e .\n\n"
        "Then run Maigret as:\n"
        "    python -m maigret <username>"
    ) from e
from .maigret import main as cli
from .sites import MaigretEngine, MaigretSite, MaigretDatabase
from .notify import QueryNotifyPrint as Notifier
