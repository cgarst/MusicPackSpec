"""PyInstaller entry script: the package uses relative imports, so it cannot be run as a script itself."""

from mpak_manager.__main__ import main

raise SystemExit(main())
