using System.Globalization;
using System.Windows;
using System.Windows.Media;

namespace TokensWatch.Controls;

/// <summary>Scalable warning lettering. Build paths from installed system typefaces.</summary>
public sealed class WaveLettering : FrameworkElement
{
    private readonly DrawingGroup _ink = new();

    public WaveLettering()
    {
        Width = 1000;
        Height = 220;
    }

    public void SetText(string text)
    {
        bool chinese = text.Any(c => c >= 0x4e00);
        var face = new Typeface(new FontFamily(chinese ? "Microsoft YaHei UI" : "Impact, Arial Black"),
                                FontStyles.Normal, FontWeights.Black, FontStretches.Normal);
        using (var dc = _ink.Open())
        {
            var line = text;
            var glyphs = new GeometryGroup();
            double x = 0;
            for (int i = 0; i < line.Length; i++)
            {
                var letter = new FormattedText(line[i].ToString(), CultureInfo.InvariantCulture,
                    FlowDirection.LeftToRight, face, 100, Brushes.Black, 1);
                if (line[i] == ' ') { x += 25; continue; }
                var path = letter.BuildGeometry(new Point());
                var box = path.Bounds;
                if (box.IsEmpty) continue;
                double u = 2.0*i/Math.Max(1,line.Length-1)-1;
                var matrix = Matrix.Identity;
                matrix.Translate(-box.Left, chinese ? -letter.Baseline + 84 : -box.Top);
                matrix.Scale(1, chinese ? 1 : 1.08 + .04*Math.Cos(i*2.5));
                matrix.RotateAt(chinese ? 0 : 1.6*Math.Sin(i*2.2)-u*1.5, box.Width/2, box.Height/2);
                matrix.Translate(x, chinese ? 0 : u*u*4 + Math.Sin(i*3.9)*1.7);
                path.Transform = new MatrixTransform(matrix);
                glyphs.Children.Add(path);
                x += box.Width + (chinese ? 6 : 7);
            }
            if (glyphs.Bounds.IsEmpty) return;
            var b = glyphs.Bounds;
            double w = 960;
            double h = chinese ? 78 : 52;
            double y = (Height - h)/2 - 4;
            glyphs.Transform = new MatrixTransform(w/b.Width, 0, 0, h/b.Height,
                (Width-w)/2-b.Left*w/b.Width, y-b.Top*h/b.Height);
            var dark = new SolidColorBrush(Color.FromRgb(22, 10, 14));
            var outline = new Pen(dark, chinese ? 8 : 5) { LineJoin=PenLineJoin.Round };
            dc.PushTransform(new TranslateTransform(2, chinese ? 5 : 4));
            dc.DrawGeometry(dark, outline, glyphs);
            dc.Pop();
            dc.DrawGeometry(dark, outline, glyphs);
            var fill = new LinearGradientBrush(Color.FromRgb(255,56,49), Color.FromRgb(205,9,12), 90);
            fill.GradientStops.Add(new GradientStop(Color.FromRgb(241,24,22), .52));
            dc.DrawGeometry(fill, new Pen(fill, chinese ? 2 : .65) { LineJoin = PenLineJoin.Round }, glyphs);
        }
        InvalidateVisual();
    }

    protected override void OnRender(DrawingContext dc) => dc.DrawDrawing(_ink);
}
