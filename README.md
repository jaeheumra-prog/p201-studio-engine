# P201 Studio Engine

**기획 → 자산 → 샷 → 생성 → 감독 리뷰 → 타임라인 → 인계**를 연결하는 로컬 제작 워크스페이스입니다.

캐릭터와 공간을 재사용하고, 모델이 바뀌어도 제작 데이터와 생성 이력이 남도록 설계했습니다. 감독의 승인과 선택이 제작의 중심입니다.

[Windows 프로그램 다운로드](https://github.com/jaeheumra-prog/p201-studio-engine/releases) · [다른 컴퓨터 설치 안내](docs/QUICKSTART.md) · [현재 기능과 운영 구조](docs/OPERATIONS.md)

이 저장소는 **비공개**입니다. 본인 또는 초대받은 계정으로 GitHub에 로그인해야 다운로드할 수 있습니다. GitHub는 프로그램 배포에 사용하며 작업 DB와 미디어를 자동 동기화하지 않습니다.

## 가장 빠르게 실행하기

### Windows 실행 패키지

`p201-studio-engine-windows-v0.6.0.zip`을 **먼저 압축 해제**하고 `P201-Studio.exe`를 실행하세요. Python이나 GPU 없이 Mock/Manual 기능을 사용합니다. 자동으로 열린 브라우저에서 `http://127.0.0.1:8201`을 사용합니다. 콘솔을 닫으면 서버가 종료됩니다.

프로그램 옆 `data/`가 데이터 폴더입니다. 프로그램 폴더는 문서 등 쓰기 가능한 위치에 두세요. 업데이트 전에 프로젝트 ZIP을 내보내거나 프로그램 종료 후 `data/` 전체를 복사하세요. `_internal/`을 삭제하거나 EXE만 따로 옮기면 안 됩니다.

### 소스 ZIP 또는 Git clone

Python **3.11–3.14**가 필요합니다. 이 컴퓨터에서는 Python 3.12 / Windows x64로 검증했습니다. GitHub Actions의 Windows·Ubuntu·macOS 자동 테스트와 Windows 패키지 빌드가 통과했습니다. 다른 OS의 대화형 설치·화면 사용과 Docker 실행은 미검증입니다.

```bash
git clone https://github.com/jaeheumra-prog/p201-studio-engine.git
cd p201-studio-engine
```

비공개 저장소 clone에는 GitHub 인증이 필요합니다. GitHub의 **Code → Download ZIP**은 소스이며, Python이 없는 Windows에서는 Releases의 실행 패키지를 받으세요. 소스 ZIP 사용 시 압축을 푼 프로젝트 폴더에서 다음을 실행합니다.

함께 제공되는 Git bundle은 원격 저장소 없이 clone할 수 있습니다: `git clone /path/to/p201-studio-engine-v0.6.0.bundle p201-studio-engine`. 이후 본인의 GitHub 저장소 주소를 origin으로 설정하면 됩니다.

Windows: `Run-P201.bat`를 더블클릭합니다. 첫 실행에는 인터넷으로 의존성을 설치합니다.

macOS/Linux:

```bash
sh run.sh
```

직접 설치:

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: . .venv/bin/activate
python -m pip install -r requirements.lock
python -m pip install --no-deps -e .
p201
```

포트 변경: `p201 --port 8202`. 데이터 위치 변경: `p201 --data-dir /path/to/data`. 자동 브라우저 열기 해제: `p201 --no-browser`.

## 5분 사용 흐름

1. **OBLIVIATE 예제로 시작**을 누릅니다. 예제에는 실제 AI 영상이나 외부 아트워크가 없습니다.
2. **자산 라이브러리**에서 캐릭터·공간·스타일을 편집하고 레퍼런스 파일을 추가합니다.
3. **샷 보드**에서 샷을 고르고 구도·액션·길이·시드·후보 수를 편집합니다. 프롬프트 보기에서 상속 결과를 확인합니다.
4. `Mock`으로 생성하면 명확히 표시된 PNG 도형 스토리보드가 생성됩니다. 실제 영상은 `Manual`로 등록하거나 ComfyUI를 연결합니다.
5. **감독 리뷰**에서 테이크를 비교하고 승인·제외·수정 요청을 기록합니다.
6. **타임라인**에서 순서, 사용할 테이크, 인점과 길이를 바꾸고 저장합니다.
7. **내보내기**에서 미디어 포함 ZIP, JSON, OTIO 또는 편집 프리뷰 MP4를 받습니다.

## 구현 범위

| 영역 | 현재 동작 |
| --- | --- |
| Core protocol | Pydantic 모델, 관계 검증, JSON Schema 15종 |
| Production hierarchy | Project / Sequence / Scene / Shot / Take / Asset |
| Persistence | SQLite, 버전 이력, 이전 버전 복원, 수정 충돌 감지 |
| Assets | 캐릭터, 공간, 스타일, 소품, 오디오, 워크플로, 3D 메타데이터와 파일 참조 |
| Style | Studio → Project → Sequence → Scene → 명시적 Style asset → Shot 상속 |
| Planner | 규칙 기반 또는 선택형 Chat Completions 연결, 검증된 미리보기 후 추가 |
| Prompt compiler | 캐릭터·공간·카메라·조명·스타일 결합, 시드와 프롬프트 이력 |
| Router | 조건에 따라 T2V / I2V / 3D-guided / V2V / CG 권고 |
| Adapters | Mock PNG / Manual 가져오기 / ComfyUI HTTP API / 선택형 Blender previs |
| Review | 테이크 선택, 무음 A/B 비교·공통 시간·인점·속도, 최종 승인과 유지·변경 기록 |
| Technical QC | 이미지 해상도·화면비, 영상 길이·FPS·첫 프레임 디코딩을 실제 파일로 검사 |
| Scene management | 시퀀스·장면 생성과 편집, 계층별 스타일 override |
| References | 등록 파일 선택 또는 업로드로 시작/끝 프레임·Depth/Pose·원본 영상 연결 |
| Batch / retry | 누락된 Mock 스토리보드 최대 32샷 일괄 생성, 실패/취소 작업 동일 설정 재시도 |
| Timeline | 클립 순서·인점·길이·테이크 선택, 오디오 배치·트림·게인·페이드 |
| Export | JSON, 미디어 포함 ZIP, OpenTimelineIO, FFmpeg MP4 및 등록 오디오 믹스 |

**클라우드 영상 모델, 음성·음악 생성, 얼굴 유사도·시간 일관성 AI 평가, 팀 로그인·동기화, 최종 마스터 납품은 미구현**입니다. 관련 데이터 필드가 존재하는 것과 해당 기능의 실행을 구분합니다. 모델 조건 지원과 편집기 호환성은 사용하는 환경에서 확인해야 합니다.

기술 검사는 실제 파일 규격과 첫 프레임 읽기 결과를 표시하며, 전체 영상의 손상 여부나 인물·스타일·시간 일관성을 보증하지 않습니다. 경고가 있어도 최종 선택은 감독이 합니다. 재시도는 원래 입력 스냅샷과 시드를 사용해 새 실행 이력을 만듭니다. 외부 생성 재시도에는 샷 승인이 필요하며 서비스 비용이 다시 발생할 수 있습니다.

## ComfyUI 연결

[연결 안내](docs/COMFYUI.md)를 따릅니다. 워크플로는 사용자가 설치한 모델·custom node에 맞춰야 합니다. 특정 유료 API 또는 외부 모델을 자동 호출하지 않습니다. ComfyUI의 실제 GPU 생성은 접속 가능한 서버가 제공되지 않아 검증하지 않았으며, HTTP 계약은 가상 서버 테스트로 검증했습니다.

## 다른 컴퓨터로 이동

앱의 **내보내기 → 프로젝트 ZIP**을 내려받고, 다른 컴퓨터의 P201 앱에서 **가져오기**로 선택합니다. 미디어를 새 ID로 복사하며 원본 프로젝트와 충돌하지 않습니다. JSON만으로는 외부 미디어를 옮기지 못합니다. OTIO는 ZIP을 해제한 `project.json` 옆에 두면 `media/` 상대 경로가 연결됩니다.

## Docker

```bash
docker compose up --build
```

`127.0.0.1:8201`에만 포트를 공개하고 named volume에 데이터를 보존합니다. Docker 엔진은 이 컴퓨터에 없으므로 로컬 이미지 빌드는 아직 실행하지 않았습니다.

## 개발 및 검증

```bash
python -m pip install -e '.[dev]'
python -m pytest -q
python -m ruff check src tests scripts
# 개발 검증에만 Node.js 필요
node --test tests/compare.test.cjs
python -m build
python scripts/package_source.py
# Windows에서 실행파일 생성
python scripts/build_windows.py
```

후보의 A/B 시간 비교와 승인 방법은 [감독 리뷰 안내](docs/REVIEW.md)를 참고하세요.

LLM 서버 연결과 전송·검증 범위는 [플래너 안내](docs/PLANNER.md)를 참고하세요. 실제 모델 서버는 계약 테스트 외에 연결 검증 전입니다.

Blender의 설치 조건·지원 범위와 다른 컴퓨터 실행은 [Blender 안내](docs/BLENDER.md)를 참고하세요. 프로토콜 1.0 자료는 1.1로 자동 업그레이드하며 새 자료는 새 앱 버전에서 여세요.

API 문서: 실행 중인 앱의 `/docs`. 프로토콜: `/api/schemas`. 예제 데이터: [examples/obliviate.json](examples/obliviate.json).

프로젝트 구조와 설계 제약은 [ARCHITECTURE.md](docs/ARCHITECTURE.md), GitHub 업로드는 [GITHUB.md](docs/GITHUB.md)를 참고하세요.

## 데이터와 실행 조건

기본 주소는 로컬 루프백입니다. 개인용 도구이며 인증·팀 권한이 없으므로 공용 서버에 직접 노출하지 마세요. 의존성 초기 설치 외에는 Mock/Manual 모드가 인터넷 없이 동작합니다. 생성 모델은 별도 설치·GPU·서비스 권한이 필요합니다. 새 미디어 파일 업로드는 최대 512 MiB, ZIP 해제 후 합계는 최대 1 GiB, 프리뷰 타임라인은 최대 10분입니다.

프리뷰는 **1280×720**, 타임라인 FPS를 사용합니다. 샷의 화면비·렌즈·길이 값은 연출 의도이며 모델의 물리적 정확도를 보장하지 않습니다. 등록된 오디오는 트림·게인·페이드를 반영해 AAC stereo로 믹싱하며, 오디오가 없으면 무음입니다. 자세한 사용법은 [오디오 안내](docs/AUDIO.md)를 참고하세요.

코드는 [MIT License](LICENSE), 의존성은 [제3자 고지](THIRD_PARTY_NOTICES.md)를 따릅니다. 사용자 미디어와 자산의 권리는 원권리자에게 있습니다.

GitHub 업로드 시 자동 검증 기록: [Windows·Ubuntu·macOS 및 Windows 패키지 빌드 성공](https://github.com/jaeheumra-prog/p201-studio-engine/actions/runs/52082817052). 이 기록은 해당 코드 커밋의 자동 검사이며 실제 모델 생성과 다른 기기의 대화형 사용 검증은 별개입니다.
