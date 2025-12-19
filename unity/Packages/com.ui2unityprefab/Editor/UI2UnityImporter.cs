using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.UI;

namespace UI2UnityPrefab.Editor
{
    public class UI2UnityImporter : EditorWindow
    {
        private const string DefaultOutPath = "Assets/ResBundles/Prefabs/UI";

        private enum InputMode
        {
            Zip = 0,
            JsonAndSlices = 1,
        }

        private InputMode _mode = InputMode.Zip;
        private TextAsset _uiSpecJson;
        private DefaultAsset _slicesFolder;
        private DefaultAsset _zipFile;
        private string _zipFilePath;
        private DefaultAsset _outputFolder;

        // Generation options
        private bool _useScaleWithScreenSize = true;
        private bool _referenceResolutionFromSpec = true;
        private Vector2 _referenceResolution = new Vector2(1080, 1920);
        private float _matchWidthOrHeight = 0.5f;
        private bool _disableRaycastTargets = true;
        private bool _imagePreserveAspect = false;
        private bool _preferTMPIfAvailable = true;
        private string _prefabNameOverride = "";

        [MenuItem("Tools/UI2Unity/Import UI Spec")]
        public static void ShowWindow()
        {
            var w = GetWindow<UI2UnityImporter>("UI2Unity Importer");
            w.minSize = new Vector2(420, 240);
        }

        private void OnGUI()
        {
            EditorGUILayout.LabelField("输入", EditorStyles.boldLabel);
            _mode = (InputMode)EditorGUILayout.EnumPopup("模式", _mode);
            if (_mode == InputMode.Zip)
            {
                EditorGUILayout.LabelField("结果 zip（可在任意磁盘位置）", EditorStyles.miniBoldLabel);
                using (new EditorGUILayout.HorizontalScope())
                {
                    _zipFilePath = EditorGUILayout.TextField("zip 路径", _zipFilePath);
                    if (GUILayout.Button("Browse...", GUILayout.Width(90)))
                    {
                        var p = EditorUtility.OpenFilePanel("选择结果 zip", string.IsNullOrEmpty(_zipFilePath) ? "" : Path.GetDirectoryName(_zipFilePath), "zip");
                        if (!string.IsNullOrEmpty(p))
                            _zipFilePath = p;
                    }
                }

                EditorGUILayout.Space(6);
                _zipFile = (DefaultAsset)EditorGUILayout.ObjectField("或：项目内 zip(可选)", _zipFile, typeof(DefaultAsset), false);
            }
            else
            {
                _uiSpecJson = (TextAsset)EditorGUILayout.ObjectField("ui_spec.json", _uiSpecJson, typeof(TextAsset), false);
                _slicesFolder = (DefaultAsset)EditorGUILayout.ObjectField("slices 文件夹", _slicesFolder, typeof(DefaultAsset), false);
            }

            EditorGUILayout.Space(8);
            EditorGUILayout.LabelField("输出", EditorStyles.boldLabel);
            _outputFolder = (DefaultAsset)EditorGUILayout.ObjectField("生成目录(Assets下)", _outputFolder, typeof(DefaultAsset), false);

            EditorGUILayout.Space(8);
            EditorGUILayout.LabelField("生成参数", EditorStyles.boldLabel);
            _prefabNameOverride = EditorGUILayout.TextField("Prefab 名称(可选)", _prefabNameOverride);
            _useScaleWithScreenSize = EditorGUILayout.ToggleLeft("CanvasScaler: Scale With Screen Size", _useScaleWithScreenSize);
            using (new EditorGUI.DisabledScope(!_useScaleWithScreenSize))
            {
                _referenceResolutionFromSpec = EditorGUILayout.ToggleLeft("参考分辨率使用效果图尺寸（canvas.width/height）", _referenceResolutionFromSpec);
                using (new EditorGUI.DisabledScope(_referenceResolutionFromSpec))
                {
                    _referenceResolution = EditorGUILayout.Vector2Field("参考分辨率", _referenceResolution);
                }
                _matchWidthOrHeight = EditorGUILayout.Slider("Match (Width<->Height)", _matchWidthOrHeight, 0f, 1f);
            }
            _disableRaycastTargets = EditorGUILayout.ToggleLeft("禁用 RaycastTarget（Image/Text）", _disableRaycastTargets);
            _imagePreserveAspect = EditorGUILayout.ToggleLeft("Image Preserve Aspect", _imagePreserveAspect);
            _preferTMPIfAvailable = EditorGUILayout.ToggleLeft("优先使用 TextMeshPro（如果已安装）", _preferTMPIfAvailable);

            EditorGUILayout.Space(12);
            bool canRun =
                (_mode == InputMode.Zip && (!string.IsNullOrEmpty(_zipFilePath) || _zipFile != null)) ||
                (_mode == InputMode.JsonAndSlices && _uiSpecJson != null && _slicesFolder != null);
            using (new EditorGUI.DisabledScope(!canRun))
            {
                if (GUILayout.Button("Import -> 生成 Prefab", GUILayout.Height(36)))
                {
                    Import();
                }
            }

            EditorGUILayout.Space(8);
            EditorGUILayout.HelpBox(
                "说明：支持两种输入：\n" +
                "- Zip：直接选择网页端下载的 result.zip（或你自己打包的 zip，内含 ui_spec.json/slices）。\n" +
                "- JsonAndSlices：手动选择 ui_spec.json + slices 文件夹。\n\n" +
                $"默认输出目录：{DefaultOutPath}\n" +
                "Importer 会创建 Canvas 并按像素坐标摆放元素。\n" +
                "如果你安装了 TextMeshPro，建议在 Player Settings 里启用/导入 TMP；否则会回退到 Legacy Text。",
                MessageType.Info);
        }

        private static string GetAssetPath(UnityEngine.Object obj)
        {
            if (obj == null) return null;
            return AssetDatabase.GetAssetPath(obj);
        }

        private void Import()
        {
            var outPath = GetAssetPath(_outputFolder);
            if (string.IsNullOrEmpty(outPath))
                outPath = DefaultOutPath;

            if (!outPath.StartsWith("Assets", StringComparison.Ordinal))
            {
                EditorUtility.DisplayDialog("UI2Unity", "输出目录必须在 Assets 下。", "OK");
                return;
            }

            Directory.CreateDirectory(outPath);

            string specPath;
            string slicesPath;
            if (_mode == InputMode.Zip)
            {
                // Prefer arbitrary file system path.
                var zipPath = _zipFilePath;
                if (string.IsNullOrEmpty(zipPath))
                    zipPath = GetAssetPath(_zipFile);

                if (string.IsNullOrEmpty(zipPath) || !zipPath.EndsWith(".zip", StringComparison.OrdinalIgnoreCase))
                {
                    EditorUtility.DisplayDialog("UI2Unity", "请选择一个 .zip 文件。", "OK");
                    return;
                }

                var extractedRoot = ExtractZipToAssets(zipPath);
                if (string.IsNullOrEmpty(extractedRoot))
                    return;

                specPath = Path.Combine(extractedRoot, "ui_spec.json").Replace("\\", "/");
                slicesPath = Path.Combine(extractedRoot, "slices").Replace("\\", "/");
            }
            else
            {
                specPath = GetAssetPath(_uiSpecJson);
                slicesPath = GetAssetPath(_slicesFolder);
            }

            if (string.IsNullOrEmpty(specPath) || string.IsNullOrEmpty(slicesPath))
            {
                EditorUtility.DisplayDialog("UI2Unity", "输入路径无效。", "OK");
                return;
            }

            if (!File.Exists(specPath))
            {
                EditorUtility.DisplayDialog("UI2Unity", $"找不到 ui_spec.json：{specPath}", "OK");
                return;
            }
            if (!Directory.Exists(slicesPath))
            {
                EditorUtility.DisplayDialog("UI2Unity", $"找不到 slices 文件夹：{slicesPath}", "OK");
                return;
            }

            EnsureSlicesImportedAsSprites(slicesPath);

            var jsonText = File.ReadAllText(specPath);
            var spec = JsonUtility.FromJson<UI2UnityPrefab.UISpec>(jsonText);
            if (spec == null || spec.nodes == null)
            {
                EditorUtility.DisplayDialog("UI2Unity", "解析 ui_spec.json 失败。", "OK");
                return;
            }

            // Create root canvas (name like existing UI prefabs, no forced suffix)
            var baseName = Path.GetFileNameWithoutExtension(specPath);
            var rootName = string.IsNullOrEmpty(_prefabNameOverride) ? baseName : _prefabNameOverride.Trim();
            if (string.IsNullOrEmpty(rootName)) rootName = baseName;
            var root = new GameObject(rootName);
            Undo.RegisterCreatedObjectUndo(root, "UI2Unity Create Root");

            var canvas = root.AddComponent<Canvas>();
            canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            var scaler = root.AddComponent<CanvasScaler>();
            scaler.uiScaleMode = _useScaleWithScreenSize ? CanvasScaler.ScaleMode.ScaleWithScreenSize : CanvasScaler.ScaleMode.ConstantPixelSize;
            if (_useScaleWithScreenSize)
            {
                var rr = _referenceResolutionFromSpec
                    ? new Vector2(spec.canvas.width, spec.canvas.height)
                    : _referenceResolution;
                if (rr.x < 1) rr.x = 1;
                if (rr.y < 1) rr.y = 1;
                scaler.referenceResolution = rr;
                scaler.matchWidthOrHeight = _matchWidthOrHeight;
            }
            root.AddComponent<GraphicRaycaster>();

            var rtRoot = root.GetComponent<RectTransform>();
            rtRoot.anchorMin = new Vector2(0, 1);
            rtRoot.anchorMax = new Vector2(0, 1);
            rtRoot.pivot = new Vector2(0, 1);
            rtRoot.sizeDelta = new Vector2(spec.canvas.width, spec.canvas.height);
            rtRoot.anchoredPosition = Vector2.zero;

            // Sort by z
            Array.Sort(spec.nodes, (a, b) => a.z.CompareTo(b.z));

            foreach (var n in spec.nodes)
            {
                if (n == null) continue;
                if (n.type == "image") CreateImageNode(n, slicesPath, root.transform, _disableRaycastTargets, _imagePreserveAspect);
                else if (n.type == "text") CreateTextNode(n, root.transform, _disableRaycastTargets, _preferTMPIfAvailable);
            }

            // Save prefab
            var prefabName = root.name + ".prefab";
            var prefabPath = AssetDatabase.GenerateUniqueAssetPath(Path.Combine(outPath, prefabName));
            PrefabUtility.SaveAsPrefabAsset(root, prefabPath);
            DestroyImmediate(root);

            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();

            EditorUtility.DisplayDialog("UI2Unity", $"生成完成：{prefabPath}", "OK");
        }

        private static string ExtractZipToAssets(string zipAssetPath)
        {
            // Extract into Assets so that PNGs become importable Sprites.
            var zipFullPath = Path.GetFullPath(zipAssetPath);
            if (!File.Exists(zipFullPath))
            {
                EditorUtility.DisplayDialog("UI2Unity", $"找不到 zip：{zipAssetPath}", "OK");
                return null;
            }

            var zipName = Path.GetFileNameWithoutExtension(zipFullPath);
            if (string.IsNullOrEmpty(zipName)) zipName = "ui2unity";
            zipName = zipName.Replace(" ", "_");

            var targetRoot = $"Assets/UI2Unity/ImportedZips/{zipName}_{DateTime.Now:yyyyMMdd_HHmmss}";
            Directory.CreateDirectory(targetRoot);

            try
            {
                using (var fs = File.OpenRead(zipFullPath))
                using (var za = new ZipArchive(fs, ZipArchiveMode.Read))
                {
                    foreach (var entry in za.Entries)
                    {
                        if (string.IsNullOrEmpty(entry.FullName))
                            continue;
                        if (entry.FullName.EndsWith("/") || entry.FullName.EndsWith("\\"))
                            continue;

                        var rel = entry.FullName.Replace("\\", "/");
                        // zip-slip protection
                        if (rel.Contains("../") || rel.StartsWith("/"))
                            continue;

                        var outFile = Path.Combine(targetRoot, rel).Replace("\\", "/");
                        var outDir = Path.GetDirectoryName(outFile);
                        if (!string.IsNullOrEmpty(outDir))
                            Directory.CreateDirectory(outDir);

                        entry.ExtractToFile(outFile, overwrite: true);
                    }
                }
            }
            catch (Exception e)
            {
                EditorUtility.DisplayDialog("UI2Unity", $"解压 zip 失败：{e.Message}", "OK");
                return null;
            }

            AssetDatabase.Refresh();

            // support both:
            // - ui_spec.json at root
            // - out/ui_spec.json (if user zipped the out folder with parent)
            var directSpec = Path.Combine(targetRoot, "ui_spec.json").Replace("\\", "/");
            if (File.Exists(directSpec))
                return targetRoot;

            var outSpec = Path.Combine(targetRoot, "out", "ui_spec.json").Replace("\\", "/");
            if (File.Exists(outSpec))
                return Path.Combine(targetRoot, "out").Replace("\\", "/");

            EditorUtility.DisplayDialog("UI2Unity", "zip 内未找到 ui_spec.json（期望在根目录或 out/ 下）。", "OK");
            return null;
        }

        private static void EnsureSlicesImportedAsSprites(string slicesFolderAssetPath)
        {
            // slicesFolderAssetPath should be an Asset path (Assets/...)
            var fullPath = Path.GetFullPath(slicesFolderAssetPath);
            if (!Directory.Exists(fullPath))
                return;

            var files = Directory.GetFiles(fullPath, "*.png", SearchOption.AllDirectories);
            foreach (var f in files)
            {
                var assetPath = f.Replace("\\", "/");
                var i = assetPath.IndexOf("Assets/", StringComparison.OrdinalIgnoreCase);
                if (i >= 0) assetPath = assetPath.Substring(i);

                var texImporter = AssetImporter.GetAtPath(assetPath) as TextureImporter;
                if (texImporter == null) continue;

                bool changed = false;
                if (texImporter.textureType != TextureImporterType.Sprite) { texImporter.textureType = TextureImporterType.Sprite; changed = true; }
                if (texImporter.spriteImportMode != SpriteImportMode.Single) { texImporter.spriteImportMode = SpriteImportMode.Single; changed = true; }
                if (!texImporter.alphaIsTransparency) { texImporter.alphaIsTransparency = true; changed = true; }
                if (texImporter.mipmapEnabled) { texImporter.mipmapEnabled = false; changed = true; }
                if (changed) texImporter.SaveAndReimport();
            }
        }

        private static void ApplyRectTransform(RectTransform rt, UI2UnityPrefab.RectSpec rect)
        {
            // Our spec uses top-left origin. Unity anchoredPosition uses pivot.
            rt.anchorMin = new Vector2(0, 1);
            rt.anchorMax = new Vector2(0, 1);
            rt.pivot = new Vector2(0, 1);
            rt.sizeDelta = new Vector2(rect.w, rect.h);
            rt.anchoredPosition = new Vector2(rect.x, -rect.y);
        }

        private static void CreateImageNode(UI2UnityPrefab.Node n, string slicesFolderAssetPath, Transform parent, bool disableRaycastTarget, bool preserveAspect)
        {
            var go = new GameObject(string.IsNullOrEmpty(n.name) ? n.id : n.name);
            Undo.RegisterCreatedObjectUndo(go, "UI2Unity Create Image");
            go.transform.SetParent(parent, false);

            var rt = go.AddComponent<RectTransform>();
            ApplyRectTransform(rt, n.rect);

            var img = go.AddComponent<Image>();
            img.raycastTarget = !disableRaycastTarget;

            var rel = n.style != null ? n.style.slice_path : null;
            if (!string.IsNullOrEmpty(rel))
            {
                // slice_path is relative to output folder, user points importer to "slices" folder
                var fileName = rel.Replace("\\", "/");
                if (fileName.Contains("/")) fileName = fileName.Substring(fileName.LastIndexOf("/", StringComparison.Ordinal) + 1);
                var spriteAssetPath = Path.Combine(slicesFolderAssetPath, fileName).Replace("\\", "/");
                var sprite = AssetDatabase.LoadAssetAtPath<Sprite>(spriteAssetPath);
                img.sprite = sprite;
                img.preserveAspect = preserveAspect;
            }
        }

        private static void CreateTextNode(UI2UnityPrefab.Node n, Transform parent, bool disableRaycastTarget, bool preferTMPIfAvailable)
        {
            var go = new GameObject(string.IsNullOrEmpty(n.name) ? n.id : n.name);
            Undo.RegisterCreatedObjectUndo(go, "UI2Unity Create Text");
            go.transform.SetParent(parent, false);

            var rt = go.AddComponent<RectTransform>();
            ApplyRectTransform(rt, n.rect);

            var style = n.style;
            var textValue = style != null ? style.text : "";
            var fontSize = style != null ? style.font_size : 24;
            var color = style != null && style.color != null ? style.color.ToUnityColor() : Color.black;

            // Prefer TextMeshProUGUI if installed (no compile-time dependency).
            var tmpType = preferTMPIfAvailable ? Type.GetType("TMPro.TextMeshProUGUI, Unity.TextMeshPro") : null;
            if (tmpType != null)
            {
                var tmp = go.AddComponent(tmpType);
                TrySet(tmp, "text", textValue);
                TrySet(tmp, "fontSize", (float)fontSize);
                TrySet(tmp, "color", color);
                TrySet(tmp, "raycastTarget", !disableRaycastTarget);
                TrySet(tmp, "enableWordWrapping", false);
                return;
            }

            // Fallback to legacy UGUI Text.
            var t = go.AddComponent<Text>();
            t.text = textValue;
            t.fontSize = fontSize;
            t.color = color;
            t.raycastTarget = !disableRaycastTarget;
            t.horizontalOverflow = HorizontalWrapMode.Overflow;
            t.verticalOverflow = VerticalWrapMode.Overflow;
            t.font = Resources.GetBuiltinResource<Font>("Arial.ttf");
        }

        private static void TrySet(object obj, string propertyName, object value)
        {
            if (obj == null) return;
            var prop = obj.GetType().GetProperty(propertyName);
            if (prop == null || !prop.CanWrite) return;
            prop.SetValue(obj, value);
        }
    }
}


