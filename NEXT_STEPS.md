# 다음 작업

1. v0.2.0에 기술 QC, 장면/시퀀스 편집, 파일 선택형 레퍼런스, 동일 설정 재시도와 누락 스토리보드 일괄 생성까지 구현 및 검증 완료. 이 작업들을 다시 하지 말 것.
2. 22시 전 다음 우선 작업: 사용자가 제공한 오디오 배치/트림/게인 및 실제 FFmpeg 믹싱. 새 음악을 임의 모델로 생성하지 말 것. 오디오 import와 편집·믹싱은 사용자 제공 자료만으로 처리.
3. 추가 시간에는 Blender 3D previs/control export 번들(카메라/Depth/Normal/segmentation 등 실제 구현 가능한 범위), LLM planner 연결 인터페이스 등 유의미한 기능을 순차 추진. Blender가 이 컴퓨터에 앱으로 설치된 것은 UI inventory에서 확인했지만 CLI 경로/실행은 미검증. 실제 외부 API/모델 연결 정보를 추측하지 말 것.
4. 변경 후 필요한 테스트/린트/JS 검사, JSON Schema 재생성. scripts/build_windows.py 재빌드 후 scripts/smoke_frozen.py 검증, scripts/bundle_notices.py, 소스 ZIP/Windows ZIP을 해당 소스와 일치하도록 재생성하고 기록을 갱신. build-info.json의 source_sha256는 바이너리 빌드 당시 src와 pyproject/lock의 지문이다.
5. 원격 GitHub 저장소 생성이나 공개 업로드 요청은 없었으므로 로컬 Git과 업로드 안내를 유지. 사용자 미디어/DB/개인 인증 정보는 올리지 말 것.
6. 2026-12-26 22:00 KST에 신규 구현 중단 및 outputs/P201_IMPLEMENTATION_REPORT.md 보고. 구현 여부와 검증 여부를 구분. 보고 후 이어하기/보고 일정을 비활성화.

현재 배포: outputs/p201-studio-engine-source-v0.2.0.zip, p201-studio-engine-windows-v0.2.0.zip, Git bundle p201-studio-engine-v0.2.0.bundle. 구버전 v0.1.0은 별도 보존. 다음 버전은 pyproject.toml과 src/p201/__init__.py를 함께 갱신하고 배포 이름을 맞출 것.

자동 재개 시 실제 파일과 테스트 결과를 기준으로 이 목록을 갱신할 것. 비밀키, 사용자 미디어, 로컬 DB를 Git/배포 ZIP에 포함하지 말 것.
