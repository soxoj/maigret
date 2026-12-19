#! /usr/bin/env python3

"""
Maigret entrypoint
"""

import asyncio
import sys

from .maigret import debug_requested, main, print_crash_message

if __name__ == "__main__":
    # This is the documented way to run Maigret from a checkout
    # ("python -m maigret"), and it has to fail the way the `maigret` console
    # script does: a one-line message instead of a traceback, and the same
    # SIGINT code.
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        # First Ctrl+C is caught inside main() (search loop → falls through to
        # report generation with partial results). A *second* Ctrl+C during
        # report generation, or any uncaught Ctrl+C before the search loop runs,
        # reaches asyncio.run as KeyboardInterrupt — exit with the conventional
        # SIGINT code (130) instead of dumping a traceback.
        print('\nMaigret interrupted.', file=sys.stderr)
        sys.exit(130)
    except SystemExit:
        # argparse exits 0 for --help and 2 for a bad argument; neither is a crash.
        raise
    except Exception as e:
        if debug_requested():
            raise
        print_crash_message(e)
        sys.exit(1)
