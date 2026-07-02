# envdiff/__main__.py
# Enables `python -m envdiff` — used by the npm wrapper's `python3 -m envdiff`
# invocation so Node.js users don't need to know the console-script name.
from envdiff.cli import main

main()
