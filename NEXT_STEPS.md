# 다음 작업

1. 1차 baseline 패키징/검증은 완료. 22시 전 다음 기능들을 실제 구현하고 검증할 것.
2. 우선 기술적 QC(실제 미디어 규격/재생 가능 여부), 장면/시퀀스 편집, 레퍼런스를 media ID JSON 없이 연결하는 UX, 작업 재시도/일괄 스토리보드 구현.
3. 시간이 남으면 Blender 제어 번들, 오디오 배치/믹싱, LLM planner 연결 인터페이스 등 유의미한 기능을 순차 추진. 실제 외부 API/모델 연결 정보를 추측하지 말 것.
4. 변경 후 필요한 테스트/린트/JS 검사, JSON Schema 재생성. scripts/build_windows.py 재빌드 후 scripts/smoke_frozen.py 검증, scripts/bundle_notices.py, 소스 ZIP/Windows ZIP을 해당 소스와 일치하도록 재생성하고 기록을 갱신. build-info.json의 source_sha256는 바이너리 빌드 당시 src와 pyproject/lock의 지문이다.
5. 원격 GitHub 저장소 생성이나 공개 업로드 요청은 없었으므로 로컬 Git과 업로드 안내를 유지. 사용자 미디어/DB/개인 인증 정보는 올리지 말 것.
6. 2026-12-26 22:00 KST에 신규 구현 중단 및 outputs/P201_IMPLEMENTATION_REPORT.md 보고. 구현 여부와 검증 여부를 구분. 보고 후 이어하기/보고 일정을 비활성화.

자동 재개 시 실제 파일과 테스트 결과를 기준으로 이 목록을 갱신할 것. 비밀키, 사용자 미디어, 로컬 DB를 Git/배포 ZIP에 포함하지 말 것.
