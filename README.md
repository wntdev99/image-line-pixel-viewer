# Image Line Pixel Viewer

이미지 위에 직선을 그어 **픽셀 수·길이·라벨**을 실시간으로 시각화하는 인터랙티브 툴.

![Python](https://img.shields.io/badge/Python-3.8%2B-blue)
![License](https://img.shields.io/badge/License-MIT-green)

---

## 주요 기능

| 기능 | 설명 |
|------|------|
| 직선 추가 | 두 지점 클릭 → 라벨 입력 → 직선 등록 |
| 픽셀 계산 | 직선이 통과하는 픽셀 수 자동 집계 |
| 정보 표시 | 픽셀 수·길이(px)·좌표를 직선 위에 오버레이 |
| 직선 삭제 | 오른쪽 클릭으로 가장 가까운 직선 삭제 |
| 전체 삭제 | `Clear All` 버튼 |
| 이미지 저장 | `Save Image` 버튼으로 PNG/JPEG 출력 |
| 확대/축소 | 마우스 휠 또는 Matplotlib 툴바 Zoom |
| Pan | Matplotlib 툴바 Pan 기능 |

---

## 설치

```bash
pip install numpy matplotlib pillow
```

> TkAgg 백엔드 사용. `tkinter`가 없는 환경이라면 `python3-tk` 패키지를 설치하세요.
>
> ```bash
> sudo apt install python3-tk   # Ubuntu/Debian
> ```

---

## 실행

```bash
# 파일 다이얼로그로 이미지 선택
python3 line_pixel_viewer.py

# 이미지 경로 직접 지정
python3 line_pixel_viewer.py /path/to/image.png
```

---

## 사용법

1. 실행 후 파일 다이얼로그에서 이미지 선택 (또는 경로 인수 전달)
2. 캔버스를 **두 번 클릭**하면 직선이 생성되고 라벨 입력 창이 열림
3. 직선 등록 후 오른쪽 정보 패널에 픽셀 수·길이·좌표가 표시됨
4. **오른쪽 클릭** → 가장 가까운 직선 삭제 (30px 이내)
5. **마우스 휠** → 포인터 위치 기준 확대/축소
6. `Save Image` → 현재 화면 그대로 PNG 저장

---

## 기술 사항

- **픽셀 계산**: `np.linspace` + `np.unique` 기반 벡터 연산 (순수 Python Bresenham 루프 대비 고속)
- **렌더링 최적화**: 픽셀 하이라이트를 scatter 마커 수천 개 대신 단일 반투명 Path 객체로 표시
- **이벤트 Throttling**: 마우스 이동 이벤트를 ~60fps로 제한하여 CPU 사용 최소화
- **한글 폰트**: NotoSansCJK / NanumGothic 자동 탐색 후 적용

---

## 요구 사항

- Python 3.8+
- numpy
- matplotlib
- Pillow
- tkinter (표준 라이브러리, 별도 설치 필요할 수 있음)
