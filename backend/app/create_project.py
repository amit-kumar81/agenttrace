"""Create a project from the command line, inside the backend folder:

    python -m app.create_project "Order bot"
"""

import sys

from .db import open_pool
from .keys import create_project

if __name__ == "__main__":
    if len(sys.argv) != 2 or not sys.argv[1].strip():
        sys.exit('Usage: python -m app.create_project "Project name"')
    with open_pool() as pool, pool.connection() as db:
        key = create_project(db, sys.argv[1].strip())
    print("Project key (save it now, it can't be shown again):")
    print(key)
