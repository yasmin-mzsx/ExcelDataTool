"""桌面应用统一主窗口。功能页面通过模块适配层加载。"""

import sys
from pathlib import Path

from PySide6.QtCore import (
    Qt,
    QTimer,
    QSize,
    QSettings,
    QPropertyAnimation,
    QParallelAnimationGroup,
    QEasingCurve,
)
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.update_dialog import UpdateController
from core.version import APP_VERSION
from modules.demo_info.module import DemoInfoModule
from modules.excel_data_tool.module import ExcelDataToolModule


SIDEBAR_EXPANDED_WIDTH = 190
SIDEBAR_SETTINGS_KEY = "ui/sidebar_expanded"


def _asset_path(filename: str) -> str | None:
    """定位全局 assets 资源：打包后优先 _MEIPASS，其次 EXE 同级和源码目录。"""
    candidates = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "assets" / filename)

    if getattr(sys, "frozen", False):
        candidates.append(
            Path(sys.executable).resolve().parent / "assets" / filename
        )

    candidates.append(Path(__file__).resolve().parents[1] / "assets" / filename)

    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    return None


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"桌面应用平台 v{APP_VERSION}")
        self.resize(1280, 760)
        self.setMinimumSize(1100, 650)

        self._modules = []
        self._sidebar_expanded = True
        self._sidebar_animation = None
        self.update_controller = UpdateController(
            self,
            busy_checker=self.has_running_task,
            before_apply=self.save_all_configs,
        )

        self._build_ui()
        self._restore_sidebar_state()
        self._load_initial_modules()

        # 界面显示后静默检查一次；无新版或网络失败时不打扰用户。
        QTimer.singleShot(500, self.update_controller.check_silent)

    def _build_ui(self):
        central = QWidget(self)
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.sidebar = QFrame()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setMinimumWidth(0)
        self.sidebar.setMaximumWidth(SIDEBAR_EXPANDED_WIDTH)
        sidebar = self.sidebar
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(12, 18, 12, 14)
        side_layout.setSpacing(10)

        brand = QLabel("桌面应用平台")
        brand.setObjectName("brandTitle")
        side_layout.addWidget(brand)

        subtitle = QLabel("功能导航")
        subtitle.setObjectName("sideSubtitle")
        side_layout.addWidget(subtitle)

        self.navigation = QListWidget()
        self.navigation.setObjectName("moduleNavigation")
        side_layout.addWidget(self.navigation, 1)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(16, 14, 16, 12)
        content_layout.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(10)

        self.sidebar_toggle_btn = QPushButton("☰")
        self.sidebar_toggle_btn.setObjectName("sidebarToggleBtn")
        self.sidebar_toggle_btn.setFixedSize(32, 30)
        header.addWidget(self.sidebar_toggle_btn, 0, Qt.AlignVCenter)

        self.page_title = QLabel("功能工作区")
        self.page_title.setObjectName("pageTitle")
        header.addWidget(self.page_title)
        header.addStretch(1)

        self.check_update_btn = QPushButton("检查更新")
        self.check_update_btn.setObjectName("checkUpdateBtn")
        self.check_update_btn.setMinimumHeight(28)
        update_icon = _asset_path("icon_upgrade.svg")
        if update_icon:
            self.check_update_btn.setIcon(QIcon(update_icon))
            self.check_update_btn.setIconSize(QSize(18, 18))
        header.addWidget(self.check_update_btn)

        self.version_label = QLabel(f"V{APP_VERSION}")
        self.version_label.setObjectName("versionLabel")
        header.addWidget(self.version_label)
        content_layout.addLayout(header)

        self.stack = QStackedWidget()
        self.stack.setObjectName("moduleStack")
        content_layout.addWidget(self.stack, 1)

        root.addWidget(sidebar)
        root.addWidget(content, 1)

        self.navigation.currentRowChanged.connect(self._on_navigation_changed)
        self.sidebar_toggle_btn.clicked.connect(self._toggle_sidebar)
        self.check_update_btn.clicked.connect(
            lambda: self.update_controller.check_manual()
        )
        self.setStyleSheet("""
            QMainWindow, QWidget {
                background: #F4F6FA;
                color: #243247;
                font-family: "Microsoft YaHei UI";
                font-size: 10pt;
            }
            QFrame#sidebar {
                background: #202B3B;
                border: none;
            }
            QLabel#brandTitle {
                color: #FFFFFF;
                background: transparent;
                font-size: 15pt;
                font-weight: 700;
                padding: 4px 2px;
            }
            QLabel#sideSubtitle, QLabel#sideHint {
                color: #AAB7C8;
                background: transparent;
                font-size: 9pt;
            }
            QListWidget#moduleNavigation {
                background: transparent;
                border: none;
                color: #DCE4EF;
                outline: none;
            }
            QListWidget#moduleNavigation::item {
                padding: 11px 10px;
                border-radius: 6px;
                margin: 2px 0;
            }
            QListWidget#moduleNavigation::item:selected {
                background: #326FC2;
                color: #FFFFFF;
            }
            QListWidget#moduleNavigation::item:hover:!selected {
                background: #2B3A50;
            }
            QLabel#pageTitle {
                color: #243247;
                font-size: 15pt;
                font-weight: 700;
            }
            QLabel#versionLabel { color: #718096; }
            QPushButton {
                background: #FFFFFF;
                border: 1px solid #CBD5E1;
                border-radius: 6px;
                padding: 6px 12px;
            }
            QPushButton:hover {
                background: #EFF6FF;
                border-color: #8CB8F2;
            }
            QPushButton:disabled {
                color: #A0AAB8;
                background: #EEF1F5;
                border-color: #DDE3EC;
            }
            QPushButton#checkUpdateBtn {
                color: #315A91;
                padding: 5px 12px;
            }
            QPushButton#sidebarToggleBtn {
                color: #315A91;
                font-size: 13pt;
                padding: 0;
            }
            QPushButton#primaryButton {
                background: #1769E0;
                color: #FFFFFF;
                border: none;
                font-weight: 700;
                padding: 9px 18px;
            }
            QPushButton#primaryButton:hover {
                background: #0F57C5;
            }
            QPushButton#primaryButton:disabled {
                background: #AABBD3;
                color: #F7FAFC;
            }
            QProgressBar {
                background: #E8EEF6;
                border: none;
                border-radius: 5px;
                height: 12px;
                text-align: center;
            }
            QProgressBar::chunk {
                background: #2674E8;
                border-radius: 5px;
            }
        """)

    def _load_initial_modules(self):
        """集中注册功能模块；每个模块创建独立页面并由同一主窗口承载。"""
        module_classes = [
            ExcelDataToolModule,
            DemoInfoModule
        ]
        for module_class in module_classes:
            module = module_class()
            widget = module.create_widget(self.stack)
            self._modules.append((module, widget))
            self.stack.addWidget(widget)
            self.navigation.addItem(module.display_name)

        if self._modules:
            self.navigation.setCurrentRow(0)

    def _on_navigation_changed(self, index: int):
        if 0 <= index < self.stack.count():
            self.stack.setCurrentIndex(index)
            module = self._modules[index][0]
            self.page_title.setText(module.display_name)

    def _restore_sidebar_state(self):
        expanded = QSettings().value(
            SIDEBAR_SETTINGS_KEY,
            True,
            type=bool,
        )
        self._set_sidebar_expanded(expanded, animate=False)

    def _toggle_sidebar(self):
        self._set_sidebar_expanded(not self._sidebar_expanded)

    def _set_sidebar_expanded(self, expanded: bool, animate: bool = True):
        self._sidebar_expanded = expanded
        QSettings().setValue(SIDEBAR_SETTINGS_KEY, expanded)
        self._update_sidebar_toggle_button()

        target_width = SIDEBAR_EXPANDED_WIDTH if expanded else 0
        if not animate:
            self._stop_sidebar_animation()
            self.sidebar.setMinimumWidth(target_width)
            self.sidebar.setMaximumWidth(target_width)
            return

        self._animate_sidebar_width(target_width)

    def _update_sidebar_toggle_button(self):
        if self._sidebar_expanded:
            self.sidebar_toggle_btn.setToolTip("收起导航栏")
        else:
            self.sidebar_toggle_btn.setToolTip("展开导航栏")

    def _animate_sidebar_width(self, target_width: int):
        self._stop_sidebar_animation()

        animation_group = QParallelAnimationGroup(self)
        for property_name in (b"minimumWidth", b"maximumWidth"):
            animation = QPropertyAnimation(self.sidebar, property_name, self)
            animation.setDuration(180)
            animation.setEasingCurve(QEasingCurve.OutCubic)
            animation.setEndValue(target_width)
            animation_group.addAnimation(animation)

        self._sidebar_animation = animation_group
        animation_group.start()

    def _stop_sidebar_animation(self):
        if self._sidebar_animation is not None:
            self._sidebar_animation.stop()
            self._sidebar_animation = None

    def save_all_configs(self):
        """更新退出或主窗口关闭前，保存所有支持 save_config 的模块配置。"""
        for _module, widget in self._modules:
            save_config = getattr(widget, "save_config", None)
            if callable(save_config):
                save_config()

    def has_running_task(self) -> bool:
        """任一模块存在运行中的任务时，禁止下载替换 EXE。"""
        for _module, widget in self._modules:
            is_busy = getattr(widget, "is_update_busy", None)
            if callable(is_busy) and is_busy():
                return True
        return False

    def closeEvent(self, event):
        self.save_all_configs()
        for module, _widget in self._modules:
            on_close = getattr(module, "on_close", None)
            if callable(on_close):
                on_close()
        super().closeEvent(event)
