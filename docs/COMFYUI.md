# ComfyUI 연결과 재현

P201은 설치된 ComfyUI를 호출합니다. 모델이나 custom node를 자동 설치하지 않습니다.

1. ComfyUI를 실행하고 서버 주소를 확인합니다. 기본 예시는 `http://127.0.0.1:8188`입니다.
2. ComfyUI에서 워크플로가 실제 동작하는지 먼저 검증합니다.
3. ComfyUI의 **API 형식**으로 내보낸 JSON을 P201 연결 설정에 붙여넣습니다. `nodes`/`links`가 있는 편집기 그래프 대신 노드 ID가 최상위 키이고 각 노드에 `class_type`, `inputs`가 있는 형식을 사용합니다.
4. 입력을 바꿀 노드 ID와 input 필드를 명시합니다. 다음 ID는 예시이며 자신의 워크플로와 맞아야 합니다.

```json
[
  {"node_id":"6","input":"text","source":"prompt"},
  {"node_id":"7","input":"text","source":"negative_prompt"},
  {"node_id":"3","input":"seed","source":"seed"}
]
```

5. 샷 보드에서 샷을 승인하고 ComfyUI 생성을 시작합니다. 실행별로 프롬프트·시드·입력 워크플로·provider job ID가 보존됩니다.
6. 생성 작업 화면의 상태 확인으로 결과를 수집합니다. 화면을 열어두면 주기적으로 확인합니다. 앱을 종료해도 job ID가 기록된 ComfyUI 작업은 다음 실행에서 상태를 다시 확인할 수 있습니다. 제출 확인 전 종료된 작업은 비용 중복을 막기 위해 자동 재제출하지 않습니다.

지원 source: `prompt`, `negative_prompt`, `seed`, `duration`, `fps`, `start_frame`, `end_frame`, `depth`, `pose`, `source_video`.

샷의 `references.start_frame` 등에 P201 media ID를 지정합니다. 이미지 조건을 사용하는 binding이 있으면 `/upload/image`로 업로드한 ComfyUI 파일명을 입력에 넣습니다. 영상 파일은 모델별 노드와 입력 방식이 달라 자동 업로드하지 않습니다. 해당 워크플로에서 직접 연결하거나 Manual import를 사용하세요. 자산 라이브러리의 레퍼런스는 컴파일 결과에 나열되지만 모델 노드에 자동으로 모두 주입하지 않습니다.

노드에 맞는 fps/길이 단위 변환은 사용자 워크플로에서 수행합니다. P201의 `duration`은 초입니다. 어떤 모델은 프레임 수나 정해진 길이만 지원합니다. `3d_guided` 라우팅은 권고일 뿐 Depth/Pose를 받는 노드가 없으면 3D 제어가 되지 않습니다.

`/history/{prompt_id}` 출력의 `images`, `gifs`, `videos`, `audio` 파일을 `/view`로 가져옵니다. 이미지·영상은 take로 등록합니다. 모든 custom node의 출력 방식과 호환되는 것은 아닙니다.

대기 중인 자신의 작업만 `/queue` 삭제로 취소합니다. 실행 중 작업은 ComfyUI 화면에서 중단하세요. `/interrupt`는 서버 전체에 영향을 줄 수 있어 전송하지 않습니다.

공식 API: [ComfyUI 서버 경로](https://docs.comfy.org/development/comfyui-server/comms_routes). 서버 기본 주소는 접속 대상 예시이며 이 컴퓨터에서 ComfyUI 생성이 검증되었다는 뜻이 아닙니다.
