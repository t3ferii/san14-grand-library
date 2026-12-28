# ui_view: 게임을 켜지 않고 원작 UI 보기 (AI 에이전트용 사용법)

단추를 눌러 다음 화면으로 가 보거나 세이브의 값이 찬 화면을 보려면 [ui_explorer](../ui_explorer/README.md)를 쓴다. 이 툴은 창 하나를 빨리 볼 때 쓴다.

이 툴은 이 PC의 게임 파일을 읽어 원작 화면을 그림과 글로 준다. 게임을 켜지 않는다. 게임 파일과 실행 중인 게임을 고치지 않는다.
모드 UI를 만들기 전에 원작 창의 단추 자리, 노드 번호, 글자, 처리 함수를 확인하는 데 쓴다.

## 1. 준비

1. 저장소의 `prepare.ps1`을 실행한다. 이것이 게임 폴더를 찾고 푼 EXE를 만든다. 이미 했으면 다시 하지 않는다.
2. Python 3.12 이상에 패키지 세 개를 넣는다: `python -m pip install pillow numpy unicorn`. 준비 프로그램이 받은 최소 Python에는 pip가 없으므로 PC에 설치한 Python을 쓴다. uv가 있으면 설치 없이 `uv run --no-project --with pillow --with numpy --with unicorn python tools/ui_view/cli.py ...`로 돌린다.
3. 저장소 폴더에서 점검한다: `python -X utf8 tools/ui_view/cli.py check`. 다섯 줄이 모두 「있음」이면 준비가 끝났다.

| 환경 변수 | 쓰는 때 |
|---|---|
| `SAN14_GAME` | 게임 폴더를 스스로 못 찾을 때. `SAN14CE_KO.exe`가 있는 폴더를 적는다 |
| `SAN14_LIBRARY_CACHE` | 준비 자료를 기본 자리(`%LOCALAPPDATA%\San14GrandLibrary`)가 아닌 곳에 두었을 때 |
| `SAN14_UNPACKED_EXE` | 푼 EXE를 직접 가리킬 때. 빌드는 `1a4a447d`여야 한다 |

`find`, `sprite`, `layout`의 글 출력은 게임 자료만 있으면 된다. `make`와 `layout --png`는 푼 EXE도 있어야 한다.

## 2. 순서: 원작 창에 단추를 더하고 싶을 때

예로 든 창은 `06_12_10_kouzokumeirei_cn`이다.

1. **화면 자료의 이름을 찾는다.** `cli.py find kouzokumeirei`. 이름을 모르면 [원작 UI 구조](../../docs/orig/ui_native.md)에서 화면 이름으로 찾는다.
2. **노드를 본다.** `cli.py layout 06_12_10_kouzokumeirei_cn --png out/a.png --marks`. 글은 노드 번호, 이름, 상자, 부모다. 그림에는 노드 번호가 적힌다.
3. **그 창을 만드는 함수를 찾는다.** `library.ps1 str 06_12_10_kouzokumeirei_cn`. 답에서 그 글자를 쓰는 함수가 창을 만드는 함수다. 여기서는 `7074B0`이다.
4. **함수를 돌린다.** `cli.py make 7074B0 --png out/b.png --json out/b.json`. 창마다 번호, 자리, 글이 나온다. 단추마다 노드, 번호, 모양, 상자, functor와 처리 함수가 나온다.
5. **내 단추를 얹어 본다.** `cli.py make 7074B0 --png out/c.png --button "0,780,540,160,48,3,내 단추"`. 값은 창 번호, 그 창 안의 x, y, 폭, 높이, 모양 번호, 글이다. 원작 단추와 겹치거나 창 밖이면 글로 알려 준다. 여러 개면 `--button`을 되풀이한다.
6. **그림을 열어 본다.** 글 답만으로 자리가 맞다고 하지 않는다.
7. **모드 코드를 쓴다.** 부르는 순서와 실패한 방식은 [버튼·창 추가 안내](../../docs/orig/ui_button_guide.md)를 따른다.

좌표는 게임의 1920x1080 기준이고 y는 아래로 커진다. 단추와 하위 창의 상자는 그것이 붙은 창의 왼쪽 위부터 잰다.

## 3. 게임 자료와 잇는 자리

파서는 `origlib`에 있다. 새로 만들지 않는다.

| 필요한 것 | 게임 자료 | 읽는 코드 |
|---|---|---|
| 창의 배치 | `ScreenLayout.rdb`. 이름과 자료 번호의 표는 `docs/orig/ui_layouts.json` | `res.layout(이름)`, 상자는 `res.rect(이름, 노드)` |
| 그림 조각 | `ScreenLayout`의 형식 `F20DE437`(이름, 쪽, UV) | `res.sprite(이름)` |
| 그림 조각과 텍스처의 짝 | `KIDSSystemResource`의 `2865E466` | `res.py`의 `_sprites` |
| 글꼴 | `RRPreview`의 `BC32A530` | `res.glyph(글자)` |
| 게임 글 | 글 표 `msgdata_exce` | `res.message(번호)` |
| 글자색, 그림색 | EXE `1A29E60`(48바이트씩), `1A299F0`(16바이트씩) | `draw._preset`, `draw._pcol` |
| 그림 번호와 이름 | EXE `1A8AC20`(포인터 표) | `scene.pic` |
| 어떤 창과 단추를 만드나 | EXE의 창 만드는 함수 | `scene.build(RVA)` |

`make`는 EXE를 원래 주소에 올리고 Unicorn으로 함수를 돌린다. 파일 읽기, 메모리 할당, 그리기 함수만 대역이 답한다. 무엇을 어디에 만들지는 원작 코드가 정한다.

파이썬에서 바로 쓰는 예(저장소 폴더에서):

```python
import sys; sys.path[:0] = ['tools/ui_view', 'tools', '.']
import scene, draw
from PIL import Image
objects = scene.build(0x7074B0)['objects']      # 창의 목록: layout, box, texts, buttons, parent
image = Image.new('RGBA', (1920, 1080), (52, 70, 60, 255))
for i, o in enumerate(objects):
    if o['parent'] is None and o['show']: draw.window(image, objects, i)
image.save('out.png')
```

게임 폴더는 `res.py`가 Steam 설치 기록에서 찾는다. 못 찾으면 `SAN14_GAME`을 적는다.

## 4. 한계 (결과를 말할 때 함께 적는다)

- **게임 상태가 없다.** 세력, 무장, 도시의 값과 목록의 줄은 빈다. 조건에 따라 달라지는 단추는 한쪽만 나오거나 안 나온다. 게임 상태가 있어야 넣는 글도 빈다.
- 창을 만드는 함수 70개를 뽑아 돌렸을 때 62개가 끝까지 돌았다. 창의 수까지 게임 상태가 있을 때와 같은 것은 24개다(2026-12-28). `끝`이 `done`이 아니면 그 화면은 다 나온 것이 아니다.
- 그림의 무장 얼굴과 비어 있는 칸은 화면 자료에 든 견본일 수 있다.
- 누른 뒤의 동작은 돌리지 않는다. `functor/처리`의 두 주소를 `library.ps1 func`으로 읽는다. 여러 단추가 처리 함수 하나를 함께 쓰므로 단추 번호까지 함께 적는다.
- 미끄러져 들어오는 창은 처음 자리로 나올 수 있다.
- 3D 지도, 부대, 이펙트는 그리지 않는다.
- 주소는 빌드 `1a4a447d` 기준이다. 다른 빌드에서는 `make`가 멈추고 알린다.
- 다른 모드가 화면 자료의 색인을 바꾼 PC에서는 바뀐 화면이 나올 수 있다. AI교정 모드가 바꾼 것은 원본 자리에서 읽는다.
- 이 툴의 그림은 실제 게임에서 확인한 것이 아니다. 「게임에서 확인함」이라고 적지 않는다.

## 5. 올리지 않을 것

툴이 만든 그림과 JSON에는 원작 그림과 글이 들어 있다. 저장소, PR, Issue에 올리지 않는다. 범위는 공개 대도서관의 `docs/DISTRIBUTION.md`를 따른다. 그림 색인은 준비 자료 폴더의 `ui_view/`에만 만든다.
