# P201 Studio Engine 작업 기록

2026-12-26, Asia/Seoul. 사용자 요청: 기존 P201 프로젝트 복기 대화의 제작 프레임워크를 구현하고 다른 컴퓨터에서 clone/ZIP으로 실행 가능하도록 패키징. 22시 구현 범위 및 보고서 작성.

## 확정 범위
- Python Pydantic 프로토콜 및 JSON Schema, SQLite 영속 저장과 버전 이력
- Project → Sequence → Scene → Shot → Take, 자산 레퍼런스 및 스타일 상속
- Script planner baseline, Prompt Compiler, workflow router
- Mock / Manual / ComfyUI 어댑터와 승인 기반 생성
- 브라우저 UI, 리뷰, 타임라인, JSON/ZIP/OTIO/무음 MP4 내보내기
- Windows 실행 스크립트, macOS/Linux 스크립트, Docker, GitHub CI, 소스 ZIP, Windows 실행파일 빌드
- 실제 외부 모델/서비스는 설치·접속 정보가 없으므로 실제 사용 가능 여부와 통합 테스트를 구분

## 일정
- 20분 주기 이어하기 heartbeat: b1ac6a3f-b64c-402f-871e-e66c30eccaa2
- 22시 보고 heartbeat: 2913961a-16af-4dd8-8a7d-422cbcb4d708
- 한국 시간 22:00 이후 신규 구현 중단 및 최종 보고. 계정 사용량 한도와 PC 종료를 우회할 수 없음.

## 진행
- 참조 대화 2개 turn 읽음. 최신 답변은 공급 도구의 20,000자 제한으로 끝부분 UI HTML이 잘렸지만 핵심 요구사항 1~10절은 확인.
- 작업 폴더는 새 폴더이며 기존 코드 없음. Python 3.12, Node 24, Git 사용 가능. gh/docker 명령 없음.
- 공식 ComfyUI routes 및 Pydantic/FastAPI 문서를 확인함.
- 프로토콜과 패키지 골격 작성 시작.

### 13:38 KST 체크포인트
- 현재 src/p201 아래 Protocol, Store, Compiler, Mock/Manual/ComfyUI Adapter, FastAPI, ZIP/OTIO/FFmpeg exporter, 한국어 브라우저 UI 구현.
- 테스트 12개 통과. 린트 통과. Node JS 구문 검사 통과. 통합 테스트에 버전 충돌, 잘못된 참조, 실제 MP4, ZIP 재가져오기, ComfyUI 계약, 재시작 처리를 포함.
- Chrome에서 예제 생성 → Mock 생성 → 테이크 최종 승인 → 12초 MP4 렌더 완료 확인. Console error 없음. UI 검증 서버는 work/ui-data, 포트 8201, exec session 31547. 코드 업데이트 이후 서버 재시작 필요.
- PyInstaller 1차 Windows 빌드 work/windows-dist/P201-Studio 완료. scripts/smoke_frozen.py로 독립 EXE의 UI/Schema/Mock/승인/OTIO/ZIP 복원/포함된 FFmpeg 렌더 모두 통과(work/frozen-smoke/result.json). 이후 코드 수정이 있어 최종 빌드를 다시 해야 함.
- Python wheel/sdist 빌드 성공(work/python-dist). runtime lock 21종 생성. 현재 소스에서 다시 빌드 필요.
- README, ComfyUI/architecture/GitHub 안내, Windows/Unix 실행기, Docker, GitHub Actions 작성.
- 생성 시점의 shot snapshot, project revision, asset versions, references 보존 추가.
- exports 이력 조회/재시작 실패 표시 추가. Generic project save의 active shot 편집 및 restore 충돌 처리.
- 아직 원격 GitHub 업로드/저장소 생성 안 함. 사용자 표현은 GitHub에 올릴 수 있도록 준비하는 범위로 해석. Git 초기화/소스 ZIP/최종 portable ZIP 작업 남음.
- 실제 ComfyUI 서버/모델·다른 OS·Docker·편집기 가져오기 검증은 미실행. 이 구분을 문서에 명시.

### 13:45 KST 1차 실행본
- 깨끗한 소스 ZIP 복사본에서 Python 3.12 가상환경 첫 설치, UI/health/demo/schema 통과. Windows PowerShell 5.1의 native argument quoting 오류를 발견/수정. 수정된 start.ps1로 두 번째 실행 시 설치 없이 정상 기동 확인(8204). 테스트용 8203/8204 프로세스 종료.
- 최신 소스의 Windows 빌드: work/windows-release/P201-Studio. build-info.json에 소스 지문 보존. scripts/smoke_frozen.py 전체 통과: work/frozen-release-smoke/result.json (별도 Python 없이 패키지 자체에서 Mock/승인/OTIO/ZIP 복원/내장FFmpeg 렌더).
- 최신 소스 12 tests passed, ruff 통과, node --check 통과. 기존 httpx 기반 TestClient의 deprecated 경고 1건만 존재.
- 최신 UI에서 미저장 시나리오 표시 및 화면 이동 전 경고, 변경 버리고 이동, 서버 재시작 후 이전 MP4 다운로드 이력 표시를 실제 Chrome으로 검증.
- 개발용 앱은 http://127.0.0.1:8201 에 남김. work/ui-data 사용. 마지막 시작 PID 20188 / exec session 30763. 브라우저 탭은 사용자 결과로 유지.
- 원본 소스와 실행 패키지 ZIP을 outputs에 제공하고 로컬 Git baseline을 남긴 뒤, NEXT_STEPS의 P1 개선을 계속 진행하도록 예약.

### 18:34 KST v0.2.0
- 미디어 기술 검사 추가: 실제 이미지 크기/화면비, 영상 길이/FPS/첫 프레임 디코딩. TechnicalQC 모델과 JSON Schema로 결과 검증. AI 얼굴/스타일/시간 일관성 점수를 생성하지 않음. 샷 규격 변경 시 기존 검사 결과의 재검사 안내 표시.
- 시퀀스/장면 생성·편집, 계층별 스타일 override UI 추가.
- 샷 레퍼런스의 기존 미디어 선택 및 새 파일 업로드, 이전 샷 선택 UI 추가. Chrome에서 저장 후 compile 결과에 start_frame과 previous_shot, image_to_video 라우팅 반영 확인.
- 테이크 없는 샷의 Mock 프레임을 최대 32개씩 일괄 생성. 실패/취소 실행을 원래 입력 스냅샷과 시드로 재시도. 실패/취소 후 샷 상태 복구.
- 16 tests passed; ruff / JS 구문 검사 통과. 실제 동영상 디코딩 검사 테스트 포함. JSON Schema 15종 생성.
- Chrome 검증: 누락 3샷 일괄 생성 완료, 실제 1280×720 검사 정상, 장면 위치 편집/저장, 레퍼런스 선택/저장/컴파일 확인. 브라우저 오류 없음.
- v0.2 Windows 빌드 work/windows-v020/P201-Studio. 독립 실행파일 smoke 검증에서 health/UI/schema/Mock/승인/기술QC/OTIO/ZIP복원/내장FFmpeg 렌더 전부 통과(work/frozen-v020-smoke/result.json).
- v0.2 wheel/sdist 빌드 성공(work/python-v020). GitHub CI에도 실행파일 smoke 검사와 고지 파일 포함 단계를 추가. 원격 CI 실행은 아직 미검증.
- 개발 서버는 work/ui-data, port 8201, 마지막 PID 32080 / exec session 44021. 이후 Typed QC 변경을 반영하려면 재시작할 것.

### 19:00 KST v0.3.0
- audio.py 추가: 소스의 실제 오디오 스트림/길이/sample rate/codec 검사, 트림·시작 위치·게인·페이드, 최대 32클립 믹싱. AAC 192k / 48kHz stereo 출력, 최종 피크 리미터. 오디오가 없으면 기존 무음 프리뷰 유지.
- AudioSpec에 label/trim_in/duration/fade_in/fade_out 추가. 오디오 ID 중복 검증. 소스 인점·길이·페이드·타임라인 범위 오류 안내. M4A/AAC 파일 확장자 지원.
- 타임라인에 가져오기/기존 자산 선택/오디오 필드 편집/원본 미리듣기 UI 추가. 미저장 변경 처리에 포함. 원본 영상 소리는 명시적으로 오디오 클립에 등록한 경우에만 사용.
- OTIO 오디오 source_range 및 gap을 48kHz RationalTime으로 내보내 fractional-second 배치 보존. gain/fade는 P201 metadata에 기록.
- 19 tests passed. 실제 비음악성 클릭 2개 fixture를 트림/지연/감쇠해 MP4 렌더 후 PCM 재디코딩, peak가 예상 .75s ±.03에 있는지 검증. 실제 오디오 검사, 범위 오류, OTIO 인점·길이·.1s gap, ZIP 복원 통과. 새 음악이나 음성을 생성하지 않았고 외부 음악을 가져오지 않음.
- Chrome에서 Audio validation 테스트 프로젝트: 기존 오디오 자산 선택 → 시작 .5s / 인점 .25s / 길이 .5s / -6dB 등록 → fade .05s 수정·저장 → 오디오 포함 MP4 렌더 완료. Console error 없음. 테스트 미디어/DB는 work/ui-data에만 있고 배포에 포함하지 않음.
- Windows build work/windows-v030-final/P201-Studio. scripts/smoke_frozen.py가 독립 EXE의 오디오 등록/실제 AAC 믹스 확인까지 포함해 통과(work/frozen-v030-smoke/result.json).
- 격리되지 않은 Python 빌드 시 build 환경의 wheel 미설치를 확인, 정상 격리 빌드로 재실행. runtime 의존성 변경 없음. 문서는 docs/AUDIO.md 추가.
- 개발 서버는 port 8201, work/ui-data, 마지막 PID 20284 / exec session 86612. PID는 재시작마다 달라지므로 프로세스 command line을 확인할 것.

### 19:32 KST v0.4.0
- 선택형 Blender 어댑터와 다른 컴퓨터에서 실행하는 작업 ZIP을 추가. 설치된 Blender 5.1.0 / Cycles CPU에서 실제 RGB PNG, 멀티레이어 EXR Combined/Depth/Normal/Object Index, 카메라 행렬·내참수, .blend, manifest 생성 확인. 기본 도형 previs이며 얼굴/포즈/리깅/사용자 3D 모델 자동 로딩이나 최종 AI 영상은 아님.
- 실제 5.1 API의 media_type과 Object Index 패스 이름 차이를 발견해 수정. 샷 길이의 1–8개 샘플 시점을 렌더하며 전체 FPS 영상은 아님. EXR을 모델 입력에 쓰려면 별도 추출·정규화가 필요.
- RGB는 테이크로, 모든 출력은 역할이 있는 3D 자산으로 등록. 파일 역할을 ZIP 복원 시 새 미디어 ID로 remap. 설정/설치 확인, 파일 보기, 레퍼런스 선택 UI 추가. 설정 패널별 미저장 상태 보존.
- 취소는 해당 작업 Blender 프로세스만 종료. 시간 제한, 앱 종료 정리, 재시작 시 끊긴 렌더 실패 표시. Blender는 사용자 별도 설치이며 실행 패키지에 포함하지 않음.
- 프로토콜 1.1 및 1.0 입력 업그레이드. 테스트 24개 통과, ruff/JS 구문 검사 통과. 실제 HTTP 생성에서 2개 테이크와 7개 제어 파일, ZIP 복원 역할 대응 확인(work/blender-http-smoke-result.json).
- Windows build work/windows-v040/P201-Studio. 독립 EXE에서 Mock/리뷰/QC/실제 AAC 믹스/OTIO/ZIP복원/내장FFmpeg/내장 Blender 작업 worker/실제 외부 Blender 렌더 전부 통과(work/frozen-v040-smoke/result.json).
- 이번 UI 브라우저 재검증은 도구의 requirements 읽기 오류로 진행 불가. API/실행파일 검증과 UI 구문 검사만 수행한 범위를 구분할 것. v0.3까지의 실제 Chrome 검증은 이전 기록 참조.
- C: 공간 부족으로 첫 v0.4 패키지 빌드 중단. 자동 승인 검토가 임시 폴더 삭제를 차단해 삭제하지 않음. 재생성 가능한 구버전 빌드 폴더 7개를 D:/Codex-P201-work/2026-12-26-p201/로 이동해 약 1GB 확보 후 재빌드·실행파일 검증 성공. 사용자 파일/최종 ZIP은 이동하지 않음.
- 개발 서버는 port 8201, work/ui-data, 마지막 PID 6700 / exec session 95957. 새 소스 반영 시 재시작할 것.

### 19:48 KST v0.5.0
- 선택형 Chat Completions 호환 LLM planner 인터페이스 추가. 서버/모델/토큰 필드/JSON mode/시간 제한 설정, 환경변수 이름으로만 인증. 실제 서버/키/모델을 추측하거나 유료 호출하지 않음. 검증은 실제 로컬 HTTP 계약 서버이며 모델 추론 품질은 미검증.
- 전송 항목을 UI에서 확인한 뒤 호출. 설정 확인 토큰이 달라지면 거절. 시나리오/세계관/스타일과 캐릭터·공간 텍스트만 전달하며 파일/미디어/키는 전달하지 않음. 1 MiB 응답 상한과 총 시간 제한, 리디렉션 차단, 자동 재시도 없음, 오류 본문 미노출.
- 최대 20장면/100샷 JSON draft를 검증하고 서버가 production ID 발급. 기존 자산 ID/종류 검증. 네트워크 대기는 프로젝트 lock 밖에서 처리하고 응답 후 revision 재검사. 요청 중 편집한 텍스트/화면 변경을 UI에서 보존하도록 방어.
- 프로젝트당 마지막 성공 미리보기 1개를 저장. 적용 시 같은 preview ID를 사용하며 모델을 재호출하지 않음. stale/교체/중복 적용 방지. 승인한 초안·시나리오·기준 revision·모델·실제 보고된 usage를 workflow JSON 자산에 저장해 ZIP과 함께 보존. API 설정/키는 프로젝트 ZIP에 포함하지 않음.
- 44 tests passed, ruff/JS 구문 검사 통과. HTTP 요청/응답·인증 헤더·잘못된 ID·잘린 응답·거절·크기/시간 초과·설정 변경·동시 수정·미리보기 대체/중복 적용 검증. httpx TestClient deprecation 경고 1건은 기존과 동일.
- Chrome 도구가 복구되어 실제 UI 검증: Planner validation 프로젝트에서 원본 테스트 시나리오 2샷/3초 미리보기→저장된 초안 적용→Planning record 파일 보기 확인. 연결 설정 UI와 Blender 5.1 설치 확인 동작 확인. Console error 없음. LLM 모델 호출은 UI에서 수행하지 않았음.
- 최종 Windows build work/windows-v050-final/P201-Studio. 독립 EXE에서 실제 로컬 플래너 HTTP 계약/한 번 호출 후 정확한 적용/기록 파일 보존, Mock/리뷰/QC/AAC/OTIO/ZIP복원/내장FFmpeg와 실제 외부 Blender 렌더 모두 통과(work/frozen-v050-release-smoke/result.json). 실행 패키지의 v0.5 표시도 반영.
- docs/PLANNER.md에 설정·전송 항목·사용 제한·API/서버 호환성 문서화. 프로토콜은 1.1 유지, core JSON Schema 15종과 별도 planner schema API 제공.
- 개발 서버 port 8201, work/ui-data, 마지막 PID 30156 / exec session 90242. 이 프로세스 시작 뒤 Python 변경(빈 시나리오 방어)이 있어 다음 서버 작업 전 재시작할 것. 정적 파일은 즉시 반영됨.

### v0.6 검증 및 마무리
- 2026-12-26 19:54~20:07 KST에 새 환경 설치 및 A/B 리뷰 검증. v0.5 bundle을 D:/Codex-P201-work/2026-12-26-p201/clean-v050에 clone하고 Windows PowerShell 5.1 starter로 새 .venv/의존성/소스 설치. Mock/QC/승인/MP4/플래너 HTTP 계약/OTIO/ZIP복원/Blender 작업 ZIP 및 pip check 통과. outputs/VALIDATION-source-v0.5.0.json 기록. 같은 Windows/Python 3.12 컴퓨터의 별도 환경이며 타 OS/물리 장비 검증은 아님. 테스트용 8206 서버 종료.
- A/B 비교 구현: 같은 샷의 후보 선택, 영상별 임시 인점, 공통 짧은 구간, 무음 동시 재생, 슬라이더, .5x/1x, 샷 1/FPS초 이동, 이미지/영상 혼합과 기존 승인/수정 메모 연결. 원본과 타임라인은 변경하지 않음. 브라우저 디코더의 프레임 정밀도는 보장하지 않음.
- 실제 Chrome에서 4초/3초 무음 합성 영상과 Mock 이미지 비교. 인점 .5/1초에서 공통 2초와 실제 currentTime .541666/1.041666 확인. 종료/이미지 전환/최종 승인 저장/닫기 후 paused 및 src 제거 확인. Console error 없음. 상단 컨트롤과 두 영상의 동시 표시 확인.
- 이전 CSS 캐시로 레이아웃이 누락되는 오류를 발견해 UI no-cache와 버전 query로 수정. 재로드 후 두 열/1200px 배치 확인. Python regression 추가.
- Python 45 tests + Node 시간 계산 4 tests, ruff/JS 구문 검사 통과. CI Node 검사 추가(원격 실행 미검증). sdist에 JS 테스트 포함. docs/REVIEW.md와 portable docs/examples/schemas 동봉 추가.
- Windows build work/windows-v060/P201-Studio. 독립 EXE에서 compare.js/캐시 헤더, Mock/리뷰/QC/AAC/플래너 계약/OTIO/ZIP복원/내장FFmpeg 및 실제 외부 Blender 렌더 통과(work/frozen-v060-smoke/result.json). wheel/sdist 빌드 통과(work/python-v060).
- 구버전 중간 windows-v040/windows-v050도 D: 작업 아카이브로 이동. 사용자 미디어와 최종 ZIP은 이동하지 않음. 개발 서버는 8201, work/ui-data, 마지막 PID 18912 / session 47192.
- 2026-12-27 01:49 KST에 사용자 후속 입력 후 현재 시간이 22시 기한을 넘었음을 확인. 신규 기능 구현을 중단하고 기존 v0.6의 최종 ZIP/Git/보고서 정리만 진행. 22시 정각 보고는 완료하지 못했으며 최종 보고 시각을 실제 시각으로 기록한다. Depth/Normal PNG 등 추가 구현은 진행하지 않음.
