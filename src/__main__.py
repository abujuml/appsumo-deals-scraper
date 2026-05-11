import asyncio
import sys
import os

# Ensure src/ directory is on the path for sibling imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from main import main

asyncio.run(main())
