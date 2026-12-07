import os
from pathlib import Path

_env_file = Path(__file__).resolve().parent.parent / ".env.production"
if _env_file.is_file():
    for _line in _env_file.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _key, _value = _line.split("=", 1)
            os.environ[_key.strip()] = _value.strip().strip('"').strip("'")

import os
from django.core.wsgi import get_wsgi_application
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "opengrow.settings")
application = get_wsgi_application()
