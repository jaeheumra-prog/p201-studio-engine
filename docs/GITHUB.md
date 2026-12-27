# GitHub 저장소와 배포

배포 저장소는 https://github.com/jaeheumra-prog/p201-studio-engine 입니다. 사용자가 선택한 **비공개 저장소**이며 본인 또는 초대받은 계정만 접근할 수 있습니다. 사용자 미디어, DB, 가상환경, 빌드 폴더와 비밀키는 `.gitignore`와 소스 ZIP allowlist로 제외합니다.

다른 컴퓨터에서 소스를 받으려면 GitHub에 로그인하거나 Git 인증을 완료한 뒤 clone합니다.

```bash
git clone https://github.com/jaeheumra-prog/p201-studio-engine.git
cd p201-studio-engine
```

기존 로컬 소스에서 원격 주소는 `git remote -v`로 확인합니다. 정상적인 GitHub 로그인 또는 SSH 인증을 사용하고 키를 코드·README·URL에 넣지 마세요. 수정한 코드는 검토·검증 후 `git push origin main`으로 올립니다.

다른 컴퓨터에서는 `git clone` 후 Windows `Run-P201.bat`, macOS/Linux `sh run.sh`를 실행합니다. `.github/workflows/ci.yml`은 Windows/macOS/Linux 테스트와 Windows 실행파일 artifact 빌드를 정의합니다. 초기 GitHub 업로드의 Windows·Ubuntu·macOS 테스트와 Windows 패키지 빌드는 성공했습니다. 이후 변경에서도 Actions 결과를 확인하세요. 자동 검사와 각 기기의 대화형 사용 검증은 구분합니다.

실행 패키지는 [Releases](https://github.com/jaeheumra-prog/p201-studio-engine/releases)에서 받습니다. GitHub의 Code → Download ZIP은 소스입니다. 릴리스 파일을 갱신할 때는 테스트·실행파일 검증·체크섬과 제3자 라이선스/FFmpeg 고지를 함께 유지합니다.

설치·백업은 [QUICKSTART.md](QUICKSTART.md), 현재 기능·운영 방식은 [OPERATIONS.md](OPERATIONS.md)를 참고하세요. 다른 사용자의 접근 권한 변경이나 초대는 저장소 소유자가 별도로 관리합니다.
