# 다음 작업

1. v0.5.0까지 기술 QC, 장면/시퀀스 편집, 파일 선택 레퍼런스, 재시도/일괄 Mock, 오디오 편집/믹스, Blender previs/control와 작업 ZIP, 설정형 Chat Completions planner/검증/미리보기/정확한 적용/이력 자산을 구현·검증 완료. 이 작업들을 다시 하지 말 것. LLM과 ComfyUI는 실제 모델 서버 미제공으로 HTTP 계약만 검증.
2. 22시 전 다음 우선 작업: Git bundle/소스 ZIP의 새 환경 설치 및 실제 실행 확인. 별도 Python 가상환경에서 첫 설치→로컬 API/플래너 계약/샷 생성→종료를 검증. OS를 바꾼 테스트가 아님을 명시. C: 공간 여유를 먼저 확인.
3. 추가 시간에는 미구현 영역 중 데이터 손실 없는 편집 UX/실행 안정성/리뷰 비교와 모델 인계 파일을 개선. 실제 API 키/서버/모델을 추측하거나 유료 호출하지 말 것. Blender는 기본 도형/카메라/EXR이며 포즈/얼굴 일치/자동 3D 자산이나 모델별 EXR 정규화는 미구현. 새 음악은 임의 모델로 생성하지 말고 오디오 편집은 사용자 제공 자료를 사용.
4. 변경 후 필요한 테스트/린트/JS 검사, JSON Schema 재생성. scripts/build_windows.py 재빌드 후 scripts/smoke_frozen.py 검증, scripts/bundle_notices.py, 소스 ZIP/Windows ZIP을 해당 소스와 일치하도록 재생성하고 기록을 갱신. build-info.json의 source_sha256는 바이너리 빌드 당시 src와 pyproject/lock의 지문이다.
5. 원격 GitHub 저장소 생성이나 공개 업로드 요청은 없었으므로 로컬 Git과 업로드 안내를 유지. 사용자 미디어/DB/개인 인증 정보는 올리지 말 것.
6. 2026-12-26 22:00 KST에 신규 구현 중단 및 outputs/P201_IMPLEMENTATION_REPORT.md 보고. 구현 여부와 검증 여부를 구분. 보고 후 이어하기/보고 일정을 비활성화.

현재 배포: outputs/p201-studio-engine-source-v0.5.0.zip, p201-studio-engine-windows-v0.5.0.zip, Git bundle p201-studio-engine-v0.5.0.bundle. 구버전 별도 보존. 프로토콜 1.1(1.0 읽기 업그레이드). 다음 버전은 pyproject/패키지/정적 footer/README와 배포 이름을 맞출 것. work/validate_release_v050.py가 현재 경로.

C: 공간 부족을 경험했으므로 빌드 전 여유 공간 확인. 구버전 생성 빌드는 삭제하지 않고 D:/Codex-P201-work/2026-12-26-p201/로 이동했음. v0.4 작업 파일과 가상환경은 원래 work/에 유지. 브라우저 도구 오류가 지속되면 API/실행파일 확인을 UI 확인과 혼동하지 말 것.

자동 재개 시 실제 파일과 테스트 결과를 기준으로 이 목록을 갱신할 것. 비밀키, 사용자 미디어, 로컬 DB를 Git/배포 ZIP에 포함하지 말 것.
