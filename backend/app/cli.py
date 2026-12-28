import argparse
import getpass
import json
from datetime import datetime

from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.security import generate_token, hash_secret, hash_token, verify_secret
from app.models import Manager, PilotInvite


def create_invite(note: str | None, as_json: bool) -> int:
    code = generate_token()
    with SessionLocal() as session:
        session.add(PilotInvite(code_hash=hash_token(code), note=note))
        session.commit()
    if as_json:
        print(json.dumps({"invite_code": code}, ensure_ascii=False))
    else:
        print(code)
    return 0


def reset_password(username: str, password: str | None) -> int:
    value = password or getpass.getpass("新密码: ")
    if len(value) < 8:
        raise SystemExit("密码至少需要 8 个字符")
    with SessionLocal() as session:
        manager = session.scalar(select(Manager).where(Manager.username == username))
        if manager is None:
            raise SystemExit("账号不存在")
        manager.password_hash = hash_secret(value)
        session.commit()
    print("密码已重置")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    subparsers = parser.add_subparsers(dest="command", required=True)

    invite_parser = subparsers.add_parser("create-invite")
    invite_parser.add_argument("--note")
    invite_parser.add_argument("--json", action="store_true")

    reset_parser = subparsers.add_parser("reset-password")
    reset_parser.add_argument("--username", required=True)
    reset_parser.add_argument("--password")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    if args.command == "create-invite":
        return create_invite(args.note, args.json)
    if args.command == "reset-password":
        return reset_password(args.username, args.password)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
