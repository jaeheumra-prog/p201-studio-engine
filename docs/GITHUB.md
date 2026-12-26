# GitHub 업로드

소스는 로컬 Git 저장소로 초기화합니다. 원격 저장소 생성·공개 업로드는 수행하지 않습니다. 사용자 미디어, DB, 가상환경, 빌드 폴더와 비밀키는 `.gitignore`와 소스 ZIP의 allowlist로 제외합니다.

1. GitHub에서 원하는 계정 아래 빈 `p201-studio-engine` 저장소를 만드세요. 공개 범위는 사용자가 선택합니다. README를 자동 생성하지 않은 빈 저장소가 간단합니다.
2. 프로젝트 폴더에서 본인의 원격 주소를 연결합니다.

```bash
git remote add origin https://github.com/YOUR-ACCOUNT/p201-studio-engine.git
git push -u origin main
```

이미 `origin`이 있다면 먼저 `git remote -v`를 확인하고 자신의 저장소가 맞는지 확인하세요. 인증은 GitHub의 정상 로그인 또는 SSH 설정을 사용합니다. 키를 코드나 README에 넣지 마세요.

다른 컴퓨터에서는 `git clone` 후 Windows `Run-P201.bat`, macOS/Linux `sh run.sh`를 실행합니다. `.github/workflows/ci.yml`은 Windows/macOS/Linux 테스트와 Windows 실행파일 artifact 빌드를 정의합니다. 업로드 후 원격 Actions 결과를 확인해야 하며, 로컬 통과가 원격 CI 실행을 의미하지 않습니다.

실행 패키지는 Git 이력에 넣기보다 GitHub Releases에 ZIP을 첨부하세요. 제3자 라이선스와 FFmpeg 바이너리 고지를 함께 유지하세요.
