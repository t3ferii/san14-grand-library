# 출처 색인

초기 공개 자료는 2026-11-24 로컬 대도서관에서 이관했다. 파일별 원래 논리 경로, 원본 SHA256, 공개용 변환은 [PROVENANCE.json](../PROVENANCE.json)에 기록한다. 현재 공개 문서의 해시가 원본 해시와 같아야 한다는 뜻은 아니다. 이관 후의 수정과 검토는 Git 이력과 PR에서 관리한다.

## 어디서 찾나요?

- 원작 사실: [분야별 목차](README.md)
- 원작 데이터 읽기: [origlib](../../origlib/README.md)
- 캐시 생성·조회: [SETUP](../SETUP.md), [AI_WORKFLOW](../AI_WORKFLOW.md)
- 공개하지 않은 역사 출처: [ARCHIVE_REFERENCES](../ARCHIVE_REFERENCES.md)
- 모드 간 협력 규약: [MOD_COMPATIBILITY](../MOD_COMPATIBILITY.md)
- 수동 추가(2026-12-26): [ui_screen_functions.md](ui_screen_functions.md) — 화면을 만드는 함수를 돌린 조건과 결과 수, 읽을 때 주의, 쌍둥이 함수 두 묶음.
- 수동 추가(2026-12-23): [flow_title_to_strategy.md](flow_title_to_strategy.md) — 시작 화면에서 시나리오를 골라 월드맵을 거쳐 전략 턴에 들어가는 흐름(단계 표, 세계 읽기, 3D 지도 묶음, 첫 준비, 모드로 바꿀 수 있는 지점). 디컴파일과 함수 표 기준, 실게임 미확인
- 수동 추가(2026-12-23): [flow_strategy_frame.md](flow_strategy_frame.md) — 전략맵 한 프레임(일감 그래프 27마디, 그리기 그래프 211마디, 앱 갱신 순서, 칸 색 7층이 화면에 나오는 길, INGK0000 형식). 디컴파일과 자료 파일 기준, 실게임 미확인
- 수동 추가(2026-12-23): [flow_strategy_ui.md](flow_strategy_ui.md) — 전략맵 UI(마우스·키 자료, 컨트롤로 가는 길, 지도 클릭이 메뉴가 되는 길, 화면 217개의 여는 관계 표, 카메라 입력). 카메라 입력 C++ 11개 채점. 실게임 미확인.
- 수동 추가(2026-12-24): [flow_graphics_engine.md](flow_graphics_engine.md) — 그래픽 엔진(물체 목록 일곱, 부대·성·고정 물체·화살표·창이 화면까지 가는 길, 그리기 마디가 물체를 고르는 조건, 부대·성 모형 97개의 재질과 마디, 거리에 따라 바뀌는 장면). 표 둘(cycle/render_views.tsv, cycle/map_octrees.tsv). 실게임 미확인.
- 수동 추가(2026-12-23): [flow_strategy_map_draw.md](flow_strategy_map_draw.md) — 전략맵 지도가 만들어지고 칠해지는 길(칸 자리와 높이, 칸 색 7층, 세력 색 자리, 화면 모드 덧그림 12개, 카메라 거리별 진하기). C++ 43개 채점, 자료 파일만으로 만든 지도를 실게임 덤프와 비교. 화면과는 비교 안 함.

기존 개인 자료 전체를 색인한 SOURCES.json은 공개 패키지에 그대로 복사하지 않았다. 그 목록에는 비공개·과거 빌드·모드 구현·참고 모드 자료가 섞여 있다. 공개 문서의 근거가 빠졌으면 빠졌다고 취급하고, 기여자가 자신의 대상 빌드에서 재현 가능한 RVA·조회 명령·해석을 보완한다.

원본 연구에서는 원작 EXE를 다시 분석하는 대신 저장된 Ghidra 추출을 읽었다. 이 공개 도구도 최초 준비 이후 같은 캐시를 재사용한다. 단, 최초 분석·함수 추출의 완전성과 개별 해석의 정확성은 별개다.
