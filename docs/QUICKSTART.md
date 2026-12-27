# 다른 컴퓨터에서 다운로드하고 실행하기

저장소: https://github.com/jaeheumra-prog/p201-studio-engine

**비공개 저장소**이므로 GitHub에 본인 계정으로 로그인하거나, 저장소에 초대받은 계정으로 접근해야 합니다. 링크만 전달해도 누구나 다운로드하는 방식은 아닙니다.

## Windows: Python 없이 실행

1. 저장소의 [Releases](https://github.com/jaeheumra-prog/p201-studio-engine/releases)에서 `p201-studio-engine-windows-v0.6.0.zip`을 다운로드합니다. GitHub의 **Code → Download ZIP**은 소스이며 EXE 패키지가 아닙니다.
2. ZIP을 문서 폴더 등 쓰기 가능한 위치에 전부 압축 해제합니다.
3. `P201-Studio` 폴더 안의 `P201-Studio.exe`를 실행합니다. `_internal` 폴더와 EXE를 함께 유지하세요.
4. 자동으로 열린 브라우저에서 `http://127.0.0.1:8201`에 접속합니다. 브라우저가 열리지 않으면 주소를 직접 입력합니다.
5. **OBLIVIATE 예제로 시작 → 샷 보드 → Mock 생성 → 감독 리뷰 → 승인 → 타임라인 → 내보내기** 순서로 첫 작업을 해보세요.

일반 실행에는 Python·Node.js·GPU가 필요 없습니다. Mock은 도형 스토리보드이며 실제 AI 영상 모델이 아닙니다. 외부 생성 기능은 해당 서버와 모델을 별도로 준비합니다.

프로그램 콘솔 창을 닫으면 로컬 서버가 종료됩니다. 데이터는 `P201-Studio/data/`에 남습니다. EXE만 따로 복사하거나 ZIP 안에서 바로 실행하지 마세요.

포트를 바꾸거나 데이터 위치를 직접 정하려면 PowerShell에서 프로그램 폴더를 연 뒤 실행합니다.

```powershell
.\P201-Studio.exe --port 8202
.\P201-Studio.exe --data-dir 'D:\P201-data'
```

포트를 바꾼 경우 브라우저에서도 `http://127.0.0.1:8202`처럼 같은 포트를 사용합니다.

## Git clone 또는 소스 ZIP으로 실행

Python 3.11–3.14가 필요합니다. 실제 검증 환경은 Windows x64 / Python 3.12입니다. Windows·Ubuntu·macOS의 GitHub Actions 자동 테스트와 Windows 패키지 빌드가 통과했습니다. macOS/Linux의 직접 설치·대화형 화면 사용과 Docker 실행은 미검증입니다.

```powershell
git clone https://github.com/jaeheumra-prog/p201-studio-engine.git
cd p201-studio-engine
.\Run-P201.bat
```

비공개 저장소 clone에는 GitHub 인증이 필요합니다. GitHub의 정상 로그인 안내를 따르세요. 암호나 토큰을 clone URL에 붙여 저장하지 마세요.

Git을 사용하지 않으려면 저장소 **Code → Download ZIP**으로 소스를 받고, 압축을 푼 폴더의 `Run-P201.bat`를 실행합니다. 첫 실행에는 인터넷으로 Python 의존성을 설치하므로 시간이 걸릴 수 있습니다. 이후 같은 환경에서는 재사용합니다. Node.js는 개발 테스트용이며 프로그램 실행에는 필요하지 않습니다.

macOS/Linux에서는 같은 소스 폴더에서 다음을 실행합니다.

```bash
sh run.sh
```

직접 설치할 때는 다음 순서를 사용합니다.

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux에서는 위 줄 대신: . .venv/bin/activate
python -m pip install -r requirements.lock
python -m pip install --no-deps -e .
p201
```

소스 실행의 기본 데이터 폴더는 저장소 안의 `data/`입니다. 프로그램 ZIP의 데이터 폴더와 별개입니다.

## 작업 데이터를 새 컴퓨터로 옮기기

1. 기존 컴퓨터의 P201에서 **내보내기 → 프로젝트 ZIP**을 받습니다.
2. 새 컴퓨터에서 P201을 실행합니다.
3. **가져오기**에서 프로젝트 ZIP을 선택합니다. 프로젝트와 미디어가 새 ID로 복원됩니다.
4. LLM·ComfyUI·Blender 연결 설정과 API 키 환경변수는 새 컴퓨터에서 별도로 설정합니다.

프로젝트 JSON만으로는 영상·이미지·오디오가 함께 이동하지 않습니다. 프로그램 ZIP을 내려받는 것만으로 기존 작업이 복사되지 않으며, GitHub에는 작업 DB와 사용자 미디어를 자동 업로드하지 않습니다.

## 업데이트와 백업

- 실행 패키지는 먼저 프로젝트 ZIP을 백업하고 앱을 종료한 뒤 새 버전을 별도 폴더에 압축 해제해 실행합니다. 프로젝트 ZIP을 가져오면 기존 프로그램 폴더를 그대로 보존할 수 있습니다.
- 앱을 종료한 상태에서 `data/` 전체를 복사하는 방법도 있습니다. 실행 중 SQLite 파일 하나만 복사하는 방식은 피하세요.
- 소스 사용자는 변경 사항을 보관하고 앱을 종료한 뒤 `git pull --ff-only`로 갱신합니다. Python 의존성이 바뀌면 `python -m pip install -r requirements.lock`과 `python -m pip install --no-deps -e .`를 다시 실행합니다.
- 프로그램 교체 후 브라우저를 새로고침합니다. 데이터 버전이 더 새로운 백업은 같은 버전 또는 더 새로운 P201에서 여세요.

## 자주 만나는 상황

| 증상 | 확인할 내용 |
| --- | --- |
| GitHub에서 404가 표시됨 | 올바른 GitHub 계정으로 로그인했는지, 비공개 저장소 접근 권한이 있는지 확인 |
| `127.0.0.1:8201` 연결 안 됨 | 해당 컴퓨터에서 EXE/실행기가 실행 중인지, 콘솔 오류와 포트 확인 |
| 포트가 사용 중이라고 나옴 | 기존 P201을 종료하거나 `--port 8202` 등 다른 포트 사용 |
| Python이 없다고 표시됨 | 소스 대신 Windows 실행 ZIP 사용, 또는 Python 3.11–3.14 설치 |
| 실행파일 옆 파일이 없다고 나옴 | ZIP 전체를 다시 해제하고 `_internal` 폴더를 함께 유지 |
| ComfyUI/LLM이 연결되지 않음 | 해당 서버 실행, base URL·모델·워크플로·키 환경변수 확인 |
| Blender를 찾지 못함 | 별도 설치 후 실행파일 경로 설정, 또는 Blender 작업 ZIP을 설치된 컴퓨터로 이동 |

현재 기능과 운영 구조는 [OPERATIONS.md](OPERATIONS.md), 기능별 상세 설정은 [README](../README.md)를 참고하세요.
