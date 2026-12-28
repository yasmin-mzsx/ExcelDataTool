"""ExcelDataTool 功能模块适配层。"""

from modules.excel_data_tool.ui.main_window import MainWindow


class ExcelDataToolModule:
    module_id = "excel_data_tool"
    display_name = "凭证附件批量处理工具"

    def create_widget(self, parent=None):
        """创建功能页面。页面由主窗口的 QStackedWidget 接管父子关系。"""
        # 原功能窗口的构造函数不接收 parent 参数，因此这里不能写 MainWindow(parent)。
        # QStackedWidget.addWidget(widget) 会自动将页面设为自己的子控件。
        return MainWindow()

    def on_close(self):
        """主程序关闭时保存原功能配置。"""
        return None
