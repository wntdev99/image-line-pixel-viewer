"""
line_pixel_viewer.py
이미지를 로드하고 두 지점을 클릭하여 직선을 그은 후,
해당 직선이 포함하는 픽셀 수와 라벨을 시각화하는 스크립트.

사용법:
  - 실행 후 파일 다이얼로그에서 이미지 선택
  - 두 지점 클릭 → 직선 + 라벨 입력 창
  - 마우스 휠: 확대/축소
  - 오른쪽 클릭: 가장 가까운 직선 삭제
  - 툴바 Pan(이동), Zoom(박스 줌) 기능 사용 가능
"""

import numpy as np
import matplotlib
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.font_manager as _fm
from matplotlib.widgets import Button
import tkinter as tk
from tkinter import filedialog, simpledialog, messagebox
from PIL import Image
import os
import sys
import time

# ── 한글 폰트 설정 (NotoSansCJK 자동 탐색) ──────────────────────────
_CJK_CANDIDATES = [
    '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
    '/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc',
    '/usr/share/fonts/truetype/nanum/NanumGothic.ttf',
    '/usr/share/fonts/truetype/nanum/NanumBarunGothic.ttf',
]
for _fp in _CJK_CANDIDATES:
    if os.path.isfile(_fp):
        _fm.fontManager.addfont(_fp)
        _prop = _fm.FontProperties(fname=_fp)
        matplotlib.rcParams['font.family'] = _prop.get_name()
        break

# ── 색상 팔레트 (직선마다 순환) ──────────────────────────────────────
COLORS = [
    '#FF4444', '#44AAFF', '#44FF44', '#FFAA00',
    '#FF44FF', '#00FFCC', '#FF8844', '#AA44FF',
]


# ── numpy 기반 직선 픽셀 좌표 열거 ───────────────────────────────────
def bresenham_pixels(x0, y0, x1, y1):
    """정수 픽셀 좌표 ndarray (N, 2) 반환"""
    length = max(abs(x1 - x0), abs(y1 - y0)) + 1
    xs = np.round(np.linspace(x0, x1, length)).astype(int)
    ys = np.round(np.linspace(y0, y1, length)).astype(int)
    coords = np.unique(np.column_stack([xs, ys]), axis=0)
    return coords


# ── 메인 애플리케이션 ─────────────────────────────────────────────────
class LinePixelViewer:
    def __init__(self, image_path: str):
        self.image_path = image_path
        self.img_array = np.array(Image.open(image_path).convert('RGB'))
        self.h, self.w = self.img_array.shape[:2]

        # 직선 데이터: list of dict
        self.lines = []          # {p1, p2, label, color, pixels, artists}
        self._click_points = []  # 현재 클릭 중인 점들
        self._color_idx = 0
        self._preview_artist = None  # 미리보기 선
        self._last_motion_time = 0.0
        self._last_scroll_time = 0.0

        self._build_ui()
        self._connect_events()

    # ── UI 구성 ────────────────────────────────────────────────────
    def _build_ui(self):
        self.fig, self.ax = plt.subplots(figsize=(12, 8))
        self.fig.canvas.manager.set_window_title(
            f'Line Pixel Viewer  —  {os.path.basename(self.image_path)}'
        )
        plt.subplots_adjust(bottom=0.10)

        self.im = self.ax.imshow(self.img_array, origin='upper')
        self.ax.set_title(
            '두 지점을 클릭하여 직선을 그으세요  |  오른쪽 클릭: 직선 삭제  |  휠: 확대/축소',
            fontsize=10
        )
        self.ax.set_xlim(-0.5, self.w - 0.5)
        self.ax.set_ylim(self.h - 0.5, -0.5)

        # 상태 텍스트
        self.status_text = self.fig.text(
            0.02, 0.02, '첫 번째 지점을 클릭하세요.',
            fontsize=9, color='white',
            bbox=dict(boxstyle='round,pad=0.3', fc='#333333', alpha=0.8)
        )

        # 직선 목록 패널 (오른쪽 상단)
        self.info_text = self.fig.text(
            0.72, 0.98, '',
            fontsize=8, va='top', ha='left',
            bbox=dict(boxstyle='round,pad=0.4', fc='#1a1a2e', alpha=0.85),
            color='white'
        )

        # Clear All 버튼
        ax_btn = plt.axes([0.45, 0.02, 0.12, 0.04])
        self.btn_clear = Button(ax_btn, 'Clear All',
                                color='#555555', hovercolor='#cc3333')
        self.btn_clear.label.set_color('white')
        self.btn_clear.on_clicked(self._on_clear_all)

        # Save 버튼
        ax_save = plt.axes([0.60, 0.02, 0.12, 0.04])
        self.btn_save = Button(ax_save, 'Save Image',
                               color='#555555', hovercolor='#2266cc')
        self.btn_save.label.set_color('white')
        self.btn_save.on_clicked(self._on_save)

    # ── 뷰포트 crop → imshow 반영 (화질 유지, 렌더 비용 절감) ──────
    def _update_imshow_viewport(self, _=None):
        xlim = self.ax.get_xlim()
        ylim = self.ax.get_ylim()

        col0 = max(0, int(np.floor(min(xlim) + 0.5)))
        col1 = min(self.w, int(np.ceil(max(xlim) + 0.5)))
        row0 = max(0, int(np.floor(min(ylim) + 0.5)))
        row1 = min(self.h, int(np.ceil(max(ylim) + 0.5)))

        if col1 <= col0 or row1 <= row0:
            return

        crop = self.img_array[row0:row1, col0:col1]
        self.im.set_data(crop)
        self.im.set_extent([col0 - 0.5, col1 - 0.5, row1 - 0.5, row0 - 0.5])

    # ── 이벤트 연결 ────────────────────────────────────────────────
    def _connect_events(self):
        self.fig.canvas.mpl_connect('button_press_event', self._on_click)
        self.fig.canvas.mpl_connect('motion_notify_event', self._on_motion)
        self.fig.canvas.mpl_connect('scroll_event', self._on_scroll)

        # ylim_changed만 연결: set_xlim → set_ylim 순으로 실행되므로
        # ylim_changed 시점에 xlim+ylim 모두 최신값 → 1회 crop으로 충분
        # toolbar pan/zoom도 동일 순서이므로 자동 대응됨
        self.ax.callbacks.connect('ylim_changed', self._update_imshow_viewport)

        # _build_ui의 set_xlim/set_ylim은 _connect_events 호출 전에 실행되므로
        # 초기 crop을 명시적으로 1회 호출
        self._update_imshow_viewport()

    # ── 클릭 처리 ──────────────────────────────────────────────────
    def _on_click(self, event):
        # 툴바 모드(Pan/Zoom) 활성화 시 무시
        if self.fig.canvas.toolbar is not None:
            mode = str(self.fig.canvas.toolbar.mode)
            if mode in ('pan/zoom', 'zoom rect'):
                return

        if event.inaxes != self.ax:
            return

        # 오른쪽 클릭 → 직선 삭제
        if event.button == 3:
            self._delete_nearest_line(event.xdata, event.ydata)
            return

        if event.button != 1:
            return

        x, y = event.xdata, event.ydata
        if x is None or y is None:
            return

        self._click_points.append((x, y))

        if len(self._click_points) == 1:
            # 첫 번째 점 마커
            pt = self._click_points[0]
            marker, = self.ax.plot(pt[0], pt[1], 'o',
                                   color='yellow', markersize=6, zorder=10)
            self._start_marker = marker
            self._set_status('두 번째 지점을 클릭하세요.')
            self.fig.canvas.draw_idle()

        elif len(self._click_points) == 2:
            p1, p2 = self._click_points
            self._click_points = []

            # 미리보기 제거
            if self._preview_artist:
                self._preview_artist.remove()
                self._preview_artist = None
            if hasattr(self, '_start_marker'):
                self._start_marker.remove()
                del self._start_marker

            # 라벨 입력 (tkinter 다이얼로그)
            label = self._ask_label()

            # 직선 등록
            self._add_line(p1, p2, label)
            self._set_status('첫 번째 지점을 클릭하세요.')

    # ── 마우스 이동 → 미리보기 선 ──────────────────────────────────
    def _on_motion(self, event):
        if len(self._click_points) != 1:
            return
        if event.inaxes != self.ax:
            return
        if event.xdata is None:
            return

        now = time.time()
        if now - self._last_motion_time < 0.016:   # ~60fps 제한
            return
        self._last_motion_time = now

        if self._preview_artist:
            self._preview_artist.remove()
            self._preview_artist = None

        p1 = self._click_points[0]
        self._preview_artist, = self.ax.plot(
            [p1[0], event.xdata], [p1[1], event.ydata],
            '--', color='yellow', alpha=0.6, linewidth=1.2, zorder=9
        )
        self.fig.canvas.draw_idle()

    # ── 마우스 휠 확대/축소 ─────────────────────────────────────────
    def _on_scroll(self, event):
        if event.inaxes != self.ax:
            return

        # 16ms throttle (~60fps 제한)
        now = time.time()
        if now - self._last_scroll_time < 0.016:
            return
        self._last_scroll_time = now

        # 툴바 Pan/Zoom 활성화 시 무시 (toolbar가 직접 처리)
        if self.fig.canvas.toolbar is not None:
            mode = str(self.fig.canvas.toolbar.mode)
            if mode in ('pan/zoom', 'zoom rect'):
                return

        xdata, ydata = event.xdata, event.ydata
        factor = 0.8 if event.button == 'up' else 1.25
        xlim = self.ax.get_xlim()
        ylim = self.ax.get_ylim()
        new_xlim = [xdata + (x - xdata) * factor for x in xlim]
        new_ylim = [ydata + (y - ydata) * factor for y in ylim]
        self.ax.set_xlim(new_xlim)
        self.ax.set_ylim(new_ylim)
        self.fig.canvas.draw_idle()

    # ── 라벨 입력 다이얼로그 ──────────────────────────────────────
    def _ask_label(self):
        root = tk.Tk()
        root.withdraw()
        label = simpledialog.askstring(
            '직선 라벨', '이 직선의 라벨을 입력하세요:',
            parent=root, initialvalue=f'Line {len(self.lines) + 1}'
        )
        root.destroy()
        return label if label else f'Line {len(self.lines) + 1}'

    # ── 직선 추가 ──────────────────────────────────────────────────
    def _add_line(self, p1, p2, label):
        color = COLORS[self._color_idx % len(COLORS)]
        self._color_idx += 1

        # 픽셀 카운트 (이미지 범위 내)
        x0, y0 = int(round(p1[0])), int(round(p1[1]))
        x1, y1 = int(round(p2[0])), int(round(p2[1]))
        px_all = bresenham_pixels(x0, y0, x1, y1)
        mask = (
            (px_all[:, 0] >= 0) & (px_all[:, 0] < self.w) &
            (px_all[:, 1] >= 0) & (px_all[:, 1] < self.h)
        )
        px_all = px_all[mask]
        pixel_count = len(px_all)

        # ── 시각화 artist 생성 ──────────────────────────────────
        artists = []

        # 1) 직선
        line_art, = self.ax.plot(
            [p1[0], p2[0]], [p1[1], p2[1]],
            color=color, linewidth=2, zorder=5
        )
        artists.append(line_art)

        # 2) 시작/끝 점
        for pt in (p1, p2):
            dot, = self.ax.plot(pt[0], pt[1], 'o',
                                color=color, markersize=5, zorder=6)
            artists.append(dot)

        # 3) 픽셀 하이라이트 오버레이 (두꺼운 반투명 직선 — scatter보다 훨씬 빠름)
        overlay, = self.ax.plot(
            [p1[0], p2[0]], [p1[1], p2[1]],
            color=color, linewidth=5, alpha=0.30, zorder=4,
            solid_capstyle='round'
        )
        artists.append(overlay)

        # 4) 픽셀 수 텍스트 (직선 중앙 위)
        mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
        count_txt = self.ax.text(
            mx, my - 8, f'{pixel_count} px',
            color='white', fontsize=8, ha='center', va='bottom',
            fontweight='bold', zorder=7,
            bbox=dict(boxstyle='round,pad=0.2', fc=color, alpha=0.85, ec='none')
        )
        artists.append(count_txt)

        # 5) 라벨 텍스트 (직선 중앙 아래)
        label_txt = self.ax.text(
            mx, my + 10, label,
            color='white', fontsize=8, ha='center', va='top',
            zorder=7,
            bbox=dict(boxstyle='round,pad=0.2', fc='#222222', alpha=0.85, ec=color)
        )
        artists.append(label_txt)

        # 6) 화살표 (방향 표시)
        arrow = self.ax.annotate(
            '', xy=(p2[0], p2[1]), xytext=(p1[0], p1[1]),
            arrowprops=dict(arrowstyle='->', color=color, lw=1.5),
            zorder=6
        )
        artists.append(arrow)

        line_data = dict(
            p1=p1, p2=p2, label=label, color=color,
            pixels=px_all, pixel_count=pixel_count,
            artists=artists
        )
        self.lines.append(line_data)

        self._update_info_panel()
        self.fig.canvas.draw_idle()

        print(f'[추가] {label} | 픽셀 수: {pixel_count} | '
              f'({x0},{y0}) → ({x1},{y1})')

    # ── 가장 가까운 직선 삭제 ──────────────────────────────────────
    def _delete_nearest_line(self, cx, cy):
        if not self.lines:
            return
        if cx is None or cy is None:
            return

        def dist_to_segment(px, py, x0, y0, x1, y1):
            dx, dy = x1 - x0, y1 - y0
            if dx == 0 and dy == 0:
                return np.hypot(px - x0, py - y0)
            t = ((px - x0) * dx + (py - y0) * dy) / (dx * dx + dy * dy)
            t = max(0, min(1, t))
            return np.hypot(px - (x0 + t * dx), py - (y0 + t * dy))

        dists = [
            dist_to_segment(cx, cy,
                            ld['p1'][0], ld['p1'][1],
                            ld['p2'][0], ld['p2'][1])
            for ld in self.lines
        ]
        idx = int(np.argmin(dists))
        if dists[idx] > 30:  # 30px 이상 떨어지면 무시
            return

        for art in self.lines[idx]['artists']:
            try:
                art.remove()
            except Exception:
                pass
        removed = self.lines.pop(idx)
        print(f'[삭제] {removed["label"]}')
        self._update_info_panel()
        self.fig.canvas.draw_idle()

    # ── 전체 삭제 ─────────────────────────────────────────────────
    def _on_clear_all(self, event):
        root = tk.Tk()
        root.withdraw()
        ok = messagebox.askyesno('확인', '모든 직선을 삭제하시겠습니까?', parent=root)
        root.destroy()
        if not ok:
            return
        for ld in self.lines:
            for art in ld['artists']:
                try:
                    art.remove()
                except Exception:
                    pass
        self.lines.clear()
        self._color_idx = 0
        self._update_info_panel()
        self.fig.canvas.draw_idle()

    # ── 이미지 저장 ───────────────────────────────────────────────
    def _on_save(self, event):
        root = tk.Tk()
        root.withdraw()
        save_path = filedialog.asksaveasfilename(
            defaultextension='.png',
            filetypes=[('PNG', '*.png'), ('JPEG', '*.jpg'), ('All', '*.*')],
            initialfile='line_result.png',
            parent=root
        )
        root.destroy()
        if save_path:
            self.fig.savefig(save_path, dpi=150, bbox_inches='tight')
            print(f'[저장] {save_path}')

    # ── 정보 패널 갱신 ────────────────────────────────────────────
    def _update_info_panel(self):
        if not self.lines:
            self.info_text.set_text('')
            return
        lines_txt = [f'  직선 목록 ({len(self.lines)}개)  ']
        for i, ld in enumerate(self.lines):
            x0, y0 = int(round(ld['p1'][0])), int(round(ld['p1'][1]))
            x1, y1 = int(round(ld['p2'][0])), int(round(ld['p2'][1]))
            length = np.hypot(x1 - x0, y1 - y0)
            lines_txt.append(
                f'  [{i+1}] {ld["label"]}\n'
                f'       픽셀 수: {ld["pixel_count"]}  |  길이: {length:.1f}px\n'
                f'       ({x0},{y0}) → ({x1},{y1})'
            )
        self.info_text.set_text('\n'.join(lines_txt))

    # ── 상태 메시지 ───────────────────────────────────────────────
    def _set_status(self, msg):
        self.status_text.set_text(msg)
        self.fig.canvas.draw_idle()

    def show(self):
        plt.show()


# ── 이미지 파일 선택 ─────────────────────────────────────────────────
def pick_image() -> str:
    root = tk.Tk()
    root.withdraw()
    path = filedialog.askopenfilename(
        title='이미지 파일 선택',
        filetypes=[
            ('이미지', '*.png *.jpg *.jpeg *.bmp *.tiff *.tif *.webp'),
            ('All', '*.*')
        ]
    )
    root.destroy()
    return path


# ── 진입점 ───────────────────────────────────────────────────────────
if __name__ == '__main__':
    matplotlib.use('TkAgg')  # 인터랙티브 백엔드

    if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]):
        image_path = sys.argv[1]
    else:
        image_path = pick_image()

    if not image_path:
        print('이미지 파일이 선택되지 않았습니다. 종료합니다.')
        sys.exit(0)

    viewer = LinePixelViewer(image_path)
    viewer.show()
