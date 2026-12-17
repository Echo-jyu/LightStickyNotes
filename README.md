# Light Sticky Notes · 轻量桌面便笺

把待办事项、临时想法和常用信息分开放在桌面上。每张便笺都能单独置顶、调整透明度、更换字体和配色。下次启动时，应用会恢复便笺内容、位置、大小和样式。

## Windows 快速开始

1. 在 [Releases](https://github.com/Echo-jyu/LightStickyNotes/releases/latest) 下载 **LightStickyNotes.zip**。
2. 解压后双击 **LightStickyNotes.exe**，直接输入文字。
3. 点击左上角的「＋ 新建」添加便笺。右键点击编辑区，选择「外观与字体设置」即可调整样式。

关闭窗口会保留便笺，下次启动时可以继续编辑。点击「删除」会永久移除该便笺。

## 快捷键

| 操作 | 快捷键 |
| --- | --- |
| 新建便笺 | Ctrl + N |
| 切换置顶和普通窗口 | Ctrl + T |
| 立即保存 | Ctrl + S |
| 放大或缩小字号 | Ctrl + 滚轮，或 Ctrl + 加号 / 减号 |

## 从源码运行

使用包含 Tkinter 的 Python 3.12，无需安装第三方库。在项目目录中运行以下命令。

```bash
python sticky_notes.py
```

## 备份与恢复

便笺会自动保存到用户主目录下的 `.light_sticky_notes.json`。在 Windows 上，可以在文件资源管理器地址栏输入 `%USERPROFILE%` 找到它。

备份前，在编辑区右键选择「保存并退出全部便笺」，然后复制这个文件。恢复时，先退出应用，再用备份替换原文件。文件以明文保存，请妥善保管。
