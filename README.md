# UI2UnityPrefab（离线 / 免费）

基于**本地部署 PaddleOCR** + **OpenCV**，把美术效果图（PNG/JPG）自动还原为 Unity UGUI 预设（Prefab），目标是**离线、完全免费、还原度尽可能高**。

## 你会得到什么

- 一条离线流水线：`效果图 ->（OCR+布局分析+切图）-> JSON 规格 + Sprite 资源 -> Unity Editor 一键导入 -> Prefab`
- 可迭代：识别不准时，你可以调参、加规则、手工修正 JSON 再导入。

> 说明：单张“平面效果图”不包含真正的层级/约束信息（如 AutoLayout、约束、真实字体），因此 100% 还原所有复杂 UI 在工程上不可保证。本项目把可还原信息尽量挖出来，并提供可控的中间层（JSON）让你精修。

---

## 目录结构

- `tools/ui2unity/`：Python 离线识别工具（PaddleOCR + OpenCV）
- `unity/Packages/com.ui2unityprefab/`：Unity 本地 Package（Editor 导入器 + Runtime JSON 模型）

---

## 环境要求（Windows）

- Python 3.10+（建议 3.10/3.11）
- Unity 2021.3+（建议 2022.3 LTS / 6000+ 也可）

---

## 1) 安装 Python 依赖（离线识别端）

在仓库根目录：

```bash
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

> PaddlePaddle 的安装在 Windows 上可能因 CPU/GPU 版本不同而有差异；如安装失败，请参考 Paddle 官方说明选择对应 wheel。此项目默认按 **CPU 版本**依赖编写，保证免费离线可用。
>
> 另外：PaddleOCR 依赖 `paddlepaddle`。若你只安装了 `paddleocr` 而没装 `paddlepaddle`，会出现 `ModuleNotFoundError: No module named 'paddle'`，此时执行：
>
> ```bash
> pip install paddlepaddle==2.6.2
> ```

---

## 2) 运行：效果图 -> JSON + 切图资源

```bash
python -m tools.ui2unity.cli ^
  --input "D:\path\to\mock.png" ^
  --out "D:\path\to\out" ^
  --lang ch ^
  --slice
```

输出目录（示例）：

- `out/ui_spec.json`：Unity 导入用 JSON
- `out/slices/*.png`：识别到的图片块切图（含透明背景）
- `out/debug/*.png`：调试可视化（框、轮廓等）

---

## 2.5) （可选）用网页界面操作（点选图片/按钮，无需命令行）

双击运行：`run_web.bat`  
浏览器会自动打开：`http://127.0.0.1:8848`

页面里：选择图片 → 点击“生成” → 下载结果 zip → Unity 导入。

> 说明：浏览器无法直接调用本机 PaddleOCR，因此这里采用 **静态前端 + 本机后端** 的方式（仍然是离线、免费）。

---

## 3) Unity 侧：一键导入生成 Prefab

### 3.1 以本地 Package 方式引入

Unity 项目中打开 `Packages/manifest.json`，加入：

```json
{
  "dependencies": {
    "com.ui2unityprefab": "file:../path/to/UI2UnityPrefab/unity/Packages/com.ui2unityprefab"
  }
}
```

### 3.2 导入

在 Unity 菜单：`Tools/UI2Unity/Import UI Spec`  
选择导入模式：

- **Zip**：直接选网页端下载的 `result.zip`（zip 可在**任意磁盘位置**，不必放进 Unity 项目）
- **JsonAndSlices**：选择 `ui_spec.json` + `slices` 文件夹

点击 Import，会在 `Assets/UI2Unity/Generated/` 生成：

- `*_Canvas.prefab`
- 相关 Sprite 资源（Unity 会自动导入 png 并设为 Sprite(2D and UI)）

> 如果你们工程的 UI 预设统一放在 `Assets/ResBundles/Prefabs/UI`，本项目导入器已默认输出到该目录；也可在导入窗口里手动指定其他 Assets 子目录。
>
> 导入窗口还支持一些“生成参数”，例如：CanvasScaler 策略、参考分辨率（用效果图尺寸或自定义）、MatchWidthOrHeight、是否禁用 RaycastTarget、Image PreserveAspect、Prefab 命名等。

---

## 识别策略（当前版本）

- **文字**：PaddleOCR 检测+识别，输出 text 节点（TextMeshProUGUI）
- **非文字 UI 图块**：OpenCV 轮廓检测 + 文本区域遮罩剔除 + 组件裁剪导出为 png，输出 image 节点（UnityEngine.UI.Image）
- **层级**：基于包含关系/重叠关系做弱层级推断（容器节点可后续增强）

---

## 常见问题

### 字体不一致怎么办？

效果图里的字体无法从像素图“反推”到具体字体文件。当前策略是：

- 先还原位置/字号/颜色/对齐
- 字体由 Unity 侧统一配置或手工替换 TMP Font Asset

### 还原度想更高（九宫格、圆角、渐变）？

这部分需要更强的图像理解（角点/圆角半径/渐变方向/阴影分离）。本项目结构已预留：

- Python 端可输出更丰富的 style 字段
- Unity 端 importer 可按 style 自动选择 `Sliced`/`Tiled`/材质/自定义 shader

---

## License

本仓库代码建议使用 MIT；但 PaddleOCR/PaddlePaddle/OpenCV 依赖的许可协议以各自为准。


