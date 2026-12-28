"""For a forgotten password: python -m app.reset_password you@example.com"""

import sys
from getpass import getpass

from .accounts import Accounts
from .config import settings


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    accounts = Accounts(settings.accounts_path)
    user = accounts._find("email", sys.argv[1].strip().lower())
    if not user:
        sys.exit("No account has that email.")
    password = getpass("New password (at least 8 characters): ")
    if not 8 <= len(password) <= 200:
        sys.exit("Use 8 to 200 characters.")
    accounts.set_password(user["id"], password)
    print("Password changed. Sign in with the new one.")


if __name__ == "__main__":
    main()
