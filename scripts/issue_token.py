import argparse

from app.database import SessionLocal
from app.models import User
from app.security import issue_demo_token


def main() -> None:
    parser = argparse.ArgumentParser(description="Issue a local demo identity token")

    parser.add_argument("user_id")

    args = parser.parse_args()

    with SessionLocal() as session:
        user = session.get(User, args.user_id)

        if user is None:
            parser.error("Unknown synthetic user")

    print(issue_demo_token(args.user_id))


if __name__ == "__main__":
    main()
