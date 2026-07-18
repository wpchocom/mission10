import asyncio
import sys

from sqlalchemy import select

from app.core.security import generate_temp_password, hash_password
from app.db.base import async_session_factory
from app.models.user import User


async def create_admin(username: str) -> None:
    async with async_session_factory() as db:
        existing = await db.execute(select(User).where(User.username == username))
        if existing.scalar_one_or_none() is not None:
            print(f"오류: '{username}' 계정이 이미 존재합니다.", file=sys.stderr)
            raise SystemExit(1)

        temp_password = generate_temp_password()
        user = User(
            username=username,
            password_hash=hash_password(temp_password),
            role="admin",
            must_change_password=True,
        )
        db.add(user)
        await db.commit()

    print("관리자 계정이 생성되었습니다. 아래 정보를 안전하게 전달하고 이 출력은 즉시 삭제하세요.")
    print(f"  아이디: {username}")
    print(f"  임시 비밀번호: {temp_password}")
    print("최초 로그인 시 비밀번호 변경과 TOTP 등록이 강제됩니다.")


def main() -> None:
    username = input("생성할 관리자 아이디를 입력하세요: ").strip()
    if not username:
        print("아이디를 입력해야 합니다.", file=sys.stderr)
        raise SystemExit(1)
    asyncio.run(create_admin(username))


if __name__ == "__main__":
    main()
