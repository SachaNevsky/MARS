"""Replace the JWT_SECRET line in .env with the value passed as argv[1].

Used by setup.sh. Kept as a standalone file to avoid fragile nested
heredocs in the shell script.
"""

import pathlib
import re
import sys

if len(sys.argv) != 2:
    print("usage: _set_jwt_secret.py <secret>", file=sys.stderr)
    sys.exit(1)

secret = sys.argv[1]
env_path = pathlib.Path(".env")
text = env_path.read_text()
text = re.sub(
    r"^JWT_SECRET=.*$",
    f"JWT_SECRET={secret}",
    text,
    flags=re.MULTILINE,
)
env_path.write_text(text)
