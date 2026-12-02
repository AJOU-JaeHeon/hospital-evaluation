"""서버 실행. python -m 웹.실행
내 컴퓨터(127.0.0.1)에서만 받고, 접근 로그를 끈다(좌표가 담긴 요청이 로그에 남지 않게)."""
import uvicorn


def main():
    uvicorn.run("웹.main:app", host="127.0.0.1", port=8000, access_log=False)


if __name__ == "__main__":
    main()
