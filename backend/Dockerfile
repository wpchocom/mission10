FROM python:3.12-slim

WORKDIR /app

# asyncpg/cryptography/argon2-cffi/Pillow(qrcode[pil])는 모두 manylinux 사전 빌드 wheel을
# 제공하므로 libpq-dev/gcc 같은 빌드 도구가 필요 없다(불필요한 apt 네트워크 의존 제거).
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
