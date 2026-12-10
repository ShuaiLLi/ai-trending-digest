"""支持 `python -m ai_trending_digest` 直接运行。"""

import sys

from .main import main

if __name__ == "__main__":
    sys.exit(main())
