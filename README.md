# ComfyUI Filename Loader & Utility Nodes

ComfyUI용 경량 유틸리티 노드 모음입니다. 외부 의존성 없이 ComfyUI 기본 패키지(`numpy`, `torch`, `Pillow`)만 사용하므로 버전 충돌이 없습니다.

## 설치

ComfyUI의 `custom_nodes` 폴더에서:

```bash
git clone https://github.com/NODONGR/comfyui-LJY.git
```

설치 후 ComfyUI를 재시작하세요. (`Boolean Image Router`는 JS 확장을 포함하므로 브라우저도 강력 새로고침: `Ctrl+F5`)

## 노드 목록

### 1. Load Image From Dir (+Filename) — `image`
폴더에서 이미지를 불러오면서 **파일명을 STRING으로 함께** 출력합니다.

- **입력**: `directory`(폴더 경로), `mode`(`incremental` / `single_index`), `index`, `include_extension`(확장자 포함 여부)
- **출력**: `image`, `mask`, `filename`

### 2. Load Video Filename From Dir — `video`
폴더 안 **영상 파일의 이름만** 불러옵니다. (영상 자체는 로드하지 않음)

- **입력**: `directory`, `mode`, `index`, `include_extension`
- **출력**: `filename`, `filepath`(전체 경로), `count`(영상 총 개수)
- 인식 확장자: `.mp4 .mov .avi .mkv .webm .flv .wmv .m4v .mpg .mpeg .ts .m2ts`

### 3. Remove Color Pop Frames — `video`
프레임 배치에서 주변과 색감이 튀는(color pop) 프레임을 자동/수동으로 잘라냅니다. (예: Wan2.2 FFLF 경계 프레임)

- **입력**: `images`, `mode`(`auto` / `trim_edges`), `threshold`, `max_remove`, `trim_first`, `trim_last`
- **출력**: `images`, `kept_count`, `removed_count`, `removed_indices`

### 4. Boolean Image Router — `image`
이미지 N개를 받아 boolean 값에 따라 어느 그룹을 내보낼지 결정합니다. 입력/출력 소켓이 연결한 만큼 동적으로 늘어납니다.

- **파라미터**: `boolean`, `true_count`(K = image1..K는 true 그룹, 나머지는 false 그룹)
- `boolean=True` → true 그룹을 같은 번호 출력으로 내보내고 나머지 출력은 차단
- `boolean=False` → 반대
- 출력 차단에 ComfyUI `ExecutionBlocker`를 사용하므로 비교적 최신 ComfyUI가 필요합니다.

### 5. Image Switch (Boolean) — `image`
이미지 두 장 중 boolean 값에 따라 하나만 출력하는 단순 스위치입니다.

- **입력**: `boolean`, `image_true`, `image_false`
- **출력**: `image`

## 라이선스

MIT License. 자세한 내용은 [LICENSE](LICENSE) 참고.
