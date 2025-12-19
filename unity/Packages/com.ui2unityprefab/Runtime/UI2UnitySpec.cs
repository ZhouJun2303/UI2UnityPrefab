using System;
using UnityEngine;

namespace UI2UnityPrefab
{
    [Serializable]
    public class UISpec
    {
        public int schema_version;
        public string source_image;
        public CanvasSpec canvas;
        public Node[] nodes;
    }

    [Serializable]
    public class CanvasSpec
    {
        public int width;
        public int height;
    }

    [Serializable]
    public class Node
    {
        public string id;
        public string name;
        public string type; // "image" | "text" | "container"
        public RectSpec rect;
        public int z;
        public Style style;
        public string[] children;
    }

    [Serializable]
    public class RectSpec
    {
        public float x;
        public float y;
        public float w;
        public float h;
    }

    [Serializable]
    public class Style
    {
        // image
        public string slice_path;

        // text
        public string text;
        public float conf;
        public int font_size;
        public ColorSpec color;
        public string align;
    }

    [Serializable]
    public class ColorSpec
    {
        public int r;
        public int g;
        public int b;
        public int a;

        public Color ToUnityColor()
        {
            return new Color(r / 255f, g / 255f, b / 255f, a / 255f);
        }
    }
}


