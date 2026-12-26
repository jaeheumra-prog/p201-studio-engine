# 선택형 Blender previs / control pack

이 기능은 별도로 설치된 Blender를 실행합니다. P201 실행 패키지에 Blender나 모델 파일을 포함하지 않습니다. Blender가 없어도 Mock, Manual, ComfyUI와 타임라인 기능은 사용할 수 있습니다.

## 앱에서 실행

1. 연결 설정의 Blender 실행파일 경로를 확인합니다. `P201_BLENDER_BIN` 또는 PATH, Windows의 기본 설치 위치에서 탐색합니다. 다른 위치나 macOS 앱은 실제 실행파일 경로를 입력하세요.
2. **설치 확인**을 누르고 너비, CPU samples, 샘플 시점 수와 시간 제한을 저장합니다.
3. 샷 보드에서 **Blender · 3D previs / control pack**을 선택하고 생성을 시작합니다.
4. RGB 이미지는 감독 리뷰의 테이크로 등록되고, 나머지 파일은 **3D 자산 → 파일 보기**에서 확인합니다.

한 번에 제어 팩 1개를 만듭니다. 샷의 후보 수는 적용하지 않으며 샘플 시점 수(1–8)가 렌더할 프레임 수를 정합니다. 여러 시점은 샷의 시작부터 끝까지 나눠 추출합니다. 이것은 전체 FPS 영상 렌더가 아닙니다. 저장된 `.blend`의 카메라 애니메이션을 Blender에서 추가 편집하거나 전체 프레임으로 렌더할 수 있습니다.

## 다른 컴퓨터로 옮기기

샷 보드의 **Blender 작업 ZIP**은 Blender가 없는 컴퓨터에서도 내려받을 수 있습니다. ZIP에는 `request.json`, `blender_job.py`, 실행 안내가 들어 있습니다. Blender가 설치된 컴퓨터에서 압축을 풀고 실행합니다.

```bash
blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python blender_job.py -- --request request.json --output render
```

출력 폴더는 비어 있어야 합니다. 원래 열어 둔 Blender 장면을 조작하지 않고 별도의 백그라운드 프로세스와 기본 장면으로 실행합니다. 앱의 취소는 해당 작업의 프로세스만 중단합니다. 앱 재시작으로 끊긴 로컬 렌더는 자동 재실행하지 않습니다.

## 출력과 실제 지원 범위

| 파일 | 내용 |
| --- | --- |
| `frame_XXXX.png` | 기본 도형으로 렌더한 RGB 블록아웃 |
| `frame_XXXX.exr` | 실제 렌더의 Combined, Depth, Normal, Object Index 멀티레이어 패스 |
| `camera.json` | 시점별 월드 변환 행렬, 렌즈, 센서 크기, 이미지 크기, 카메라 내참수 K |
| `previs.blend` | 환경 도형, 캐릭터 도형과 카메라 키프레임이 저장된 Blender 장면 |
| `manifest.json` | 출력 파일 역할, 실제 패스 이름, Object ID와 Asset ID 대응, 샘플 프레임 |

Blender 5.1.0 / Cycles CPU에서 실제 렌더를 검증했습니다. 5.1의 `media_type` 설정과 EXR의 `Object Index` 명칭을 반영했습니다. 패스 이름은 Blender 버전에 따라 달라질 수 있어 manifest를 확인하세요. 원시 EXR은 해당 모델이 요구하는 깊이 범위·방향·색공간·비트 깊이로 추출·정규화해야 합니다. P201의 레퍼런스로 연결했다고 모든 영상 모델이 이 조건을 받아들이는 것은 아닙니다.

환경 ID로 단순 건물 배치를 고정하고, Character ID마다 몸체·머리 도형을 만듭니다. 렌즈와 화면비는 3D 카메라에 반영하며, 샷 크기와 일부 dolly/track 이동은 기본 배치 규칙으로 해석합니다. 세계관 문장이나 캐릭터 레퍼런스에서 실제 3D 모델을 생성하지 않습니다. 얼굴·외형 일치, 포즈 추정, 리깅·캐릭터 모션, 사용자 3D 모델 자동 로딩과 최종 AI 영상은 지원하지 않습니다.

프로토콜 1.0 자료는 앱 v0.4에서 1.1로 읽어들이며 기존 데이터와 파일을 보존합니다. 새 백업을 여는 컴퓨터에도 새 앱 버전을 사용하세요.

공식 참고: [Blender 5.1 출력 형식 API](https://docs.blender.org/api/5.1/bpy.types.ImageFormatSettings.html), [Blender 5.1 File Output 설명](https://docs.blender.org/manual/en/5.1/compositing/types/output/file_output.html).
