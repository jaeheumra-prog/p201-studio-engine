# 다음 작업

1. v0.3.0까지 기술 QC, 장면/시퀀스 편집, 파일 선택형 레퍼런스, 동일 설정 재시도, 일괄 스토리보드, 사용자 제공 오디오 배치/트림/게인/페이드 및 실제 AAC 믹싱을 구현·검증 완료. 이 작업들을 다시 하지 말 것.
2. 22시 전 다음 우선 작업: Blender 3D previs/control export 번들(카메라/Depth/Normal/Object IDs 등 실제 구현 가능한 범위). Blender가 이 컴퓨터에 앱으로 설치된 것은 UI inventory에서 확인했지만 CLI 경로/실행은 미검증. 설치된 버전의 실제 API를 확인하고 optional dependency로 분리할 것. Pose/정밀한 캐릭터 리깅은 실제 구현 전 지원한다고 표시하지 말 것.
3. 추가 시간에는 LLM planner 연결 인터페이스 또는 나머지 실행 안정성·편집 UX를 개선. 실제 외부 API/모델 연결 정보를 추측하지 말 것. 새 음악은 임의 모델로 생성하지 말고 오디오 편집은 사용자 제공 자료를 사용.
4. 변경 후 필요한 테스트/린트/JS 검사, JSON Schema 재생성. scripts/build_windows.py 재빌드 후 scripts/smoke_frozen.py 검증, scripts/bundle_notices.py, 소스 ZIP/Windows ZIP을 해당 소스와 일치하도록 재생성하고 기록을 갱신. build-info.json의 source_sha256는 바이너리 빌드 당시 src와 pyproject/lock의 지문이다.
5. 원격 GitHub 저장소 생성이나 공개 업로드 요청은 없었으므로 로컬 Git과 업로드 안내를 유지. 사용자 미디어/DB/개인 인증 정보는 올리지 말 것.
6. 2026-12-26 22:00 KST에 신규 구현 중단 및 outputs/P201_IMPLEMENTATION_REPORT.md 보고. 구현 여부와 검증 여부를 구분. 보고 후 이어하기/보고 일정을 비활성화.

현재 배포: outputs/p201-studio-engine-source-v0.3.0.zip, p201-studio-engine-windows-v0.3.0.zip, Git bundle p201-studio-engine-v0.3.0.bundle. 구버전 v0.1/0.2는 별도 보존. 다음 버전은 pyproject.toml과 src/p201/__init__.py를 함께 갱신하고 배포 이름을 맞출 것. work/validate_release.py는 v0.2 경로 기준이므로 새 버전 검증 시 경로를 갱신할 것.

자동 재개 시 실제 파일과 테스트 결과를 기준으로 이 목록을 갱신할 것. 비밀키, 사용자 미디어, 로컬 DB를 Git/배포 ZIP에 포함하지 말 것.
