"""运行环境信息 Demo：展示只读信息，验证独立模块的基础控件。"""
import platform, sys
from PySide6.QtCore import __version__ as qt_version
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel

class DemoInfoModule:
    module_id = "demo_info"
    display_name = "环境信息"

    def create_widget(self, parent=None):
        page = QWidget(parent)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 24, 28, 24)
        title = QLabel("当前运行环境")
        title.setStyleSheet("font-size: 18pt; font-weight: 700; color: #243247;")
        values = [
            ("操作系统", platform.platform()),
            ("Python 版本", sys.version.split()[0]),
            ("Qt 版本", qt_version),
            ("处理器架构", platform.machine()),
        ]
        layout.addWidget(title)
        layout.addWidget(QLabel("本页面只读取运行环境信息，不会修改系统设置。"))
        for name, value in values:
            row = QLabel(f"{name}：{value}")
            row.setWordWrap(True)
            row.setStyleSheet("background: white; border: 1px solid #DCE4F0; border-radius: 6px; padding: 12px;")
            layout.addWidget(row)
        layout.addStretch(1)
        return page

    def on_close(self):
        pass
