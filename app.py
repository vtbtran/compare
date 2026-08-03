#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SRT Compare & Split Tool - Windows Edition"""
import sys, os, subprocess
from pathlib import Path
from typing import Optional
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QFileDialog, QListWidget, QProgressBar, QMessageBox, QSpinBox,
    QGroupBox, QRadioButton, QCheckBox, QSplitter, QTableWidget,
    QTableWidgetItem, QHeaderView, QAbstractItemView, QPlainTextEdit,
    QStackedWidget, QFrame, QScrollArea, QTextEdit, QLineEdit, QComboBox
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QTimer, QObject
from PyQt5.QtGui import QFont, QColor
from srt_parser import parse_srt_file, compare_srt_files, save_srt_file, SubtitleEntry
from downloader import BilibiliDownloader

class SignalEmitter(QObject):
    progress = pyqtSignal(float, str)
    finished = pyqtSignal()
    error = pyqtSignal(str)

class CompareThread(QThread):
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)
    def __init__(self, file1, file2, tolerance_ms):
        super().__init__()
        self.file1, self.file2, self.tolerance_ms = file1, file2, tolerance_ms
    def run(self):
        try:
            self.finished.emit(compare_srt_files(self.file1, self.file2, self.tolerance_ms))
        except Exception as e:
            self.error.emit(str(e))

class SRTToolWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SRT Compare & Split Tool (Windows)")
        self.resize(1200, 750)
        self.file1_path = self.file2_path = None
        self.file1_entries = self.file2_entries = []
        self.compare_result = None
        self.split_file_path = None
        self.split_entries = []
        self.split_chunks = []
        self.compare_thread = None
        self._compare_rows = []
        self._compare_all_rows = []
        self._compare_rendered_count = 0
        self._compare_batch_size = 100
        self._compare_is_loading = False
        self._scroll_syncing = False
        
        # Downloader initialization
        self.signals = SignalEmitter()
        self.signals.progress.connect(self._on_progress)
        self.signals.finished.connect(self._on_finished)
        self.signals.error.connect(self._on_error)
        self.downloader = BilibiliDownloader(
            progress_callback=self.emit_progress,
            finished_callback=self.emit_finished,
            error_callback=self.emit_error
        )

        self._init_ui()
        self._apply_style()

    def emit_progress(self, percent, speed):
        self.signals.progress.emit(percent, speed)
    def emit_finished(self):
        self.signals.finished.emit()
    def emit_error(self, error_msg):
        self.signals.error.emit(error_msg)

    def _apply_style(self):
        self.setStyleSheet("""
            QWidget { color: #F1F5F9; font-family: 'Segoe UI', sans-serif; }
            QMainWindow, SRTToolWindow { background: #1a1a2e; }
            QPushButton {
                background: #374151; color: #F1F5F9; padding: 8px 14px;
                border-radius: 8px; border: none; font-size: 13px; font-weight: 600;
            }
            QPushButton:hover { background: #4b5563; }
            QLineEdit, QSpinBox, QComboBox {
                background: rgba(0,0,0,0.3); color: #F1F5F9;
                border: 1px solid rgba(255,255,255,0.1); padding: 6px 10px; border-radius: 6px;
            }
            QGroupBox {
                background: rgba(22,33,62,0.5); border: 1px solid rgba(255,255,255,0.1);
                border-radius: 10px; margin-top: 12px; padding: 16px 12px 12px; font-weight: bold;
            }
            QGroupBox::title { subcontrol-origin: margin; left: 14px; padding: 0 8px; }
            QRadioButton, QCheckBox { color: #CBD5E1; spacing: 6px; }
            QScrollBar:vertical { background: rgba(0,0,0,0.2); width: 8px; border-radius: 4px; }
            QScrollBar::handle:vertical { background: rgba(255,255,255,0.2); min-height: 30px; border-radius: 4px; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
            QMessageBox { background: #1a1a2e; }
            QMessageBox QLabel { color: #F1F5F9; font-size: 14px; }
            QMessageBox QPushButton { background: #2563eb; color: white; padding: 8px 20px; border-radius: 6px; }
        """)

    def _init_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        # Sidebar
        sidebar = self._create_sidebar()
        root.addWidget(sidebar)
        # Content
        self.stacked = QStackedWidget()
        self.stacked.setStyleSheet("background: #1a1a2e;")
        self.compare_page = self._create_compare_page()
        self.split_page = self._create_split_page()
        self.download_page = self._create_download_page()
        self.stacked.addWidget(self.compare_page)
        self.stacked.addWidget(self.split_page)
        self.stacked.addWidget(self.download_page)
        root.addWidget(self.stacked, 1)

    def _create_sidebar(self):
        sidebar = QWidget()
        sidebar.setFixedWidth(180)
        sidebar.setStyleSheet("""
            QWidget { background: #0f172a; }
            QPushButton { background: transparent; color: #94a3b8; text-align: left;
                padding: 12px 16px; border: none; border-radius: 8px; font-size: 14px; font-weight: 600; }
            QPushButton:hover { background: #1e293b; color: #e2e8f0; }
            QPushButton:checked { background: #8b5cf6; color: white; }
        """)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(12, 24, 12, 24)
        layout.setSpacing(6)
        title = QLabel("SRT Tool")
        title.setStyleSheet("color: white; font-size: 20px; font-weight: bold; padding: 8px;")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)
        sub = QLabel("Windows Edition")
        sub.setStyleSheet("color: #64748b; font-size: 11px; padding: 0 8px 16px;")
        sub.setAlignment(Qt.AlignCenter)
        layout.addWidget(sub)
        self.btn_nav_compare = QPushButton("📊 So sánh SRT")
        self.btn_nav_compare.setCheckable(True)
        self.btn_nav_compare.setChecked(True)
        self.btn_nav_compare.clicked.connect(lambda: self._switch_page(0))
        layout.addWidget(self.btn_nav_compare)
        self.btn_nav_split = QPushButton("✂️ Chia phụ đề")
        self.btn_nav_split.setCheckable(True)
        self.btn_nav_split.clicked.connect(lambda: self._switch_page(1))
        layout.addWidget(self.btn_nav_split)
        
        self.btn_nav_download = QPushButton("⬇️ Tải Video")
        self.btn_nav_download.setCheckable(True)
        self.btn_nav_download.clicked.connect(lambda: self._switch_page(2))
        layout.addWidget(self.btn_nav_download)
        
        self.nav_buttons = [self.btn_nav_compare, self.btn_nav_split, self.btn_nav_download]
        layout.addStretch()
        self.status_label = QLabel("Sẵn sàng")
        self.status_label.setStyleSheet("color: #fbbf24; font-size: 11px; padding: 8px;")
        layout.addWidget(self.status_label)
        return sidebar

    def _switch_page(self, idx):
        self.stacked.setCurrentIndex(idx)
        for i, btn in enumerate(self.nav_buttons):
            btn.setChecked(i == idx)

    def switch_page(self, key):
        m = {"compare": 0, "split": 1}
        if key in m:
            self._switch_page(m[key])

    # ===== COMPARE PAGE =====
    def _create_compare_page(self):
        page = QWidget()
        page.setStyleSheet("background: #1a1a2e; color: #F1F5F9;")
        main_layout = QVBoxLayout(page)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(12)
        columns = QHBoxLayout()
        columns.setSpacing(8)
        card_style = "QFrame { background: rgba(22,33,62,0.5); border: 1px solid rgba(255,255,255,0.1); border-radius: 10px; }"
        header_style = "background: rgba(0,0,0,0.3); border-top-left-radius: 10px; border-top-right-radius: 10px; border-bottom: 1px solid rgba(255,255,255,0.1);"
        btn_blue = "QPushButton { background: #2563eb; color: white; padding: 6px 12px; border-radius: 6px; font-weight: 600; border: none; } QPushButton:hover { background: #3b82f6; }"
        btn_purple = "QPushButton { background: #6d28d9; color: white; padding: 6px 12px; border-radius: 6px; font-weight: 600; border: none; } QPushButton:hover { background: #7c3aed; }"
        btn_teal = "QPushButton { background: #0d9488; color: white; padding: 6px 12px; border-radius: 6px; font-weight: 600; border: none; } QPushButton:hover { background: #14b8a6; }"

        # LEFT panel
        left_panel = QFrame(); left_panel.setStyleSheet(card_style)
        left_vbox = QVBoxLayout(left_panel); left_vbox.setContentsMargins(0,0,0,0); left_vbox.setSpacing(0)
        lh = QWidget(); lh.setStyleSheet(header_style)
        lh_layout = QVBoxLayout(lh); lh_layout.setContentsMargins(12,12,12,12)
        lh_actions = QHBoxLayout()
        b1 = QPushButton("📄 Mở file gốc"); b1.setStyleSheet(btn_blue); b1.clicked.connect(lambda: self._select_file(1)); lh_actions.addWidget(b1)
        b1n = QPushButton("📝 Notepad 1"); b1n.setStyleSheet(btn_purple); b1n.clicked.connect(lambda: self._open_notepad(1)); lh_actions.addWidget(b1n)
        lh_actions.addStretch()
        self.file1_label = QLabel("Chưa chọn file gốc")
        self.file1_label.setStyleSheet("color: #9ca3af; font-size: 12px; border: none; background: transparent;")
        lh_layout.addLayout(lh_actions); lh_layout.addWidget(self.file1_label)
        left_vbox.addWidget(lh)
        self.left_scroll = QScrollArea(); self.left_scroll.setWidgetResizable(True)
        self.left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.left_scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        self.left_entries_widget = QWidget()
        self.left_entries_layout = QVBoxLayout(self.left_entries_widget)
        self.left_entries_layout.setContentsMargins(8,8,8,8); self.left_entries_layout.setSpacing(6)
        self.left_entries_layout.addStretch()
        self.left_scroll.setWidget(self.left_entries_widget)
        left_vbox.addWidget(self.left_scroll, 1)
        columns.addWidget(left_panel, 2)

        # CENTER panel
        center_panel = QFrame(); center_panel.setStyleSheet(card_style)
        center_vbox = QVBoxLayout(center_panel); center_vbox.setContentsMargins(0,0,0,0); center_vbox.setSpacing(0)
        ch = QWidget(); ch.setStyleSheet(header_style)
        ch_layout = QVBoxLayout(ch); ch_layout.setContentsMargins(12,12,12,12)
        compare_btn = QPushButton("⚡ So sánh")
        compare_btn.setStyleSheet("QPushButton { background: #8b5cf6; color: white; padding: 6px 12px; border-radius: 6px; font-weight: 700; border: none; } QPushButton:hover { background: #7c3aed; }")
        compare_btn.clicked.connect(self._start_compare)
        ch_layout.addWidget(compare_btn)
        center_vbox.addWidget(ch)
        self.center_scroll = QScrollArea(); self.center_scroll.setWidgetResizable(True)
        self.center_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.center_scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        self.center_entries_widget = QWidget()
        self.center_entries_layout = QVBoxLayout(self.center_entries_widget)
        self.center_entries_layout.setContentsMargins(8,8,8,8); self.center_entries_layout.setSpacing(6)
        self.center_entries_layout.addStretch()
        self.center_scroll.setWidget(self.center_entries_widget)
        center_vbox.addWidget(self.center_scroll, 1)
        columns.addWidget(center_panel, 1)

        # RIGHT panel
        right_panel = QFrame(); right_panel.setStyleSheet(card_style)
        right_vbox = QVBoxLayout(right_panel); right_vbox.setContentsMargins(0,0,0,0); right_vbox.setSpacing(0)
        rh = QWidget(); rh.setStyleSheet(header_style)
        rh_layout = QVBoxLayout(rh); rh_layout.setContentsMargins(12,12,12,12)
        rh_actions = QHBoxLayout()
        b2 = QPushButton("📄 Mở file dịch"); b2.setStyleSheet(btn_blue); b2.clicked.connect(lambda: self._select_file(2)); rh_actions.addWidget(b2)
        b2n = QPushButton("📝 Notepad 2"); b2n.setStyleSheet(btn_purple); b2n.clicked.connect(lambda: self._open_notepad(2)); rh_actions.addWidget(b2n)
        bt = QPushButton("📝 Tạo Thai Sub"); bt.setStyleSheet(btn_teal); bt.clicked.connect(self._create_thaisub); rh_actions.addWidget(bt)
        rh_actions.addStretch()
        self.file2_label = QLabel("Chưa chọn file dịch")
        self.file2_label.setStyleSheet("color: #9ca3af; font-size: 12px; border: none; background: transparent;")
        rh_layout.addLayout(rh_actions); rh_layout.addWidget(self.file2_label)
        right_vbox.addWidget(rh)
        self.right_scroll = QScrollArea(); self.right_scroll.setWidgetResizable(True)
        self.right_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.right_scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        self.right_entries_widget = QWidget()
        self.right_entries_layout = QVBoxLayout(self.right_entries_widget)
        self.right_entries_layout.setContentsMargins(8,8,8,8); self.right_entries_layout.setSpacing(6)
        self.right_entries_layout.addStretch()
        self.right_scroll.setWidget(self.right_entries_widget)
        right_vbox.addWidget(self.right_scroll, 1)
        columns.addWidget(right_panel, 2)

        main_layout.addLayout(columns, 1)

        # Bottom bar
        bottom = QFrame()
        bottom.setStyleSheet(card_style)
        bl = QHBoxLayout(bottom); bl.setContentsMargins(16,8,16,8)
        self.stats_label = QLabel("Chọn 2 file SRT để bắt đầu so sánh")
        self.stats_label.setStyleSheet("color: #9ca3af; font-size: 13px; border: none;")
        bl.addWidget(self.stats_label); bl.addStretch()
        self.auto_fix_radio1 = QRadioButton("File 1 → File 2"); self.auto_fix_radio1.setChecked(True)
        self.auto_fix_radio1.setStyleSheet("color: #CBD5E1; font-size: 12px; border: none;")
        self.auto_fix_radio2 = QRadioButton("File 2 → File 1")
        self.auto_fix_radio2.setStyleSheet("color: #CBD5E1; font-size: 12px; border: none;")
        bl.addWidget(self.auto_fix_radio1); bl.addWidget(self.auto_fix_radio2)
        fix_btn = QPushButton("🔧 Tự động sửa lỗi")
        fix_btn.setStyleSheet("QPushButton { background: #16a34a; color: white; padding: 6px 14px; border-radius: 6px; font-weight: 600; border: none; } QPushButton:hover { background: #22c55e; }")
        fix_btn.clicked.connect(self._auto_fix)
        bl.addWidget(fix_btn)
        main_layout.addWidget(bottom)
        return page

    # ===== SPLIT PAGE =====
    def _create_split_page(self):
        page = QWidget()
        page.setStyleSheet("background: #1a1a2e; color: #F1F5F9;")
        main_layout = QHBoxLayout(page)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(20)
        grp_style = """
            QGroupBox { color: #fff; border: 2px solid #8b5cf6; border-radius: 8px;
                margin-top: 10px; padding-top: 10px; font-size: 15px; font-weight: bold;
                background: rgba(22,33,62,0.5); }
            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; background: #8b5cf6; border-radius: 4px; }
        """
        # Left: config
        left = QWidget(); ll = QVBoxLayout(left); ll.setSpacing(15)
        sg = QGroupBox("Chia nhỏ phụ đề SRT"); sg.setStyleSheet(grp_style)
        sl = QVBoxLayout(sg)
        fl = QHBoxLayout()
        self.split_file_label = QLabel("Chưa chọn file")
        self.split_file_label.setStyleSheet("color: #888; font-size: 14px;")
        sfb = QPushButton("📁 Chọn file SRT"); sfb.clicked.connect(self._split_select_file)
        fl.addWidget(self.split_file_label, 1); fl.addWidget(sfb)
        sl.addLayout(fl)
        szl = QHBoxLayout()
        szl.addWidget(QLabel("Số phụ đề mỗi nhóm:"))
        self.split_size_spin = QSpinBox(); self.split_size_spin.setRange(1, 100000); self.split_size_spin.setValue(500)
        szl.addWidget(self.split_size_spin); szl.addStretch()
        sl.addLayout(szl)
        sb = QPushButton("✂️ Chia phụ đề")
        sb.setStyleSheet("QPushButton { background: #8b5cf6; color: white; padding: 10px; border-radius: 6px; font-weight: bold; } QPushButton:hover { background: #7c3aed; }")
        sb.clicked.connect(self._split_subtitles); sl.addWidget(sb)
        info = QLabel("💡 Ví dụ: có 3000 phụ đề, chia mỗi nhóm 400–500 để dễ copy từng phần.")
        info.setStyleSheet("color: #fbbf24; font-size: 13px;"); info.setWordWrap(True)
        sl.addWidget(info)
        ll.addWidget(sg); ll.addStretch()

        # Right: chunks list + preview
        right = QWidget(); rl = QVBoxLayout(right); rl.setSpacing(15)
        cg = QGroupBox("Các nhóm phụ đề"); cg.setStyleSheet(grp_style)
        cl = QVBoxLayout(cg)
        self.split_chunks_list = QListWidget()
        self.split_chunks_list.setStyleSheet("""
            QListWidget { background: #1e1e2e; color: #fff; border: 1px solid #444; font-size: 14px; }
            QListWidget::item { padding: 6px 8px; }
            QListWidget::item:selected { background: #8b5cf6; }
            QListWidget::item:hover { background: #2d2d4e; }
        """)
        self.split_chunks_list.currentRowChanged.connect(self._update_split_preview)
        cl.addWidget(self.split_chunks_list)
        rl.addWidget(cg)
        pg = QGroupBox("Nội dung nhóm (Ctrl+C để copy)"); pg.setStyleSheet(grp_style)
        pl = QVBoxLayout(pg)
        self.split_preview = QPlainTextEdit(); self.split_preview.setReadOnly(True)
        self.split_preview.setStyleSheet("QPlainTextEdit { background: #1e1e2e; color: #fff; border: 1px solid #444; font-family: Consolas, monospace; font-size: 14px; }")
        pl.addWidget(self.split_preview)
        cbl = QHBoxLayout(); cbl.addStretch()
        cpb = QPushButton("📋 Copy nhóm hiện tại")
        cpb.setStyleSheet("QPushButton { background: #2563eb; color: white; padding: 8px 16px; border-radius: 6px; font-weight: bold; } QPushButton:hover { background: #3b82f6; }")
        cpb.clicked.connect(self._split_copy); cbl.addWidget(cpb)
        pl.addLayout(cbl)
        rl.addWidget(pg)
        main_layout.addWidget(left, 1); main_layout.addWidget(right, 2)
        return page

    # ===== FILE OPERATIONS =====
    def _select_file(self, num):
        path, _ = QFileDialog.getOpenFileName(self, f"Chọn File SRT {num}", "", "SRT Files (*.srt);;All Files (*)")
        if not path: return
        p = Path(path)
        if num == 1:
            self.file1_path = p
            self.file1_label.setText(p.name)
            self.file1_label.setStyleSheet("color: #4ade80; font-size: 12px; border: none; background: transparent;")
            self.split_file_path = p
            if hasattr(self, 'split_file_label'):
                self.split_file_label.setText(p.name)
                self.split_file_label.setStyleSheet("color: #4ade80; font-size: 14px; font-weight: bold;")
        else:
            self.file2_path = p
            self.file2_label.setText(p.name)
            self.file2_label.setStyleSheet("color: #4ade80; font-size: 12px; border: none; background: transparent;")

    def _open_notepad(self, num):
        p = self.file1_path if num == 1 else self.file2_path
        if not p or not p.exists():
            QMessageBox.warning(self, "Cảnh báo", f"Chưa có File {num} để mở!")
            return
        try:
            if sys.platform == "darwin":
                subprocess.Popen(["open", "-a", "TextEdit", str(p)])
            else:
                subprocess.Popen(["notepad.exe", str(p)])
        except Exception as e:
            try:
                os.startfile(str(p))
            except:
                QMessageBox.critical(self, "Lỗi", f"Không thể mở file:\n{e}")

    def _create_thaisub(self):
        if not self.file1_path:
            QMessageBox.warning(self, "Cảnh báo", "Vui lòng chọn File 1 trước!")
            return
        try:
            base = self.file1_path.stem
            done = self.file1_path.parent / f"{base} done.srt"
            src = done if done.exists() else self.file1_path
            if done.exists(): base = src.stem.replace(" done", "")
            out = src.parent / f"{base}_thaisub.srt"
            if out.exists():
                r = QMessageBox.question(self, "File đã tồn tại", f"{out.name} đã tồn tại. Ghi đè?", QMessageBox.Yes | QMessageBox.No)
                if r != QMessageBox.Yes: return
            with open(out, 'w', encoding='utf-8') as f: pass
            self.file2_path = out
            self.file2_label.setText(out.name)
            self.file2_label.setStyleSheet("color: #4ade80; font-size: 12px; border: none; background: transparent;")
            self.file2_entries = []
            QMessageBox.information(self, "Thành công", f"Đã tạo file rỗng:\n{out}\n\nĐã tự động chọn làm File 2!")
        except Exception as e:
            QMessageBox.critical(self, "Lỗi", f"Lỗi tạo file:\n{e}")

    # ===== COMPARE LOGIC =====
    def _start_compare(self):
        if not self.file1_path or not self.file2_path:
            QMessageBox.warning(self, "Cảnh báo", "Vui lòng chọn đủ 2 file SRT!")
            return
        if not self.file1_path.exists() or not self.file2_path.exists():
            QMessageBox.warning(self, "Lỗi", "Một trong các file không tồn tại!")
            return
        self.status_label.setText("Đang so sánh...")
        self.compare_thread = CompareThread(self.file1_path, self.file2_path, 0)
        self.compare_thread.finished.connect(self._on_compare_done)
        self.compare_thread.error.connect(self._on_compare_error)
        self.compare_thread.start()

    def _on_compare_done(self, result):
        self.compare_result = result
        self.status_label.setText("Hoàn thành")
        try:
            self.file1_entries = parse_srt_file(self.file1_path) if self.file1_path else []
            self.file2_entries = parse_srt_file(self.file2_path) if self.file2_path else []
        except: pass
        errors_count = len(result.get("errors", []))
        if not result["errors"]:
            QMessageBox.information(self, "Thành công", "Tất cả thời gian đều khớp!")
        self._populate_compare_cards()

    def _on_compare_error(self, msg):
        self.status_label.setText("Lỗi")
        QMessageBox.critical(self, "Lỗi", f"Lỗi so sánh:\n{msg}")

    # ===== CARD RENDERING =====
    def _make_card(self, index, start, end, text, color="rgba(0,0,0,0.3)", err_types=None):
        card = QFrame()
        card.setStyleSheet(f"QFrame {{ background: {color}; border: 1px solid rgba(255,255,255,0.1); border-radius: 8px; }}")
        cl = QVBoxLayout(card); cl.setContentsMargins(10,8,10,8); cl.setSpacing(4)
        sc = "#ef4444" if err_types and "start" in err_types else "#22d3ee"
        ec = "#ef4444" if err_types and "end" in err_types else "#22d3ee"
        h = QLabel(f'<span style="color:#eab308;font-weight:700;">{index}</span>  '
                   f'<span style="color:{sc};font-family:Consolas,monospace;font-weight:600;">{start}</span>'
                   f'<span style="color:#6b7280;"> → </span>'
                   f'<span style="color:{ec};font-family:Consolas,monospace;font-weight:600;">{end}</span>')
        h.setStyleSheet("border: none; font-size: 12px;"); cl.addWidget(h)
        tc = "#ef4444" if err_types else "#F1F5F9"
        t = QLabel(text); t.setWordWrap(True); t.setStyleSheet(f"color: {tc}; font-size: 13px; border: none;")
        cl.addWidget(t)
        return card

    def _make_status(self, index, status, color):
        f = QFrame(); f.setStyleSheet("border: none; background: transparent;")
        v = QVBoxLayout(f); v.setContentsMargins(0,4,0,4); v.setAlignment(Qt.AlignCenter); v.setSpacing(2)
        il = QLabel(str(index)); il.setAlignment(Qt.AlignCenter); il.setStyleSheet("color: #6b7280; font-size: 11px; border: none;")
        sl = QLabel(status); sl.setAlignment(Qt.AlignCenter); sl.setStyleSheet(f"color: {color}; font-size: 11px; font-weight: 600; border: none;")
        v.addWidget(il); v.addWidget(sl)
        return f

    def _populate_compare_cards(self):
        for layout in [self.left_entries_layout, self.center_entries_layout, self.right_entries_layout]:
            while layout.count() > 0:
                item = layout.takeAt(0)
                if item.widget(): item.widget().deleteLater()
        e1s = self.file1_entries or []
        e2s = self.file2_entries or []
        result = self.compare_result
        if not e1s and not e2s: return
        err_lookup = {}
        if result and result.get("errors"):
            for err in result["errors"]:
                idx = err["index"]
                if idx not in err_lookup: err_lookup[idx] = []
                err_lookup[idx].append(err)
        e2_map = {e.index: e for e in e2s}
        self._compare_rows = []
        total = same = diff = missing = 0
        max_e2 = max((e.index for e in e2s), default=0) if e2s else 0
        for e1 in e1s:
            total += 1
            e2 = e2_map.get(e1.index)
            ct = "\n".join(e1.content) if e1.content else ""
            if e2 is None:
                if e1.index <= max_e2:
                    missing += 1
                    self._compare_rows.append({"type":"missing","e1":e1,"e2":None,"left_text":ct,"status":"△ Thiếu","status_color":"#ef4444"})
                else:
                    self._compare_rows.append({"type":"pending","e1":e1,"e2":None,"left_text":ct,"status":"⌛ Chờ dịch","status_color":"#9ca3af"})
            elif e1.index in err_lookup:
                diff += 1
                rt = "\n".join(e2.content) if e2.content else ""
                et = set(err["type"] for err in err_lookup[e1.index])
                self._compare_rows.append({"type":"diff","e1":e1,"e2":e2,"left_text":ct,"right_text":rt,"right_color":"rgba(234,179,8,0.1)","status":"⚠ Khác","status_color":"#eab308","error_types":et})
            else:
                same += 1
                rt = "\n".join(e2.content) if e2.content else ""
                self._compare_rows.append({"type":"same","e1":e1,"e2":e2,"left_text":ct,"right_text":rt,"right_color":"rgba(0,0,0,0.3)","status":"✓ Giống","status_color":"#22c55e"})
        e1_idxs = {e.index for e in e1s}
        for e2 in e2s:
            if e2.index not in e1_idxs:
                total += 1; diff += 1
                self._compare_rows.append({"type":"extra","e1":None,"e2":e2,"right_text":"\n".join(e2.content) if e2.content else "","right_color":"rgba(96,165,250,0.1)"})
        self._compare_all_rows = list(self._compare_rows)
        # Filter: only show diffs by default
        self._compare_rows = [r for r in self._compare_rows if r["type"] not in ("same","pending")]
        self._compare_rendered_count = 0
        self._compare_batch_size = 100
        self._render_batch()
        # Scroll sync
        try: self.left_scroll.verticalScrollBar().valueChanged.disconnect(self._on_scroll)
        except: pass
        self.left_scroll.verticalScrollBar().valueChanged.connect(self._on_scroll)
        self.stats_label.setText(
            f'Tổng: <b style="color:white">{total}</b> câu   '
            f'Giống: <b style="color:#22c55e">{same}</b>   '
            f'Khác: <b style="color:#eab308">{diff}</b>   '
            f'Thiếu: <b style="color:#ef4444">{missing}</b>')

    def _render_batch(self):
        if self._compare_is_loading: return
        rows = self._compare_rows
        start = self._compare_rendered_count
        end = min(start + self._compare_batch_size, len(rows))
        if start >= len(rows): return
        self._compare_is_loading = True
        for layout in [self.left_entries_layout, self.center_entries_layout, self.right_entries_layout]:
            c = layout.count()
            if c > 0:
                item = layout.itemAt(c - 1)
                if item and not item.widget(): layout.takeAt(c - 1)
        for i in range(start, end):
            row = rows[i]
            e1, e2 = row.get("e1"), row.get("e2")
            if e1:
                et = row.get("error_types")
                self.left_entries_layout.addWidget(self._make_card(e1.index, e1.start_time, e1.end_time, row.get("left_text",""), err_types=et))
            else:
                lbl = QLabel("—"); lbl.setAlignment(Qt.AlignCenter); lbl.setStyleSheet("color:#4b5563; border:none;")
                self.left_entries_layout.addWidget(lbl)
            idx = e1.index if e1 else (e2.index if e2 else "?")
            st = row.get("status", ""); sc = row.get("status_color", "#9ca3af")
            self.center_entries_layout.addWidget(self._make_status(idx, st, sc))
            if e2:
                et = row.get("error_types")
                rc = row.get("right_color", "rgba(0,0,0,0.3)")
                self.right_entries_layout.addWidget(self._make_card(e2.index, e2.start_time, e2.end_time, row.get("right_text",""), color=rc, err_types=et))
            else:
                lbl = QLabel("—"); lbl.setAlignment(Qt.AlignCenter); lbl.setStyleSheet("color:#4b5563; border:none;")
                self.right_entries_layout.addWidget(lbl)
        for layout in [self.left_entries_layout, self.center_entries_layout, self.right_entries_layout]:
            layout.addStretch()
        self._compare_rendered_count = end
        self._compare_is_loading = False

    def _on_scroll(self, value):
        if not self._scroll_syncing:
            self._scroll_syncing = True
            lb = self.left_scroll.verticalScrollBar()
            mx = lb.maximum()
            if mx > 0:
                r = value / mx
                self.center_scroll.verticalScrollBar().setValue(int(r * self.center_scroll.verticalScrollBar().maximum()))
                self.right_scroll.verticalScrollBar().setValue(int(r * self.right_scroll.verticalScrollBar().maximum()))
            self._scroll_syncing = False
        if hasattr(self, '_compare_rows') and self._compare_rendered_count < len(self._compare_rows) and not self._compare_is_loading:
            sb = self.left_scroll.verticalScrollBar()
            if sb.maximum() > 0 and value >= int(sb.maximum() * 0.8):
                self._compare_batch_size = 50
                self._render_batch()

    # ===== AUTO FIX =====
    def _auto_fix(self):
        if not self.file1_path or not self.file2_path:
            QMessageBox.warning(self, "Cảnh báo", "Vui lòng chọn đủ 2 file SRT!"); return
        if not self.compare_result or not self.compare_result["errors"]:
            QMessageBox.warning(self, "Cảnh báo", "Không có lỗi để sửa! So sánh trước."); return
        if self.auto_fix_radio1.isChecked():
            src, tgt = self.file1_path, self.file2_path
        else:
            src, tgt = self.file2_path, self.file1_path
        r = QMessageBox.question(self, "Xác nhận",
            f"Đồng bộ thời gian từ {src.name} sang {tgt.name}?\nSẽ sửa {len(self.compare_result['errors'])} lỗi.",
            QMessageBox.Yes | QMessageBox.No)
        if r != QMessageBox.Yes: return
        try:
            se = parse_srt_file(src); te = parse_srt_file(tgt)
            sd = {e.index: e for e in se}; td = {e.index: e for e in te}
            fixed = 0
            for err in self.compare_result["errors"]:
                ei = err["index"]
                if ei in sd and ei in td:
                    if err["type"] == "start": td[ei].start_time = sd[ei].start_time; fixed += 1
                    elif err["type"] == "end": td[ei].end_time = sd[ei].end_time; fixed += 1
            save_srt_file(te, tgt)
            QMessageBox.information(self, "Thành công", f"Đã sửa {fixed} lỗi!\nFile: {tgt.name}")
            QTimer.singleShot(500, self._start_compare)
        except Exception as e:
            QMessageBox.critical(self, "Lỗi", f"Lỗi sửa file:\n{e}")

    # ===== SPLIT LOGIC =====
    def _split_select_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Chọn file SRT để chia", "", "SRT Files (*.srt);;All Files (*)")
        if path:
            self.split_file_path = Path(path)
            self.split_file_label.setText(self.split_file_path.name)
            self.split_file_label.setStyleSheet("color: #4ade80; font-size: 14px; font-weight: bold;")

    def _split_subtitles(self):
        src = self.split_file_path or self.file1_path
        if not src or not src.exists():
            QMessageBox.warning(self, "Lỗi", "Vui lòng chọn file SRT trước!"); return
        gs = self.split_size_spin.value()
        if gs <= 0:
            QMessageBox.warning(self, "Lỗi", "Số phụ đề mỗi nhóm phải > 0!"); return
        try:
            self.split_entries = parse_srt_file(src)
        except Exception as e:
            QMessageBox.critical(self, "Lỗi", f"Lỗi đọc file:\n{e}"); return
        if not self.split_entries:
            QMessageBox.warning(self, "Lỗi", "File không có phụ đề!"); return
        total = len(self.split_entries)
        self.split_chunks = []; self.split_chunks_list.clear(); self.split_preview.clear()
        self.split_file_label.setText(src.name)
        self.split_file_label.setStyleSheet("color: #4ade80; font-size: 14px; font-weight: bold;")
        s, gi = 0, 1
        while s < total:
            e = min(s + gs, total)
            self.split_chunks.append((s, e))
            self.split_chunks_list.addItem(f"Nhóm {gi}: {s+1} - {e} ({e-s} phụ đề)")
            s = e; gi += 1
        if self.split_chunks: self.split_chunks_list.setCurrentRow(0)

    def _update_split_preview(self, index):
        if index < 0 or index >= len(self.split_chunks):
            self.split_preview.clear(); return
        s, e = self.split_chunks[index]
        self.split_preview.setPlainText("\n".join(entry.to_srt_format() for entry in self.split_entries[s:e]))

    def _split_copy(self):
        text = self.split_preview.toPlainText()
        if not text.strip():
            QMessageBox.information(self, "Thông báo", "Không có nội dung để copy."); return
        QApplication.clipboard().setText(text)
        QMessageBox.information(self, "Đã copy", "Đã copy nội dung nhóm vào clipboard!")

    # ===== DOWNLOAD PAGE =====
    def _create_download_page(self):
        page = QWidget()
        page.setStyleSheet("background: #1a1a2e; color: #F1F5F9;")
        main_layout = QVBoxLayout(page)
        main_layout.setContentsMargins(32, 32, 32, 32)
        main_layout.setSpacing(20)
        card_style = "QFrame { background: rgba(22,33,62,0.5); border: 1px solid rgba(255,255,255,0.1); border-radius: 10px; }"
        center_panel = QFrame()
        center_panel.setStyleSheet(card_style)
        center_vbox = QVBoxLayout(center_panel)
        center_vbox.setContentsMargins(24, 24, 24, 24)
        center_vbox.setSpacing(20)

        title_lbl = QLabel("Video Downloader")
        title_lbl.setStyleSheet("font-size: 18px; font-weight: bold; border: none; background: transparent; padding-bottom: 10px;")
        center_vbox.addWidget(title_lbl)

        url_layout = QHBoxLayout()
        url_label = QLabel("URL Video:")
        url_label.setFixedWidth(110)
        url_label.setStyleSheet("border: none; background: transparent;")
        self.url_entry = QLineEdit()
        self.url_entry.setPlaceholderText("Dán link video Bilibili / YouTube vào đây...")
        url_layout.addWidget(url_label)
        url_layout.addWidget(self.url_entry)
        center_vbox.addLayout(url_layout)

        browser_layout = QHBoxLayout()
        browser_label = QLabel("Trình duyệt VIP:")
        browser_label.setFixedWidth(110)
        browser_label.setStyleSheet("border: none; background: transparent;")
        self.browser_dropdown = QComboBox()
        self.browser_dropdown.addItems(["None", "chrome", "edge", "firefox", "brave", "opera", "vivaldi", "Chọn file cookies.txt..."])
        self.browser_dropdown.currentTextChanged.connect(self.on_browser_select)
        browser_layout.addWidget(browser_label)
        browser_layout.addWidget(self.browser_dropdown)
        
        browser_note = QLabel("(Chọn trình duyệt đang đăng nhập tài khoản VIP)")
        browser_note.setStyleSheet("color: #64748b; font-size: 11px; border: none; background: transparent; margin-left: 10px;")
        browser_layout.addWidget(browser_note)
        browser_layout.addStretch()
        center_vbox.addLayout(browser_layout)

        quality_layout = QHBoxLayout()
        quality_label = QLabel("Chất lượng:")
        quality_label.setFixedWidth(110)
        quality_label.setStyleSheet("border: none; background: transparent;")
        self.quality_dropdown = QComboBox()
        self.quality_dropdown.addItems(["Cao nhất (4K/8K)", "best", "1080p", "720p"])
        quality_layout.addWidget(quality_label)
        quality_layout.addWidget(self.quality_dropdown)
        quality_layout.addStretch()
        center_vbox.addLayout(quality_layout)

        save_layout = QHBoxLayout()
        save_label = QLabel("Lưu tại:")
        save_label.setFixedWidth(110)
        save_label.setStyleSheet("border: none; background: transparent;")
        self.save_entry = QLineEdit()
        self.save_entry.setText(os.path.join(os.path.expanduser("~"), "Downloads"))
        self.save_entry.setReadOnly(True)
        btn_blue = "QPushButton { background: #2563eb; color: white; padding: 6px 12px; border-radius: 6px; font-weight: 600; border: none; } QPushButton:hover { background: #3b82f6; }"
        self.save_button = QPushButton("Chọn thư mục")
        self.save_button.setStyleSheet(btn_blue)
        self.save_button.clicked.connect(self.browse_folder)
        save_layout.addWidget(save_label)
        save_layout.addWidget(self.save_entry)
        save_layout.addWidget(self.save_button)
        center_vbox.addLayout(save_layout)

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        center_vbox.addWidget(self.progress_bar)

        self.dl_status_label = QLabel("Sẵn sàng")
        self.dl_status_label.setStyleSheet("color: #fbbf24; font-size: 12px; border: none; background: transparent;")
        self.dl_status_label.setAlignment(Qt.AlignCenter)
        center_vbox.addWidget(self.dl_status_label)

        self.download_button = QPushButton("⚡ TẢI XUỐNG")
        self.download_button.setStyleSheet("""
            QPushButton { background: #16a34a; color: white; padding: 12px 24px; border-radius: 8px; font-size: 15px; font-weight: bold; border: none; margin-top: 10px; }
            QPushButton:hover { background: #22c55e; }
            QPushButton:disabled { background: #475569; color: #94a3b8; }
        """)
        self.download_button.clicked.connect(self.start_download)
        center_vbox.addWidget(self.download_button)

        center_vbox.addStretch()
        main_layout.addWidget(center_panel)
        return page

    def on_browser_select(self, choice):
        if choice == "Chọn file cookies.txt...":
            file_path, _ = QFileDialog.getOpenFileName(
                self, "Chọn file cookies.txt", "", "Text Files (*.txt);;All Files (*.*)"
            )
            if file_path:
                if self.browser_dropdown.findText(file_path) == -1:
                    self.browser_dropdown.insertItem(0, file_path)
                self.browser_dropdown.setCurrentText(file_path)
            else:
                self.browser_dropdown.setCurrentText("None")

    def browse_folder(self):
        folder_selected = QFileDialog.getExistingDirectory(self, "Chọn thư mục")
        if folder_selected:
            self.save_entry.setText(folder_selected)

    def _on_progress(self, percent, speed):
        self.progress_bar.setValue(int(percent))
        self.dl_status_label.setText(f"Đang tải: {percent}% - Tốc độ: {speed}")
        self.dl_status_label.setStyleSheet("color: white; font-size: 12px; border: none; background: transparent;")

    def _on_finished(self):
        self.progress_bar.setValue(100)
        self.dl_status_label.setText("Tải xuống hoàn tất!")
        self.dl_status_label.setStyleSheet("color: #22c55e; font-size: 12px; font-weight: bold; border: none; background: transparent;")
        self.download_button.setEnabled(True)
        self.download_button.setText("⚡ TẢI XUỐNG")

    def _on_error(self, error_msg):
        self.dl_status_label.setText(f"Lỗi: {error_msg}")
        self.dl_status_label.setStyleSheet("color: #ef4444; font-size: 12px; font-weight: bold; border: none; background: transparent;")
        self.download_button.setEnabled(True)
        self.download_button.setText("⚡ TẢI XUỐNG")

    def start_download(self):
        url = self.url_entry.text().strip()
        if not url:
            self.dl_status_label.setText("Vui lòng nhập đường link video!")
            self.dl_status_label.setStyleSheet("color: #ef4444; font-size: 12px; font-weight: bold; border: none; background: transparent;")
            return
            
        save_path = self.save_entry.text()
        browser = self.browser_dropdown.currentText()
        quality = self.quality_dropdown.currentText()

        self.dl_status_label.setText("Đang bắt đầu tải...")
        self.dl_status_label.setStyleSheet("color: white; font-size: 12px; border: none; background: transparent;")
        self.progress_bar.setValue(0)
        self.download_button.setEnabled(False)
        self.download_button.setText("⏳ ĐANG TẢI...")
        
        self.downloader.download(url, save_path, browser, quality)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    w = SRTToolWindow()
    w.show()
    sys.exit(app.exec_())
